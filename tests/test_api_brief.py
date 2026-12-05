from .conftest import FakeOllama, finish_setup, reply


def test_no_brief_yet_shows_empty_state_and_setup_prompt(client):
    body = client.get("/api/brief").json()
    assert body["brief"] is None
    assert body["setup_complete"] is False
    assert body["setup_missing"] == ["model", "timezone", "location"]


def test_regenerate_uses_model_and_overwrites_today(make_client):
    fake = FakeOllama(script=[reply("First brief."), reply("Second brief.")])
    client = make_client(ollama_fake=fake)
    finish_setup(client)
    client.post("/api/tasks", json={"title": "Send invoice", "due": "today"})
    first = client.post("/api/brief/regenerate")
    assert first.status_code == 200, first.text
    assert first.json()["brief"]["text"] == "First brief."
    assert first.json()["brief"]["source"] == "model"
    assert first.json()["brief"]["model"] == "test-model:latest"
    prompt = fake.calls[0]["messages"][0]["content"]
    assert "Send invoice" in prompt and "Testville" in prompt

    client.post("/api/brief/regenerate")
    body = client.get("/api/brief").json()
    assert body["brief"]["text"] == "Second brief."
    assert body["date"] == body["brief"]["date"]
    assert body["setup_complete"] is True
    assert body["brief"]["created_at"]


def test_regenerate_falls_back_when_ollama_is_down(make_client):
    client = make_client(ollama_fake=FakeOllama(down=True))
    finish_setup(client)
    brief = client.post("/api/brief/regenerate").json()["brief"]
    assert brief["source"] == "fallback" and brief["model"] is None
    assert brief["text"].startswith("Good ")


def test_regenerate_without_model_gives_plain_brief(client, ollama):
    brief = client.post("/api/brief/regenerate").json()["brief"]
    assert brief["source"] == "fallback"
    assert ollama.calls == []  # no model chosen, so the model is not called
