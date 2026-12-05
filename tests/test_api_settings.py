import logging

from irin import defaults

from .conftest import FakeOllama, TEST_DB, finish_setup

LINK = "https://calendar.google.com/calendar/ical/someone%40example.com/private-abc123token/basic.ics"


def test_defaults_on_first_run(client):
    body = client.get("/api/settings").json()
    assert body["values"]["timezone"] == defaults.DEFAULTS["timezone"]
    assert body["values"]["brief_time"] == "07:00"
    assert body["values"]["model"] == ""
    assert body["values"]["calendars"] == []
    assert body["defaults"]["num_ctx"] == 8192
    assert body["setup_complete"] is False
    assert all(body["is_default"].values())


def test_update_and_validation(client):
    r = client.patch("/api/settings", json={"timezone": "Europe/Berlin", "brief_time": "06:30",
                                            "language": "German", "user_name": "Sam", "temperature": 0.5,
                                            "num_ctx": 4096, "history_messages": 10})
    assert r.status_code == 200, r.text
    values = r.json()["values"]
    assert values["timezone"] == "Europe/Berlin" and values["brief_time"] == "06:30"
    assert values["temperature"] == 0.5 and values["num_ctx"] == 4096
    assert r.json()["is_default"]["timezone"] is False

    bad = [
        ({"timezone": "Mars/Base"}, "timezone"),
        ({"brief_time": "7:00"}, "brief_time"),
        ({"brief_time": "24:00"}, "brief_time"),
        ({"temperature": 3}, "temperature"),
        ({"temperature": "hot"}, "temperature"),
        ({"num_ctx": 100}, "num_ctx"),
        ({"num_ctx": 4096.5}, "num_ctx"),
        ({"history_messages": 1000}, "history_messages"),
        ({"language": ""}, "language"),
        ({"model": ""}, "model"),
        ({"location": {"place": "X", "lat": 95, "lon": 0}}, "location.lat"),
        ({"location": {"place": "", "lat": 1, "lon": 0}}, "location.place"),
        ({"calendars": []}, "calendars"),
        ({"nope": 1}, "nope"),
    ]
    for patch, field in bad:
        r = client.patch("/api/settings", json=patch)
        assert r.status_code == 400, (patch, r.text)
        assert r.json()["field"] == field, (patch, r.json())
    # A bad field in a patch saves nothing at all.
    client.patch("/api/settings", json={"language": "French", "num_ctx": 1})
    assert client.get("/api/settings").json()["values"]["language"] == "German"


def test_setup_complete_needs_model_timezone_and_location(client):
    finish_setup(client)
    assert client.get("/api/settings").json()["setup_complete"] is True
    client.post("/api/settings/reset", json={"fields": ["timezone"]})
    body = client.get("/api/settings").json()
    assert body["setup_missing"] == ["timezone"] and body["values"]["timezone"] == "UTC"


def test_calendar_links_are_write_only(client, caplog):
    caplog.set_level(logging.DEBUG)
    r = client.post("/api/settings/calendars", json={"url": LINK, "label": "Personal"})
    assert r.status_code == 201
    cal = r.json()
    assert cal == {"id": cal["id"], "label": "Personal", "set": True, "kind": "Google Calendar"}
    body = client.get("/api/settings")
    assert body.json()["values"]["calendars"] == [cal]
    assert "abc123token" not in body.text and "someone" not in body.text

    r = client.patch(f"/api/settings/calendars/{cal['id']}", json={"label": "Home"})
    assert r.json()["label"] == "Home"
    r = client.patch(f"/api/settings/calendars/{cal['id']}",
                     json={"url": "webcal://p01-caldav.icloud.com/published/2/secretpath"})
    assert r.json()["kind"] == "iCloud Calendar" and "secretpath" not in r.text
    second = client.post("/api/settings/calendars", json={"url": "https://example.org/x.ics"}).json()
    assert second["kind"] == "iCal link" and second["label"] == ""

    assert client.post("/api/settings/calendars", json={"url": "ftp://x/y"}).status_code == 400
    assert client.post("/api/settings/calendars", json={"url": "not a link"}).status_code == 400
    assert client.patch("/api/settings/calendars/nope", json={"label": "x"}).status_code == 404
    assert client.delete(f"/api/settings/calendars/{second['id']}").json() == {"deleted": second["id"]}
    assert len(client.get("/api/settings").json()["values"]["calendars"]) == 1

    messages = [rec.getMessage() for rec in caplog.records]
    assert "calendar 1 added" in messages and "calendar 1 updated" in messages
    assert "calendar 2 removed" in messages
    assert not any("abc123token" in m or "secretpath" in m for m in messages)


def test_reset_one_field_and_reset_all_keeps_calendars(client):
    finish_setup(client)
    client.post("/api/settings/calendars", json={"url": LINK, "label": "Work"})
    client.patch("/api/settings", json={"language": "Thai", "num_ctx": 4096})
    r = client.post("/api/settings/reset", json={"fields": ["language"]})
    assert r.json()["values"]["language"] == "English" and r.json()["values"]["num_ctx"] == 4096

    r = client.post("/api/settings/reset", json={"all": True})
    values = r.json()["values"]
    assert values["num_ctx"] == 8192 and values["model"] == "" and values["location"] is None
    # Calendar links are write-only, so Reset all never removes them.
    assert [c["label"] for c in values["calendars"]] == ["Work"]

    r = client.post("/api/settings/reset", json={"fields": ["calendars"]})
    assert r.status_code == 400 and r.json()["field"] == "calendars"
    assert client.post("/api/settings/reset", json={}).status_code == 400
    assert client.post("/api/settings/reset", json={"fields": ["bogus"]}).status_code == 400


def test_calendar_test_reports_today_count_or_error(make_client):
    def fetch(url, label):
        from irin.calendar_feed import CalendarError
        from .fixtures import SAMPLE_ICS

        if "broken" in url:
            raise CalendarError(f"{label}: HTTP 404")
        return SAMPLE_ICS if "good" in url else "this is not ical"

    client = make_client(ics_fetch=fetch)
    cal = client.post("/api/settings/calendars", json={"url": "https://example.org/good.ics"}).json()
    r = client.post("/api/settings/calendars/test", json={"id": cal["id"]})
    assert r.json()["ok"] is True and isinstance(r.json()["events_today"], int)
    r = client.post("/api/settings/calendars/test", json={"url": "https://example.org/broken.ics"})
    assert r.json() == {"ok": False, "events_today": None, "error": "HTTP 404"}
    r = client.post("/api/settings/calendars/test", json={"url": "https://example.org/other.ics"})
    assert r.json()["ok"] is False and "valid iCal" in r.json()["error"]
    assert client.post("/api/settings/calendars/test", json={}).status_code == 400
    assert client.post("/api/settings/calendars/test", json={"id": "nope"}).status_code == 404


def test_env_import_happens_once(make_client, mongo):
    old_env = {
        "IRIN_CALENDAR_ICS_URLS": "https://calendar.google.com/a/private-one/basic.ics, https://example.org/two.ics",
        "IRIN_WEATHER_LAT": "-6.2", "IRIN_WEATHER_LON": "106.8", "IRIN_WEATHER_PLACE": "Jakarta",
        "IRIN_MODEL": "some-model:7b", "IRIN_LANGUAGE": "Indonesian", "IRIN_USER_NAME": "Dewi",
        "IRIN_NUM_CTX": "16384", "IRIN_HISTORY_MESSAGES": "not-a-number",
    }
    client = make_client(environ=old_env)
    body = client.get("/api/settings").json()
    values = body["values"]
    assert values["model"] == "some-model:7b" and values["language"] == "Indonesian"
    assert values["user_name"] == "Dewi" and values["num_ctx"] == 16384
    assert values["history_messages"] == 24  # invalid value skipped
    assert values["location"] == {"place": "Jakarta", "country": "", "lat": -6.2, "lon": 106.8}
    assert [c["kind"] for c in values["calendars"]] == ["Google Calendar", "iCal link"]
    assert "private-one" not in str(body)
    # The time zone was never in .env, so setup still asks for it.
    assert body["setup_missing"] == ["timezone"]
    assert mongo[TEST_DB]["settings"].find_one({"_id": "user"})["imported_from_env"] is True

    # Later starts ignore .env: the database is the source of truth.
    client.patch("/api/settings", json={"language": "English"})
    again = make_client(environ={**old_env, "IRIN_MODEL": "other-model"})
    assert again.get("/api/settings").json()["values"]["model"] == "some-model:7b"
    assert again.get("/api/settings").json()["values"]["language"] == "English"


def test_empty_env_creates_default_document_once(make_client, mongo):
    make_client(environ={}).get("/api/settings")
    doc = mongo[TEST_DB]["settings"].find_one({"_id": "user"})
    assert doc["imported_from_env"] is True and "model" not in doc


def test_place_search_models_and_timezones(make_client):
    seen = []

    def search(name):
        seen.append(name)
        return [{"name": "Berlin", "country": "Germany", "admin": "Land Berlin",
                 "lat": 52.52, "lon": 13.41, "timezone": "Europe/Berlin"}]

    client = make_client(place_search=search, ollama_fake=FakeOllama(models=("b:1", "a:2")))
    r = client.get("/api/settings/places?q=Berlin")
    assert r.json()["results"][0]["timezone"] == "Europe/Berlin" and seen == ["Berlin"]
    assert client.get("/api/settings/places?q=B").status_code == 422
    assert [m["name"] for m in client.get("/api/settings/models").json()["models"]] == ["a:2", "b:1"]
    zones = client.get("/api/settings/timezones").json()["timezones"]
    assert "Europe/Berlin" in zones and "UTC" in zones

    def failing(name):
        raise ConnectionError("down")

    down = make_client(place_search=failing, ollama_fake=FakeOllama(down=True))
    assert down.get("/api/settings/places?q=Berlin").status_code == 502
    assert down.get("/api/settings/models").json() == {"reachable": False, "models": []}


def test_parse_places():
    from irin.weather import parse_places

    data = {"results": [{"name": "Lyon", "country": "France", "admin1": "Auvergne", "latitude": 45.7,
                         "longitude": 4.8, "timezone": "Europe/Paris"}, {"name": "No coords"}]}
    assert parse_places(data) == [{"name": "Lyon", "country": "France", "admin": "Auvergne",
                                   "lat": 45.7, "lon": 4.8, "timezone": "Europe/Paris"}]
    assert parse_places({}) == []


def test_settings_returns_bounds_from_defaults(client, monkeypatch):
    bounds = client.get("/api/settings").json()["bounds"]
    assert bounds == {k: dict(v) for k, v in defaults.BOUNDS.items()}
    assert set(bounds) == {"temperature", "num_ctx", "history_messages"}
    assert all(set(b) == {"min", "max", "step"} for b in bounds.values())
    # Changing a bound in irin/defaults.py changes the response and the validation.
    monkeypatch.setitem(defaults.BOUNDS, "num_ctx", {"min": 1024, "max": 4096, "step": 256})
    assert client.get("/api/settings").json()["bounds"]["num_ctx"] == {"min": 1024, "max": 4096, "step": 256}
    assert client.patch("/api/settings", json={"num_ctx": 8192}).status_code == 400
    assert client.patch("/api/settings", json={"num_ctx": 1024}).status_code == 200
