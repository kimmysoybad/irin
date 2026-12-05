from datetime import date
from zoneinfo import ZoneInfo

from irin.calendar_feed import events_for_day, format_event
from irin.weather import format_weather, parse_forecast

from .fixtures import SAMPLE_FORECAST, SAMPLE_ICS

LOCAL_TZ = ZoneInfo("Asia/Jakarta")


def test_events_for_day_handles_recurrence_timezones_and_all_day():
    events = events_for_day(SAMPLE_ICS, date(2026, 12, 7), LOCAL_TZ)
    assert [format_event(e) for e in events] == [
        "all day: Company holiday",
        "until 01:00 (started yesterday): Late deploy",  # 23:00-01:00 local, crosses midnight
        "08:00-09:00: Call with New York team",      # 20:00 New York = 08:00 Jakarta next day
        "10:00-10:30: Team standup",                 # weekly recurrence
        "15:00-16:00: Dentist at Smile Clinic",      # floating time counts as local
    ]
    # Cancelled events and descriptions never appear.
    assert all("Cancelled" not in e["title"] for e in events)
    assert all("description" not in e for e in events)


def test_events_respect_exdate_and_exclusive_all_day_end():
    events = events_for_day(SAMPLE_ICS, date(2026, 12, 14), LOCAL_TZ)  # standup excluded by EXDATE
    assert [e["title"] for e in events] == []
    next_day = events_for_day(SAMPLE_ICS, date(2026, 12, 8), LOCAL_TZ)
    assert [e["title"] for e in next_day] == ["Tomorrow lunch"]  # holiday's DTEND is exclusive


def test_weather_parse_and_format():
    weather = parse_forecast(SAMPLE_FORECAST)
    assert weather["conditions"] == "partly cloudy"
    assert format_weather(weather, "Jakarta") == (
        "partly cloudy in Jakarta, 25-33°C, now 26°C, 20% chance of rain"
    )
    assert parse_forecast({})["conditions"] == "unknown conditions"
