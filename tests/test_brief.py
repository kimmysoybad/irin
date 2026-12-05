import dataclasses
from datetime import datetime
from zoneinfo import ZoneInfo

from irin.brief import BriefStore, collect_facts, fallback_brief, facts_to_text, make_brief
from irin.calendar_feed import CalendarError
from irin.config import settings
from irin.weather import parse_forecast

from .fixtures import SAMPLE_FORECAST, SAMPLE_ICS

SECRET_URL = "https://calendar.example.com/private-SECRET123/basic.ics"
NOW = datetime(2026, 12, 7, 7, 0, tzinfo=ZoneInfo("Asia/Jakarta"))
TEST_SETTINGS = dataclasses.replace(
    settings, weather_lat="-6.20", weather_lon="106.85", weather_place="Jakarta",
    calendar_ics_urls=(SECRET_URL,),
)


def fake_weather(lat, lon):
    return parse_forecast(SAMPLE_FORECAST)


def fake_ics(url, label):
    return SAMPLE_ICS


def broken_ics(url, label):
    raise CalendarError(f"{label}: HTTP 404")


def _add_tasks(store):
    store.add("Pay electricity bill", due="2026-12-05")               # overdue
    store.add("Send invoice to client", due="2026-12-07", priority="high")  # today
    store.add("Book flights", due="2026-12-10")                       # this week
    store.add("Read a book")                                          # no date
    store.complete(store.add("Old done task", due="2026-12-07")["task_id"])


def test_collect_facts_sorts_tasks_and_sources(store):
    _add_tasks(store)
    facts = collect_facts(store, TEST_SETTINGS, NOW, weather_fn=fake_weather, ics_fn=fake_ics)
    assert [t["title"] for t in facts["tasks_overdue"]] == ["Pay electricity bill"]
    assert [t["title"] for t in facts["tasks_today"]] == ["Send invoice to client"]
    assert [t["title"] for t in facts["tasks_soon"]] == ["Book flights"]
    assert len(facts["tasks_undated"]) == 1
    assert facts["weather"].startswith("partly cloudy in Jakarta")
    assert [e["title"] for e in facts["events"]][:2] == ["Company holiday", "Late deploy"]
    assert facts["unavailable"] == []

    text = facts_to_text(facts)
    assert "Monday 2026-12-07, 07:00 (good morning)" in text
    assert "#2 Send invoice to client (due 2026-12-07, high priority)" in text
    assert "Old done task" not in text
    assert "meeting link" not in text  # event descriptions never reach the model


def test_no_calendar_is_stated_not_guessed(store):
    no_calendar = dataclasses.replace(TEST_SETTINGS, calendar_ics_urls=())
    facts = collect_facts(store, no_calendar, NOW, weather_fn=fake_weather, ics_fn=fake_ics)
    text = facts_to_text(facts)
    assert "Calendar: not connected" in text
    assert "no events" not in text
    assert "events" not in fallback_brief(facts).lower()


def test_failing_calendar_is_isolated_and_url_never_shown(store):
    _add_tasks(store)
    facts = collect_facts(store, TEST_SETTINGS, NOW, weather_fn=fake_weather, ics_fn=broken_ics)
    assert facts["unavailable"] == ["calendar"]
    text = facts_to_text(facts) + fallback_brief(facts)
    assert "Unavailable this morning: calendar" in text
    assert "SECRET123" not in text and "calendar.example.com" not in text
    assert "Send invoice to client" in text  # other sources still work


def test_make_brief_falls_back_when_model_unreachable(store):
    _add_tasks(store)

    class DeadClient:
        def chat(self, **kwargs):
            raise ConnectionError("Ollama is not running")

    brief = make_brief(store, TEST_SETTINGS, now=NOW, client=DeadClient(),
                       weather_fn=fake_weather, ics_fn=fake_ics)
    assert brief["source"] == "fallback"
    assert brief["text"].startswith("Good morning! It's Monday, 2026-12-07.")
    assert "Send invoice to client" in brief["text"] and "Dentist" in brief["text"]
    saved = BriefStore(store.db).get("2026-12-07")
    assert saved["text"] == brief["text"]
    # Making it again replaces the day's brief instead of adding a second one.
    make_brief(store, TEST_SETTINGS, now=NOW, client=DeadClient(), weather_fn=fake_weather, ics_fn=fake_ics)
    assert store.db["briefs"].count_documents({"date": "2026-12-07"}) == 1
