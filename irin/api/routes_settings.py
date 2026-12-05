"""Settings: read, change, reset, calendars (write-only links), place search, models."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict

from ..calendar_feed import CalendarError, events_for_day
from ..settings import SettingsError, timezone_names, validate_calendar_url
from .deps import get_services
from .services import Services

router = APIRouter(prefix="/api/settings", tags=["settings"])
log = logging.getLogger("irin.settings")


class CalendarIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str
    label: str | None = ""


class CalendarPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str | None = None
    label: str | None = None


class CalendarTest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str | None = None
    url: str | None = None


class ResetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fields: list[str] | None = None
    all: bool = False


def _public_calendar(cal: dict) -> dict:
    return {"id": cal["id"], "label": cal.get("label") or "", "set": bool(cal.get("url")), "kind": cal.get("kind") or ""}


@router.get("")
def get_settings(services: Services = Depends(get_services)):
    return services.settings_store().public()


@router.patch("")
def update_settings(patch: dict[str, Any] = Body(...), services: Services = Depends(get_services)):
    store = services.settings_store()
    store.update(patch)
    return store.public()


@router.post("/reset")
def reset_settings(body: ResetIn, services: Services = Depends(get_services)):
    store = services.settings_store()
    if body.all:
        store.reset(None)
    elif body.fields:
        store.reset(body.fields)
    else:
        raise SettingsError("fields", "give the fields to reset, or all: true")
    return store.public()


# Calendars -------------------------------------------------------------


@router.post("/calendars", status_code=201)
def add_calendar(body: CalendarIn, services: Services = Depends(get_services)):
    return _public_calendar(services.settings_store().add_calendar(body.url, body.label))


@router.patch("/calendars/{cal_id}")
def update_calendar(cal_id: str, body: CalendarPatch, services: Services = Depends(get_services)):
    if body.url is None and body.label is None:
        raise SettingsError("calendar", "give a new link, a new label, or both")
    try:
        cal = services.settings_store().update_calendar(cal_id, url=body.url, label=body.label)
    except KeyError:
        raise HTTPException(404, "No calendar with this id.") from None
    return _public_calendar(cal)


@router.delete("/calendars/{cal_id}")
def remove_calendar(cal_id: str, services: Services = Depends(get_services)):
    try:
        services.settings_store().remove_calendar(cal_id)
    except KeyError:
        raise HTTPException(404, "No calendar with this id.") from None
    return {"deleted": cal_id}


@router.post("/calendars/test")
def test_calendar(body: CalendarTest, services: Services = Depends(get_services)):
    """Fetch a saved calendar (by id) or a new link (by url) and count today's events."""
    if (body.id is None) == (body.url is None):
        raise SettingsError("calendar", "give either the id of a saved calendar or a new link")
    store = services.settings_store()
    if body.id is not None:
        try:
            url = store.calendar_url(body.id)
        except KeyError:
            raise HTTPException(404, "No calendar with this id.") from None
    else:
        url = validate_calendar_url(body.url)
    settings = store.load(services.infra)
    try:
        text = services.ics_fetch(url, "calendar")
    except CalendarError as exc:
        return {"ok": False, "events_today": None, "error": str(exc).removeprefix("calendar: ")}
    except Exception as exc:  # noqa: BLE001 - never show the message: it may hold the link
        return {"ok": False, "events_today": None, "error": f"could not fetch ({type(exc).__name__})"}
    try:
        count = len(events_for_day(text, settings.now().date(), settings.tz))
    except Exception:  # noqa: BLE001
        return {"ok": False, "events_today": None, "error": "the link did not return a valid iCal calendar"}
    log.info("calendar test ok (%d events today)", count)
    return {"ok": True, "events_today": count, "error": None}


# Helpers for the Settings page ----------------------------------------


@router.get("/places")
def search_places(q: str = Query(..., min_length=2, max_length=100), services: Services = Depends(get_services)):
    """City search through Open-Meteo geocoding. Only the typed name is sent."""
    try:
        results = services.place_search(q.strip())
    except Exception as exc:  # noqa: BLE001
        log.warning("place search failed (%s)", type(exc).__name__)
        raise HTTPException(502, f"Place search is not available right now ({type(exc).__name__}).") from None
    return {"results": results}


@router.get("/models")
def list_models(services: Services = Depends(get_services)):
    try:
        models = services.ollama_models()
    except Exception:  # noqa: BLE001
        return {"reachable": False, "models": []}
    return {"reachable": True, "models": models}


@router.get("/timezones")
def list_timezones():
    return {"timezones": sorted(timezone_names())}
