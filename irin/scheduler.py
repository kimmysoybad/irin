"""The automatic morning brief.

The backend makes today's brief at the brief time from Settings, in the Settings time zone.
It also catches up: if the brief time has passed and today's brief is missing (the PC was
off or asleep), the brief is made at the next check. A brief that already exists is never
replaced, so a brief the user regenerated stays.

The decision is a pure function (`brief_due`), so it can be tested without a clock.
The loop re-reads the settings on every pass and wakes at least every 60 seconds, so a new
brief time or time zone and a wake from sleep are picked up without a restart.
"""
from __future__ import annotations

import asyncio
import logging
import threading
import time as _time
from datetime import datetime, time, timedelta
from typing import Callable

from pymongo.errors import PyMongoError

from . import defaults as D

log = logging.getLogger("irin.scheduler")


def parse_brief_time(value: str) -> time:
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


def brief_due(now: datetime, brief_time: str, has_brief: bool) -> bool:
    """True when today's brief should be made now.

    `now` is the current time in the user's time zone. The brief is due once the brief time
    has been reached today and no brief exists for today's date. This also covers the
    catch-up after startup or after the PC wakes from sleep.
    """
    if has_brief:
        return False
    return now.time().replace(second=0, microsecond=0) >= parse_brief_time(brief_time)


def seconds_until_next_check(now: datetime, brief_time: str,
                             max_sleep: float = D.SCHEDULER_MAX_SLEEP_SECONDS) -> float:
    """How long to sleep: until the brief time if it is sooner, but never more than max_sleep."""
    target = datetime.combine(now.date(), parse_brief_time(brief_time), tzinfo=now.tzinfo)
    if target <= now:
        return float(max_sleep)
    return max(1.0, min(float(max_sleep), (target - now).total_seconds()))


def wait_until(check: Callable[[], bool], timeout: float, interval: float,
               stop: threading.Event | None = None) -> bool:
    """Call `check` until it returns True or `timeout` seconds pass. Returns the last result."""
    deadline = _time.monotonic() + timeout
    while True:
        try:
            if check():
                return True
        except Exception:  # noqa: BLE001 - "not up yet" in any form
            pass
        remaining = deadline - _time.monotonic()
        if remaining <= 0 or (stop is not None and stop.is_set()):
            return False
        if stop is not None:
            if stop.wait(min(interval, remaining)):
                return False
        else:
            _time.sleep(min(interval, remaining))


class _NoModel:
    """Stands in for the Ollama client when Ollama did not come up in time."""

    def chat(self, **kwargs):
        raise ConnectionError("Ollama is not reachable")


def scheduler_tick(services, now: datetime | None = None,
                   ollama_wait: float = D.OLLAMA_WAIT_SECONDS,
                   ollama_interval: float = D.OLLAMA_WAIT_INTERVAL_SECONDS) -> float:
    """One pass of the scheduler. Makes today's brief if it is due. Returns seconds to sleep."""
    settings = services.settings()
    now = now or settings.now()
    day = now.date().isoformat()
    if not brief_due(now, settings.brief_time, services.briefs().get(day) is not None):
        return seconds_until_next_check(now, settings.brief_time)

    client = services.ollama()
    ready = bool(settings.model) and wait_until(
        lambda: services.ollama_up(timeout=D.STATUS_TIMEOUT_SECONDS),
        ollama_wait, ollama_interval, services.stopping)
    if settings.model and not ready:
        log.warning("Ollama not reachable after %ss, using the plain brief", int(ollama_wait))
    with services.brief_lock:
        if services.briefs().get(day) is not None:  # made by Regenerate meanwhile
            log.info("brief for %s already exists, skipping", day)
            return seconds_until_next_check(now, settings.brief_time)
        brief = services.make_brief(settings, now=now, client=client if ready else _NoModel(),
                                    overwrite=False)
    if brief is None:
        log.info("brief for %s already exists, skipping", day)
    else:
        log.info("brief for %s saved (source: %s)", brief["date"], brief["source"])
    return float(D.SCHEDULER_MAX_SLEEP_SECONDS)


async def run_scheduler(services, stop: asyncio.Event) -> None:
    """The background loop started in the app's lifespan. Blocking work runs in a thread."""
    log.info("scheduler started")
    while not stop.is_set():
        try:
            sleep = await asyncio.to_thread(scheduler_tick, services)
        except PyMongoError as exc:
            log.warning("scheduler: MongoDB not reachable (%s), retrying", type(exc).__name__)
            sleep = D.SCHEDULER_MAX_SLEEP_SECONDS
        except Exception as exc:  # noqa: BLE001 - keep the loop alive; never log details (may hold URLs)
            log.error("scheduler: brief failed (%s), retrying", type(exc).__name__)
            sleep = D.SCHEDULER_MAX_SLEEP_SECONDS
        try:
            await asyncio.wait_for(stop.wait(), timeout=sleep)
        except asyncio.TimeoutError:
            pass
    log.info("scheduler stopped")
