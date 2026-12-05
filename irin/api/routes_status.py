"""Service health. Answers even when MongoDB or Ollama is down."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends

from ..settings import Settings, SettingsStore, setup_missing, to_settings
from .deps import get_services
from .services import Services, model_pulled

router = APIRouter(prefix="/api", tags=["status"])


@router.get("/health")
def health():
    """Liveness for the container healthcheck: the API process answers."""
    return {"ok": True}


def _mongo_part(services: Services) -> dict:
    if not services.mongo_up():
        return {"up": False}
    try:
        services.ensure_ready()
        store = SettingsStore(services.db)
        doc = store.doc()
        settings = to_settings(store.values(doc), services.infra)
        today = settings.now().date().isoformat()
        has_brief = services.briefs().get(today) is not None
    except Exception:  # noqa: BLE001 - went down between the ping and the reads
        return {"up": False}
    return {"up": True, "doc": doc, "settings": settings, "today": today, "has_brief": has_brief}


def _ollama_part(services: Services) -> dict:
    try:
        return {"up": True, "models": [m["name"] for m in services.ollama_models()]}
    except Exception:  # noqa: BLE001
        return {"up": False, "models": []}


@router.get("/status")
async def status(services: Services = Depends(get_services)):
    mongo, ollama = await asyncio.gather(
        asyncio.to_thread(_mongo_part, services), asyncio.to_thread(_ollama_part, services))
    settings: Settings | None = mongo.get("settings")
    result = {
        "mongodb": {"up": mongo["up"]},
        "ollama": {"up": ollama["up"], "model": None, "model_pulled": None},
        "calendar": {"configured": None, "count": None, "labels": []},
        "weather": {"configured": None, "place": None, "country": None},
        "brief": {"time": None, "timezone": None, "today": None, "today_exists": None},
        "setup_complete": None,
        "setup_missing": [],
    }
    if settings is not None:
        missing = setup_missing(mongo["doc"])
        result["ollama"]["model"] = settings.model or None
        if ollama["up"]:
            result["ollama"]["model_pulled"] = model_pulled(settings.model, ollama["models"])
        # Labels and counts only: never a calendar link, never coordinates.
        result["calendar"] = {
            "configured": bool(settings.calendar_ics_urls),
            "count": len(settings.calendar_ics_urls),
            "labels": [label for label in settings.calendar_labels],
        }
        loc = mongo["doc"].get("location") or {}
        result["weather"] = {"configured": bool(settings.weather_lat), "place": settings.weather_place or None,
                             "country": loc.get("country") or None}
        result["brief"] = {"time": settings.brief_time, "timezone": settings.timezone,
                           "today": mongo["today"], "today_exists": mongo["has_brief"]}
        result["setup_complete"] = not missing
        result["setup_missing"] = missing
    return result
