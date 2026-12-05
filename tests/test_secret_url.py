"""The secret calendar link never reaches an API response, a log record or the model.

The real `fetch_ics` (httpx) fetches from a local HTTP server, so httpx really logs its
requests; capturing every record at DEBUG proves the app keeps those logs quiet.
"""
import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from irin.calendar_feed import fetch_ics

from .conftest import FakeOllama, finish_setup, reply
from .fixtures import SAMPLE_ICS

TOKEN = "private-S3CRETtoken42"


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == f"/calendar/ical/{TOKEN}/basic.ics":
            body = SAMPLE_ICS.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/calendar")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args):  # keep the test server quiet
        pass


@pytest.fixture
def ics_server():
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def test_secret_url_never_in_responses_logs_or_prompts(make_client, ics_server, caplog, monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    secret_url = f"{ics_server}/calendar/ical/{TOKEN}/basic.ics"
    missing_url = f"{ics_server}/calendar/ical/{TOKEN}-gone/basic.ics"
    fake = FakeOllama(script=[reply("Your brief."), reply("Your second brief.")])
    client = make_client(ollama_fake=fake, ics_fetch=fetch_ics)  # the real fetcher
    caplog.set_level(logging.DEBUG)  # capture every record from every logger
    for name in ("irin", "irin.api", "irin.settings", "irin.scheduler", "irin.brief", "irin.chat"):
        caplog.set_level(logging.DEBUG, logger=name)  # restored after the test

    responses = []

    def call(method, path, **kwargs):
        r = client.request(method, path, **kwargs)
        responses.append(r)
        return r

    finish_setup(client)
    # Test a new link before saving it.
    r = call("post", "/api/settings/calendars/test", json={"url": secret_url})
    assert r.json()["ok"] is True, r.text
    # Save it, test the saved one, and test a link that fails.
    cal = call("post", "/api/settings/calendars", json={"url": secret_url, "label": "Personal"}).json()
    assert call("post", "/api/settings/calendars/test", json={"id": cal["id"]}).json()["ok"] is True
    failed = call("post", "/api/settings/calendars/test", json={"url": missing_url}).json()
    assert failed == {"ok": False, "events_today": None, "error": "HTTP 404"}
    # Replace the link, then put the good one back.
    call("patch", f"/api/settings/calendars/{cal['id']}", json={"url": missing_url})
    call("patch", f"/api/settings/calendars/{cal['id']}", json={"url": secret_url})
    # Invalid input that contains the link.
    assert call("post", "/api/settings/calendars", json={"url": [secret_url]}).status_code == 422
    assert call("post", "/api/settings/calendars", json={"url": secret_url, "label": 5}).status_code == 422
    # Regenerate the brief twice (the calendar is fetched each time), and read everything back.
    brief = call("post", "/api/brief/regenerate").json()["brief"]
    assert brief["source"] == "model"
    call("post", "/api/settings/calendars", json={"url": missing_url, "label": "Broken"})
    call("post", "/api/brief/regenerate")
    for path in ("/api/brief", "/api/settings", "/api/status", "/api/tasks", "/api/chat"):
        call("get", path)

    # The facts really came from the calendar (so the fetch worked) ...
    assert "Calendar today" in brief["facts"]
    # ... but the link and its path token appear nowhere.
    library_records = [r for r in caplog.records if r.name.startswith(("httpx", "httpcore", "pymongo"))]
    texts = [r.text for r in responses]
    texts += [rec.getMessage() for rec in caplog.records]
    texts += [json.dumps(c["messages"]) for c in fake.calls]
    for text in texts:
        assert TOKEN not in text, text
        assert secret_url not in text
    assert all(r.levelno >= logging.WARNING for r in library_records)
    # And the settings change log lines are there, without secrets.
    messages = [rec.getMessage() for rec in caplog.records]
    assert "calendar 1 added" in messages and "calendar 1 updated" in messages


def test_fetch_errors_never_contain_the_link():
    from irin.calendar_feed import CalendarError

    for bad in (f"http://127.0.0.1:1/{TOKEN}/basic.ics", f"http://[bad/{TOKEN}"):
        with pytest.raises(CalendarError) as info:
            fetch_ics(bad, "calendar", timeout=2)
        assert TOKEN not in str(info.value)
        assert info.value.__cause__ is None and info.value.__suppress_context__
