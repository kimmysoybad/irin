"""Shared test data: a calendar feed and a weather response (no network needed)."""

# Test day: Monday 2026-12-07, local time zone Asia/Jakarta (UTC+7).
SAMPLE_ICS = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Irin tests//EN
BEGIN:VEVENT
UID:standup@test
SUMMARY:Team standup
DTSTART;TZID=Asia/Jakarta:20261130T100000
DTEND;TZID=Asia/Jakarta:20261130T103000
RRULE:FREQ=WEEKLY;BYDAY=MO
EXDATE;TZID=Asia/Jakarta:20261214T100000
END:VEVENT
BEGIN:VEVENT
UID:holiday@test
SUMMARY:Company holiday
DTSTART;VALUE=DATE:20261207
DTEND;VALUE=DATE:20261208
END:VEVENT
BEGIN:VEVENT
UID:ny@test
SUMMARY:Call with New York team
DTSTART;TZID=America/New_York:20261206T200000
DTEND;TZID=America/New_York:20261206T210000
END:VEVENT
BEGIN:VEVENT
UID:deploy@test
SUMMARY:Late deploy
DTSTART:20261206T160000Z
DTEND:20261206T180000Z
END:VEVENT
BEGIN:VEVENT
UID:cancelled@test
SUMMARY:Cancelled meeting
STATUS:CANCELLED
DTSTART;TZID=Asia/Jakarta:20261207T130000
DTEND;TZID=Asia/Jakarta:20261207T140000
END:VEVENT
BEGIN:VEVENT
UID:dentist@test
SUMMARY:Dentist
LOCATION:Smile Clinic
DTSTART:20261207T150000
DTEND:20261207T160000
DESCRIPTION:Long description with a meeting link that must not reach the model
END:VEVENT
BEGIN:VEVENT
UID:tomorrow@test
SUMMARY:Tomorrow lunch
DTSTART;TZID=Asia/Jakarta:20261208T120000
DTEND;TZID=Asia/Jakarta:20261208T130000
END:VEVENT
END:VCALENDAR
"""

SAMPLE_FORECAST = {
    "current": {"time": "2026-12-07T06:45", "temperature_2m": 26.4},
    "daily": {
        "time": ["2026-12-07"],
        "weather_code": [2],
        "temperature_2m_max": [33.2],
        "temperature_2m_min": [24.6],
        "precipitation_probability_max": [20],
    },
}
