"""User settings, stored in one MongoDB document (`settings`, `_id: "user"`).

`SettingsStore.load()` reads the document fresh every time and merges it over the
defaults in `irin.defaults`, so a change made in the app applies to the next chat, brief
or scheduler loop without a restart.

Calendar links are secrets (anyone with the link can read the calendar). They are kept in
the document but never returned by `public()`, never put in a repr and never logged.
"""
from __future__ import annotations

import logging
import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Mapping
from zoneinfo import ZoneInfo, available_timezones

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from . import defaults as D
from .calendar_feed import calendar_kind, normalize_calendar_url
from .config import InfraConfig

log = logging.getLogger("irin.settings")

DOC_ID = "user"
USER_FIELDS = tuple(D.DEFAULTS)
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class SettingsError(ValueError):
    """Invalid settings input. `field` names the offending field. The message never holds a URL."""

    def __init__(self, field_name: str, message: str):
        super().__init__(message)
        self.field = field_name


@lru_cache(maxsize=1)
def timezone_names() -> frozenset[str]:
    return frozenset(available_timezones())


@dataclass(frozen=True)
class Settings:
    """Everything the core needs for one chat or brief: infrastructure plus user settings."""

    ollama_host: str = "http://127.0.0.1:11434"
    model: str = D.DEFAULTS["model"]
    user_name: str = D.DEFAULTS["user_name"]
    language: str = D.DEFAULTS["language"]
    timezone: str = D.DEFAULTS["timezone"]
    brief_time: str = D.DEFAULTS["brief_time"]
    temperature: float = D.DEFAULTS["temperature"]
    num_ctx: int = D.DEFAULTS["num_ctx"]
    history_messages: int = D.DEFAULTS["history_messages"]
    max_tool_rounds: int = D.MAX_TOOL_ROUNDS
    # Secret: kept out of repr so a logged Settings object cannot leak a calendar link.
    calendar_ics_urls: tuple = field(default=(), repr=False)
    calendar_labels: tuple = ()
    weather_lat: str = ""
    weather_lon: str = ""
    weather_place: str = ""

    @property
    def tz(self) -> ZoneInfo:
        try:
            return ZoneInfo(self.timezone)
        except Exception:  # noqa: BLE001 - a bad stored value must not break the app
            return ZoneInfo("UTC")

    def now(self) -> datetime:
        return datetime.now(self.tz)


# ---------------------------------------------------------------- validation


def _text(name: str, value: Any, max_len: int, allow_empty: bool) -> str:
    if not isinstance(value, str):
        raise SettingsError(name, f"{name} must be text")
    value = value.strip()
    if not value and not allow_empty:
        raise SettingsError(name, f"{name} must not be empty")
    if len(value) > max_len:
        raise SettingsError(name, f"{name} must be at most {max_len} characters")
    return value


def _number(name: str, value: Any, integer: bool):
    lo, hi = D.BOUNDS[name]["min"], D.BOUNDS[name]["max"]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SettingsError(name, f"{name} must be a number between {lo} and {hi}")
    if integer:
        if isinstance(value, float) and not value.is_integer():
            raise SettingsError(name, f"{name} must be a whole number between {lo} and {hi}")
        value = int(value)
    else:
        value = float(value)
    if not lo <= value <= hi:
        raise SettingsError(name, f"{name} must be between {lo} and {hi}")
    return value


def validate_timezone(value: Any) -> str:
    if not isinstance(value, str) or value.strip() not in timezone_names():
        raise SettingsError("timezone", "timezone must be an IANA time zone name, such as Europe/Berlin")
    return value.strip()


def validate_brief_time(value: Any) -> str:
    if not isinstance(value, str) or not _TIME_RE.match(value.strip()):
        raise SettingsError("brief_time", "brief_time must be HH:MM in 24-hour time, such as 07:00")
    return value.strip()


def validate_location(value: Any) -> dict:
    if not isinstance(value, Mapping):
        raise SettingsError("location", "location must have place, country, lat and lon")
    place = _text("location.place", value.get("place"), D.MAX_PLACE_LENGTH, allow_empty=False)
    country = value.get("country") or ""
    country = _text("location.country", country, D.MAX_PLACE_LENGTH, allow_empty=True)
    coords = {}
    for key, limit in (("lat", 90), ("lon", 180)):
        v = value.get(key)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not -limit <= v <= limit:
            raise SettingsError(f"location.{key}", f"location.{key} must be a number between -{limit} and {limit}")
        coords[key] = float(v)
    return {"place": place, "country": country, **coords}


VALIDATORS = {
    "timezone": validate_timezone,
    "brief_time": validate_brief_time,
    "language": lambda v: _text("language", v, D.MAX_LANGUAGE_LENGTH, allow_empty=False),
    "user_name": lambda v: _text("user_name", v, D.MAX_USER_NAME_LENGTH, allow_empty=True),
    "model": lambda v: _text("model", v, D.MAX_MODEL_LENGTH, allow_empty=False),
    "temperature": lambda v: _number("temperature", v, integer=False),
    "num_ctx": lambda v: _number("num_ctx", v, integer=True),
    "history_messages": lambda v: _number("history_messages", v, integer=True),
    "location": validate_location,
}
UPDATABLE_FIELDS = tuple(VALIDATORS)  # calendars have their own methods
RESETTABLE_FIELDS = tuple(k for k in D.DEFAULTS if k != "calendars")


def validate_label(value: Any) -> str:
    return _text("label", value if value is not None else "", D.MAX_LABEL_LENGTH, allow_empty=True)


def validate_calendar_url(value: Any) -> str:
    """Check a calendar link. Errors never repeat the link."""
    if not isinstance(value, str) or not value.strip():
        raise SettingsError("url", "the calendar link is empty")
    if len(value.strip()) > D.MAX_CALENDAR_URL_LENGTH:
        raise SettingsError("url", f"the calendar link is longer than {D.MAX_CALENDAR_URL_LENGTH} characters")
    url = normalize_calendar_url(value)
    if url is None:
        raise SettingsError("url", "the calendar link must be an http, https or webcal address")
    return url


# ---------------------------------------------------------------- store


class SettingsStore:
    def __init__(self, db: Database):
        self.col = db["settings"]

    def doc(self) -> dict:
        return self.col.find_one({"_id": DOC_ID}) or {}

    def values(self, doc: dict | None = None) -> dict:
        """User values merged over the defaults (internal: includes calendar URLs)."""
        doc = self.doc() if doc is None else doc
        merged = {k: doc.get(k, v) for k, v in D.DEFAULTS.items()}
        merged["calendars"] = list(merged["calendars"] or [])
        return merged

    def load(self, infra: InfraConfig | None = None) -> Settings:
        return to_settings(self.values(), infra)

    def public(self, doc: dict | None = None) -> dict:
        """What the API returns: calendars without their links."""
        doc = self.doc() if doc is None else doc
        values = self.values(doc)
        values["calendars"] = [
            {"id": c["id"], "label": c.get("label") or "", "set": bool(c.get("url")), "kind": c.get("kind") or ""}
            for c in values["calendars"]
        ]
        updated = doc.get("updated_at")
        return {
            "values": values,
            "defaults": public_defaults(),
            "bounds": {k: dict(v) for k, v in D.BOUNDS.items()},
            "is_default": {k: k not in doc for k in D.DEFAULTS},
            "setup_complete": not setup_missing(doc),
            "setup_missing": setup_missing(doc),
            "updated_at": updated.isoformat() if updated else None,
        }

    def _set(self, changes: dict, unset: list[str] | None = None) -> None:
        update: dict = {"$set": {**changes, "updated_at": datetime.now(timezone.utc)}}
        if unset:
            update["$unset"] = {k: "" for k in unset}
        self.col.update_one({"_id": DOC_ID}, update, upsert=True)

    def update(self, patch: Mapping[str, Any]) -> list[str]:
        """Validate every field first, then save them together. Returns the changed field names."""
        unknown = [k for k in patch if k not in UPDATABLE_FIELDS]
        if unknown:
            raise SettingsError(unknown[0], f"unknown setting {unknown[0]!r}")
        changes = {k: VALIDATORS[k](v) for k, v in patch.items()}
        if changes:
            self._set(changes)
            log.info("settings updated: %s", ", ".join(sorted(changes)))
        return sorted(changes)

    def reset(self, fields: list[str] | None = None) -> list[str]:
        """Reset the given fields (or all resettable fields when None) to their defaults.

        Calendars are never reset: their links are write-only and could not be recovered.
        They are removed one at a time with `remove_calendar`.
        """
        names = list(RESETTABLE_FIELDS) if fields is None else list(fields)
        if "calendars" in names:
            raise SettingsError("calendars", "calendars are not reset; remove them one at a time")
        unknown = [k for k in names if k not in D.DEFAULTS]
        if unknown:
            raise SettingsError(unknown[0], f"unknown setting {unknown[0]!r}")
        if names:
            self._set({}, unset=names)
            log.info("settings reset to default: %s", "all fields" if fields is None else ", ".join(sorted(names)))
        return names

    # Calendars ---------------------------------------------------------

    def calendars(self) -> list[dict]:
        return self.values()["calendars"]

    def calendar_url(self, cal_id: str) -> str:
        for c in self.calendars():
            if c["id"] == cal_id:
                return c["url"]
        raise KeyError(cal_id)

    def add_calendar(self, url: Any, label: Any = "") -> dict:
        cals = self.calendars()
        if len(cals) >= D.MAX_CALENDARS:
            raise SettingsError("calendars", f"at most {D.MAX_CALENDARS} calendars")
        url = validate_calendar_url(url)
        cal = {"id": secrets.token_hex(4), "label": validate_label(label), "url": url, "kind": calendar_kind(url)}
        cals.append(cal)
        self._set({"calendars": cals})
        log.info("calendar %d added", len(cals))
        return cal

    def update_calendar(self, cal_id: str, url: Any = None, label: Any = None) -> dict:
        cals = self.calendars()
        for i, cal in enumerate(cals, start=1):
            if cal["id"] != cal_id:
                continue
            if url is not None:
                cal["url"] = validate_calendar_url(url)
                cal["kind"] = calendar_kind(cal["url"])
            if label is not None:
                cal["label"] = validate_label(label)
            self._set({"calendars": cals})
            log.info("calendar %d updated", i)
            return cal
        raise KeyError(cal_id)

    def remove_calendar(self, cal_id: str) -> None:
        cals = self.calendars()
        for i, cal in enumerate(cals, start=1):
            if cal["id"] == cal_id:
                del cals[i - 1]
                self._set({"calendars": cals})
                log.info("calendar %d removed", i)
                return
        raise KeyError(cal_id)

    # One-time import from the old .env ---------------------------------

    def import_env_once(self, environ: Mapping[str, str]) -> bool:
        """Copy the old personal .env keys into an empty settings document, once.

        Returns True if this call created the document. Any later call does nothing, so
        after the import the database is the source of truth.
        """
        if self.col.find_one({"_id": DOC_ID}, {"_id": 1}) is not None:
            return False
        doc, imported = env_settings(environ)
        doc.update(_id=DOC_ID, imported_from_env=True, updated_at=datetime.now(timezone.utc))
        try:
            self.col.insert_one(doc)  # insert, not upsert: a second process cannot import twice
        except DuplicateKeyError:
            return False
        if imported:
            log.info("imported settings from the environment: %s", ", ".join(imported))
        else:
            log.info("settings created with defaults (nothing to import from the environment)")
        return True


def env_settings(environ: Mapping[str, str]) -> tuple[dict, list[str]]:
    """Read the old personal .env keys. Invalid values are skipped (and named, never shown)."""
    doc: dict = {}
    imported: list[str] = []
    skipped: list[str] = []

    def get(key: str) -> str:
        return (environ.get(key) or "").strip()

    simple = {
        "IRIN_MODEL": ("model", str),
        "IRIN_LANGUAGE": ("language", str),
        "IRIN_USER_NAME": ("user_name", str),
        "IRIN_NUM_CTX": ("num_ctx", int),
        "IRIN_HISTORY_MESSAGES": ("history_messages", int),
    }
    for key, (name, cast) in simple.items():
        raw = get(key)
        if not raw:
            continue
        try:
            doc[name] = VALIDATORS[name](cast(raw))
            imported.append(name)
        except (ValueError, SettingsError):
            skipped.append(key)

    urls = [u.strip() for u in get("IRIN_CALENDAR_ICS_URLS").split(",") if u.strip()]
    cals = []
    for i, raw in enumerate(urls[: D.MAX_CALENDARS], start=1):
        try:
            url = validate_calendar_url(raw)
        except SettingsError:
            skipped.append(f"IRIN_CALENDAR_ICS_URLS (link {i})")
            continue
        cals.append({"id": secrets.token_hex(4), "label": "", "url": url, "kind": calendar_kind(url)})
    if cals:
        doc["calendars"] = cals
        imported.append(f"calendars ({len(cals)})")

    lat, lon = get("IRIN_WEATHER_LAT"), get("IRIN_WEATHER_LON")
    if lat and lon:
        try:
            doc["location"] = validate_location({
                "place": get("IRIN_WEATHER_PLACE") or "My location",
                "country": "",
                "lat": float(lat),
                "lon": float(lon),
            })
            imported.append("location")
        except (ValueError, SettingsError):
            skipped.append("IRIN_WEATHER_LAT/LON")
    if skipped:
        log.warning("settings import skipped invalid values: %s", ", ".join(skipped))
    return doc, imported


def setup_missing(doc: dict) -> list[str]:
    """Setup is unfinished while no model, no time zone or no location is set."""
    missing = []
    if not doc.get("model"):
        missing.append("model")
    if not doc.get("timezone"):
        missing.append("timezone")
    if not doc.get("location"):
        missing.append("location")
    return missing


def public_defaults() -> dict:
    return {k: (list(v) if isinstance(v, list) else v) for k, v in D.DEFAULTS.items()}


def to_settings(values: dict, infra: InfraConfig | None = None) -> Settings:
    loc = values.get("location") or None
    cals = [c for c in values.get("calendars") or [] if c.get("url")]
    return Settings(
        ollama_host=(infra or InfraConfig()).ollama_host,
        model=values["model"],
        user_name=values["user_name"],
        language=values["language"],
        timezone=values["timezone"],
        brief_time=values["brief_time"],
        temperature=float(values["temperature"]),
        num_ctx=int(values["num_ctx"]),
        history_messages=int(values["history_messages"]),
        calendar_ics_urls=tuple(c["url"] for c in cals),
        calendar_labels=tuple(c.get("label") or "" for c in cals),
        weather_lat=str(loc["lat"]) if loc else "",
        weather_lon=str(loc["lon"]) if loc else "",
        weather_place=(loc.get("place") or "") if loc else "",
    )
