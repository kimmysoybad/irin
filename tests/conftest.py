"""Shared fixtures. Tests only ever use the `irin_test*` databases, never `irin`."""
import os
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from ollama import ListResponse, Message
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from irin.api import create_app
from irin.api import services as services_module
from irin.config import InfraConfig
from irin.tasks import TaskStore
from irin.weather import parse_forecast

from .fixtures import SAMPLE_FORECAST, SAMPLE_ICS

TEST_DB = "irin_test"
MONGO_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
TEST_MODEL = "test-model:latest"
ALLOWED_ORIGIN = "http://127.0.0.1:8080"


@pytest.fixture(autouse=True)
def _never_touch_real_db(monkeypatch):
    """Fail any test that would open the real `irin` database."""
    original = services_module.Services.__init__

    def guarded(self, infra, *args, **kwargs):
        assert infra.db_name.startswith("irin_test"), f"tests must not use database {infra.db_name!r}"
        original(self, infra, *args, **kwargs)

    monkeypatch.setattr(services_module.Services, "__init__", guarded)


@pytest.fixture
def mongo():
    """A MongoClient with a clean `irin_test` database (dropped before and after)."""
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=2000, tz_aware=True)
    try:
        client.admin.command("ping")
    except PyMongoError:
        pytest.skip(f"MongoDB not reachable at {MONGO_URI}")
    for name in client.list_database_names():
        if name.startswith("irin_test"):
            client.drop_database(name)
    yield client
    for name in client.list_database_names():
        if name.startswith("irin_test"):
            client.drop_database(name)
    client.close()


@pytest.fixture
def store(mongo):
    """A TaskStore on the throwaway database."""
    return TaskStore(mongo[TEST_DB])


# ---------------------------------------------------------------- fakes


def tool_call(name, **args):
    return Message.ToolCall(function=Message.ToolCall.Function(name=name, arguments=args))


def reply(content="", calls=None):
    return SimpleNamespace(message=Message(role="assistant", content=content, tool_calls=calls))


class FakeOllama:
    """Stands in for ollama.Client. `script` is a list of replies; when empty it answers 'OK'."""

    def __init__(self, script=None, models=(TEST_MODEL,), down=False):
        self.script = list(script or [])
        self.models = list(models)
        self.down = down
        self.calls = []

    def chat(self, **kwargs):
        if self.down:
            raise ConnectionError("Failed to connect to Ollama")
        self.calls.append(kwargs)
        return self.script.pop(0) if self.script else reply("OK")

    def list(self):
        if self.down:
            raise ConnectionError("Failed to connect to Ollama")
        return ListResponse(models=[ListResponse.Model(model=m, size=1000) for m in self.models])


def fake_weather(lat, lon):
    return parse_forecast(SAMPLE_FORECAST)


def fake_ics(url, label):
    return SAMPLE_ICS


@pytest.fixture
def ollama():
    return FakeOllama()


@pytest.fixture
def make_client(mongo, ollama):
    """Build a TestClient for an app on `irin_test`, with fakes for every outside call."""
    clients = []

    def build(environ=None, ollama_fake=None, **overrides):
        fake = ollama_fake or ollama
        infra = InfraConfig(mongodb_uri=overrides.pop("mongodb_uri", MONGO_URI), db_name=TEST_DB,
                            allowed_origins=(ALLOWED_ORIGIN, "http://localhost:8080"))
        kwargs = dict(
            ollama_factory=lambda host, timeout: fake,
            ics_fetch=fake_ics,
            weather_fetch=fake_weather,
            place_search=lambda name: [],
        )
        kwargs.update(overrides)
        app = create_app(infra, environ or {}, start_scheduler=False, **kwargs)
        client = TestClient(app, headers={"Content-Type": "application/json"})
        client.__enter__()
        clients.append(client)
        return client

    yield build
    for c in clients:
        c.__exit__(None, None, None)


@pytest.fixture
def client(make_client):
    return make_client()


def finish_setup(client, timezone="Asia/Jakarta", model=TEST_MODEL):
    r = client.patch("/api/settings", json={
        "timezone": timezone, "model": model,
        "location": {"place": "Testville", "country": "Testland", "lat": -6.2, "lon": 106.8},
    })
    assert r.status_code == 200, r.text
    return r.json()
