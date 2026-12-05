"""Today's brief: read it, or make a fresh one that replaces it."""
from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Depends

from ..settings import setup_missing
from .deps import get_services
from .services import Services

router = APIRouter(prefix="/api/brief", tags=["brief"])
log = logging.getLogger("irin.brief")


@router.get("")
def today_brief(services: Services = Depends(get_services)):
    store = services.settings_store()
    settings = store.load(services.infra)
    today = settings.now().date().isoformat()
    missing = setup_missing(store.doc())
    return {
        "date": today,
        "brief": services.briefs().get(today),
        "setup_complete": not missing,
        "setup_missing": missing,
    }


def _regenerate(services: Services) -> dict:
    settings = services.settings()
    with services.brief_lock:
        brief = services.make_brief(settings, overwrite=True)
    log.info("brief for %s regenerated (source: %s)", brief["date"], brief["source"])
    return brief


@router.post("/regenerate")
async def regenerate(services: Services = Depends(get_services)):
    # Calendar plus model can take a minute: run it in a thread, not on the event loop.
    brief = await asyncio.to_thread(_regenerate, services)
    return {"date": brief["date"], "brief": brief}
