"""Same-origin JSON guard on state-changing endpoints, and safe error answers."""
from .conftest import ALLOWED_ORIGIN

STATE_CHANGING = [
    ("post", "/api/chat"),
    ("post", "/api/chat/reset"),
    ("post", "/api/brief/regenerate"),
    ("post", "/api/tasks"),
    ("patch", "/api/tasks/1"),
    ("post", "/api/tasks/1/complete"),
    ("post", "/api/tasks/1/reopen"),
    ("delete", "/api/tasks/1"),
    ("patch", "/api/settings"),
    ("post", "/api/settings/reset"),
    ("post", "/api/settings/calendars"),
    ("post", "/api/settings/calendars/test"),
    ("patch", "/api/settings/calendars/x"),
    ("delete", "/api/settings/calendars/x"),
]


def test_state_changing_requests_need_json(client):
    for method, path in STATE_CHANGING:
        for ctype in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data; boundary=x"):
            r = client.request(method, path, content=b"{}", headers={"Content-Type": ctype})
            assert r.status_code == 415, (method, path, ctype)
    r = client.request("post", "/api/tasks", content=b'{"title": "x"}', headers={"Content-Type": ""})
    assert r.status_code == 415


def test_foreign_origins_are_rejected(client):
    for method, path in STATE_CHANGING:
        for origin in ("https://evil.example", "null", "http://127.0.0.1:9999"):
            r = client.request(method, path, json={}, headers={"Origin": origin})
            assert r.status_code == 403, (method, path, origin)
    assert client.get("/api/tasks").status_code == 200  # nothing on reads
    assert client.get("/api/tasks", headers={"Origin": "https://evil.example"}).status_code == 200


def test_own_origin_and_charset_are_accepted(client):
    r = client.post("/api/tasks", json={"title": "ok"}, headers={"Origin": ALLOWED_ORIGIN})
    assert r.status_code == 201
    r = client.post("/api/tasks", content=b'{"title": "two"}',
                    headers={"Content-Type": "application/json; charset=utf-8", "Origin": "http://localhost:8080/"})
    assert r.status_code == 201
    assert client.post("/api/tasks", content=b'{"title": "no origin"}').status_code == 201


def test_no_cors_headers(client):
    r = client.options("/api/tasks", headers={"Origin": "https://evil.example",
                                              "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in r.headers
    r = client.get("/api/tasks", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers


def test_validation_errors_do_not_echo_input(client):
    secret = "https://calendar.example.com/private-ECHO999/basic.ics"
    r = client.post("/api/settings/calendars", json={"url": [secret], "label": "x"})
    assert r.status_code == 422
    assert "ECHO999" not in r.text and "input" not in r.json()["detail"][0]
    r = client.post("/api/settings/calendars", json={"url": secret, "label": "x", "extra": secret})
    assert r.status_code == 422 and "ECHO999" not in r.text


def test_unhandled_errors_answer_500_without_details(make_client, caplog):
    def boom(name):
        raise RuntimeError("https://calendar.example.com/private-BOOM777/basic.ics")

    client = make_client(place_search=boom)
    # place search catches errors itself; force an unexpected one elsewhere instead.
    app = client.app

    @app.get("/api/_boom")
    def _boom():
        raise RuntimeError("https://calendar.example.com/private-BOOM777/basic.ics")

    r = client.get("/api/_boom")
    assert r.status_code == 500
    assert r.json() == {"detail": "Internal error (RuntimeError)."}
    assert all("BOOM777" not in rec.getMessage() for rec in caplog.records)
    assert "BOOM777" not in client.get("/api/settings/places?q=Berlin").text
