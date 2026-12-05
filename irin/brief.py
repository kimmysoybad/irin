"""The morning brief: gather today's facts, let the model write a short brief, save it.

Each source (tasks, weather, calendar) is collected separately, so one failing source
becomes a short "unavailable" note instead of breaking the whole brief. If the model
cannot be reached, a plain-text brief is built from the same facts, so a brief always exists.
Every date and time here is in the time zone from the user's settings.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Callable

from ollama import Client
from pymongo import ASCENDING
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from .agent import clean_reply
from .calendar_feed import CalendarError, events_for_day, fetch_ics, format_event
from .defaults import CHAT_TIMEOUT_SECONDS
from .settings import Settings
from .tasks import TaskStore
from .weather import fetch_weather, format_weather

BRIEF_PROMPT = """You are Irin, a personal assistant and secretary{user_part}.
Write today's morning brief in {language}, to be read aloud.

Rules:
- Use ONLY the facts below. Never invent events, tasks, times or weather.
- A task is overdue only if it is listed under "Overdue tasks".
- No remarks about the facts themselves (such as "the report is reliable" or "no other updates").
- Start with a short greeting that fits the time of day, then weather, then today's events
  in time order, then tasks (overdue and due today first).
- End with one practical suggestion for what to do first.
- If a source is marked unavailable, mention it in a few words.
- Plain sentences, no markdown, no lists, under 130 words.

Facts:
{facts}"""


def _greeting(now: datetime) -> str:
    if now.hour < 12:
        return "Good morning"
    if now.hour < 18:
        return "Good afternoon"
    return "Good evening"


def _task_line(t: dict) -> str:
    extra = []
    if t["due"]:
        extra.append(f"due {t['due']}")
    if t["priority"] == "high":
        extra.append("high priority")
    suffix = f" ({', '.join(extra)})" if extra else ""
    return f"#{t['task_id']} {t['title']}{suffix}"


def collect_facts(
    store: TaskStore,
    settings: Settings,
    now: datetime,
    weather_fn: Callable[[str, str], dict] = fetch_weather,
    ics_fn: Callable[[str, str], str] = fetch_ics,
) -> dict:
    today = now.date()
    facts: dict = {
        "date": today.isoformat(),
        "weekday": now.strftime("%A"),
        "time": now.strftime("%H:%M"),
        "greeting": _greeting(now),
        "weather": None,
        "events": [],
        "unavailable": [],
    }

    # Tasks
    try:
        open_tasks = store.list("open", limit=500)
        week_end = (today + timedelta(days=7)).isoformat()
        facts["tasks_overdue"] = [t for t in open_tasks if t["due"] and t["due"] < facts["date"]]
        facts["tasks_today"] = [t for t in open_tasks if t["due"] == facts["date"]]
        facts["tasks_soon"] = [t for t in open_tasks if t["due"] and facts["date"] < t["due"] <= week_end]
        facts["tasks_undated"] = [t for t in open_tasks if not t["due"]]
    except Exception:  # noqa: BLE001 - one source must not break the brief
        facts["unavailable"].append("tasks")
        facts.update(tasks_overdue=[], tasks_today=[], tasks_soon=[], tasks_undated=[])

    # Weather
    if settings.weather_lat and settings.weather_lon:
        try:
            facts["weather"] = format_weather(weather_fn(settings.weather_lat, settings.weather_lon),
                                              settings.weather_place)
        except Exception:  # noqa: BLE001
            facts["unavailable"].append("weather")

    # Calendar (each feed separately; the URL itself is never shown)
    if settings.calendar_ics_urls:
        tz = now.tzinfo
        labels = settings.calendar_labels
        for i, url in enumerate(settings.calendar_ics_urls, start=1):
            label = f"calendar {i}" if len(settings.calendar_ics_urls) > 1 else "calendar"
            if i <= len(labels) and labels[i - 1]:
                label = f"calendar '{labels[i - 1]}'"
            try:
                facts["events"].extend(events_for_day(ics_fn(url, label), today, tz))
            except CalendarError:
                facts["unavailable"].append(label)
            except Exception:  # noqa: BLE001 - e.g. a feed that is not valid iCal
                facts["unavailable"].append(label)
        facts["events"].sort(key=lambda e: (not e["all_day"], e["start"] if e["start"] != "earlier" else "00:00"))
        facts["calendar_configured"] = True
    else:
        facts["calendar_configured"] = False
    return facts


def facts_to_text(facts: dict) -> str:
    lines = [f"Now: {facts['weekday']} {facts['date']}, {facts['time']} ({facts['greeting'].lower()})"]
    if facts["weather"]:
        lines.append(f"Weather: {facts['weather']}")
    if facts.get("calendar_configured"):
        if facts["events"]:
            lines.append("Calendar today:")
            lines += [f"- {format_event(e)}" for e in facts["events"]]
        elif "calendar" not in " ".join(facts["unavailable"]):
            lines.append("Calendar today: no events")
    else:
        # Say so explicitly, otherwise the model may claim "no events today".
        lines.append("Calendar: not connected (do not mention events)")
    sections = [
        ("Overdue tasks", facts["tasks_overdue"]),
        ("Tasks due today", facts["tasks_today"]),
        ("Due in the next 7 days", facts["tasks_soon"]),
    ]
    for title, tasks in sections:
        if tasks:
            lines.append(f"{title}:")
            lines += [f"- {_task_line(t)}" for t in tasks]
    if not (facts["tasks_overdue"] or facts["tasks_today"]):
        lines.append("Tasks due today: none")
    if facts["tasks_undated"]:
        lines.append(f"Open tasks without a due date: {len(facts['tasks_undated'])}")
    if facts["unavailable"]:
        lines.append(f"Unavailable this morning: {', '.join(facts['unavailable'])}")
    return "\n".join(lines)


def fallback_brief(facts: dict) -> str:
    """A plain brief built without the model, used when Ollama is not reachable."""
    parts = [f"{facts['greeting']}! It's {facts['weekday']}, {facts['date']}."]
    if facts["weather"]:
        parts.append(f"Weather: {facts['weather']}.")
    if facts["events"]:
        parts.append("Today: " + "; ".join(format_event(e) for e in facts["events"]) + ".")
    elif facts.get("calendar_configured"):
        parts.append("No events on your calendar today.")
    if facts["tasks_overdue"]:
        parts.append("Overdue: " + "; ".join(_task_line(t) for t in facts["tasks_overdue"]) + ".")
    if facts["tasks_today"]:
        parts.append("Due today: " + "; ".join(_task_line(t) for t in facts["tasks_today"]) + ".")
    if not (facts["tasks_overdue"] or facts["tasks_today"]):
        parts.append("No tasks due today.")
    if facts["unavailable"]:
        parts.append(f"(Unavailable: {', '.join(facts['unavailable'])}.)")
    return " ".join(parts)


def write_with_model(facts: dict, settings: Settings, client: Client | None = None) -> str:
    if not settings.model:
        raise RuntimeError("no model is chosen yet")
    client = client or Client(host=settings.ollama_host, timeout=CHAT_TIMEOUT_SECONDS)
    user_part = f" for {settings.user_name}" if settings.user_name else ""
    prompt = BRIEF_PROMPT.format(user_part=user_part, language=settings.language, facts=facts_to_text(facts))
    response = client.chat(
        model=settings.model,
        messages=[{"role": "user", "content": prompt}],
        think=False,
        options={"temperature": settings.temperature, "num_ctx": settings.num_ctx},
    )
    text = clean_reply(response.message.content)
    if not text:
        raise RuntimeError("model returned an empty brief")
    return text


class BriefStore:
    """Saved briefs, one per local date."""

    def __init__(self, db: Database, ensure_indexes: bool = True):
        self.briefs = db["briefs"]
        if ensure_indexes:
            self.ensure_indexes()

    def ensure_indexes(self) -> None:
        self.briefs.create_index([("date", ASCENDING)], unique=True)

    def get(self, day: date | str) -> dict | None:
        key = day if isinstance(day, str) else day.isoformat()
        return self.briefs.find_one({"date": key}, {"_id": 0})

    def save(self, day: str, text: str, source: str, model: str | None, facts_text: str,
             overwrite: bool = True) -> dict | None:
        """Save the day's brief. With overwrite=False an existing brief is kept and None is returned."""
        doc = {
            "date": day,
            "text": text,
            "source": source,  # "model" or "fallback"
            "model": model,
            "facts": facts_text,
            "created_at": datetime.now(timezone.utc),
        }
        if overwrite:
            self.briefs.replace_one({"date": day}, doc, upsert=True)
        else:
            try:
                self.briefs.insert_one(doc)
            except DuplicateKeyError:
                return None
        return {k: v for k, v in doc.items() if k != "_id"}


def make_brief(store: TaskStore, settings: Settings, now: datetime | None = None,
               client: Client | None = None, overwrite: bool = True, **collect_kwargs) -> dict | None:
    """Collect facts, write the brief (model first, plain fallback second) and save it.

    With overwrite=False (the scheduler) an existing brief for the day is never replaced,
    and None is returned if one appeared meanwhile.
    """
    now = now or settings.now()
    facts = collect_facts(store, settings, now, **collect_kwargs)
    try:
        text, source, model = write_with_model(facts, settings, client), "model", settings.model
    except Exception:  # noqa: BLE001 - Ollama down, model missing, timeout...
        text, source, model = fallback_brief(facts), "fallback", None
    return BriefStore(store.db).save(
        facts["date"], text, source, model, facts_to_text(facts), overwrite=overwrite)
