import time

from .conftest import FakeOllama, finish_setup


def test_health(client):
    assert client.get("/api/health").json() == {"ok": True}


def test_status_all_up(make_client):
    client = make_client(ollama_fake=FakeOllama(models=("test-model:latest", "other:1b")))
    finish_setup(client)
    client.post("/api/settings/calendars", json={"url": "https://calendar.google.com/x/private-zz/basic.ics",
                                                 "label": "Work"})
    body = client.get("/api/status").json()
    assert body["mongodb"] == {"up": True}
    assert body["ollama"] == {"up": True, "model": "test-model:latest", "model_pulled": True}
    assert body["calendar"] == {"configured": True, "count": 1, "labels": ["Work"]}
    assert body["weather"] == {"configured": True, "place": "Testville", "country": "Testland"}  # no coordinates
    assert body["brief"]["time"] == "07:00" and body["brief"]["timezone"] == "Asia/Jakarta"
    assert body["brief"]["today_exists"] is False
    assert body["setup_complete"] is True
    assert "private-zz" not in str(body) and "106.8" not in str(body)


def test_status_model_not_pulled_and_setup_missing(make_client):
    client = make_client(ollama_fake=FakeOllama(models=("other:1b",)))
    client.patch("/api/settings", json={"model": "test-model"})
    body = client.get("/api/status").json()
    assert body["ollama"]["model_pulled"] is False
    assert body["setup_complete"] is False and body["setup_missing"] == ["timezone", "location"]
    assert body["calendar"]["configured"] is False
    assert body["weather"] == {"configured": False, "place": None, "country": None}
    client.patch("/api/settings", json={"location": {"place": "Nowhere", "lat": 1, "lon": 2}})
    assert client.get("/api/status").json()["weather"] == {"configured": True, "place": "Nowhere", "country": None}


def test_status_answers_when_mongodb_and_ollama_are_down(make_client):
    client = make_client(mongodb_uri="mongodb://127.0.0.1:1", mongo_timeout_ms=300,
                         ollama_fake=FakeOllama(down=True))
    start = time.monotonic()
    r = client.get("/api/status")
    assert r.status_code == 200
    assert time.monotonic() - start < 10
    body = r.json()
    assert body["mongodb"] == {"up": False}
    assert body["ollama"]["up"] is False
    assert body["setup_complete"] is None
    assert body["weather"] == {"configured": None, "place": None, "country": None}
    assert client.get("/api/health").status_code == 200
    # Data endpoints say MongoDB is down instead of crashing.
    r = client.get("/api/tasks")
    assert r.status_code == 503 and r.json() == {"detail": "MongoDB is not reachable."}
