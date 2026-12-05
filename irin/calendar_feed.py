"""Today's events from iCal (.ics) feeds, such as Google Calendar's secret iCal address.

The feed URLs are secrets (anyone with the link can read the calendar), so they are
never printed or stored: errors are reported as "calendar 1", "calendar 2", ...
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, tzinfo
from urllib.parse import urlsplit

import httpx
import icalendar
import recurring_ical_events


class CalendarError(RuntimeError):
    """A calendar could not be read. The message never contains the feed URL."""


# Known calendar hosts, shown instead of the link. Only the host is looked at, never the path.
_KINDS = (
    ("calendar.google.com", "Google Calendar"),
    ("google.com", "Google Calendar"),
    ("outlook.office365.com", "Outlook"),
    ("outlook.live.com", "Outlook"),
    ("outlook.office.com", "Outlook"),
    ("icloud.com", "iCloud Calendar"),
    ("fastmail.com", "Fastmail"),
    ("proton.me", "Proton Calendar"),
    ("yahoo.com", "Yahoo Calendar"),
    ("zoho.com", "Zoho Calendar"),
)


def normalize_calendar_url(value: str) -> str | None:
    """Return a fetchable http(s) link, or None if it is not one. webcal:// becomes https://."""
    url = (value or "").strip()
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    scheme = parts.scheme.lower()
    if scheme == "webcal":
        url = "https" + url[len(parts.scheme):]
        scheme = "https"
    if scheme not in ("http", "https") or not parts.hostname or any(c.isspace() for c in url):
        return None
    return url


def calendar_kind(url: str) -> str:
    """A friendly name for the calendar provider, from the host only."""
    try:
        host = (urlsplit(url).hostname or "").lower()
    except ValueError:
        host = ""
    for suffix, kind in _KINDS:
        if host == suffix or host.endswith("." + suffix):
            return kind
    return "iCal link"


def fetch_ics(url: str, label: str = "calendar", timeout: float = 20.0) -> str:
    try:
        response = httpx.get(url, timeout=timeout, follow_redirects=True)
    except Exception as exc:  # noqa: BLE001 - httpx.InvalidURL is not an HTTPError
        # httpx error messages include the URL, so only the error type is kept.
        raise CalendarError(f"{label}: network error ({type(exc).__name__})") from None
    if response.status_code != 200:
        raise CalendarError(f"{label}: HTTP {response.status_code}")
    return response.text


def _to_local(value, tz: tzinfo) -> datetime:
    """Timed values become aware datetimes in the local zone. Floating times count as local."""
    if value.tzinfo is None:
        return value.replace(tzinfo=tz)
    return value.astimezone(tz)


def _end_of(component, start):
    if component.get("DTEND") is not None:
        return component.get("DTEND").dt
    if component.get("DURATION") is not None:
        return start + component.get("DURATION").dt
    # No end: an all-day event lasts one day, a timed event is an instant.
    return start + timedelta(days=1) if not isinstance(start, datetime) else start


def events_for_day(ics_text: str, day: date, tz: tzinfo) -> list[dict]:
    """Events overlapping `day` in time zone `tz`, sorted all-day first, then by start time.

    Handles recurring events (RRULE, EXDATE, moved occurrences), all-day events
    (whose DTEND is exclusive) and events that cross midnight.
    """
    calendar = icalendar.Calendar.from_ical(ics_text)
    day_start = datetime.combine(day, time.min, tzinfo=tz)
    day_end = day_start + timedelta(days=1)
    # Query a wider window, then filter exactly in local time below.
    occurrences = recurring_ical_events.of(calendar).between(day - timedelta(days=1), day + timedelta(days=2))

    events = []
    for comp in occurrences:
        if str(comp.get("STATUS", "")).upper() == "CANCELLED":
            continue
        start = comp.get("DTSTART").dt
        end = _end_of(comp, start)
        title = str(comp.get("SUMMARY", "")).strip() or "(no title)"
        location = str(comp.get("LOCATION", "")).strip() or None

        if not isinstance(start, datetime):  # all-day event: dates, end is exclusive
            end_date = end if not isinstance(end, datetime) else end.date()
            if start <= day < max(end_date, start + timedelta(days=1)):
                events.append({"all_day": True, "start": "all day", "end": "", "title": title,
                               "location": location, "_sort": (0, "")})
            continue

        start_local = _to_local(start, tz)
        end_local = _to_local(end if isinstance(end, datetime) else datetime.combine(end, time.min), tz)
        overlaps = (start_local < day_end and end_local > day_start) or (
            start_local == end_local and day_start <= start_local < day_end
        )
        if not overlaps:
            continue
        events.append({
            "all_day": False,
            "start": start_local.strftime("%H:%M") if start_local >= day_start else "earlier",
            "end": end_local.strftime("%H:%M") if end_local <= day_end else "tomorrow",
            "title": title,
            "location": location,
            "_sort": (1, start_local.isoformat()),
        })

    # Drop duplicates (the same event in two feeds) and sort.
    unique = {(e["title"], e["start"], e["end"]): e for e in events}
    result = sorted(unique.values(), key=lambda e: e["_sort"])
    for e in result:
        del e["_sort"]
    return result


def format_event(event: dict) -> str:
    if event["all_day"]:
        when = "all day"
    elif event["start"] == "earlier":  # started before today (crossed midnight)
        when = f"until {event['end']} (started yesterday)"
    elif event["end"] == "tomorrow":
        when = f"from {event['start']} (runs past midnight)"
    else:
        when = f"{event['start']}-{event['end']}"
    where = f" at {event['location']}" if event.get("location") else ""
    return f"{when}: {event['title']}{where}"
