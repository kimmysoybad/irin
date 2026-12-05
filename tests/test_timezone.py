"""Every "today" follows the time zone in Settings, never the machine clock.

Etc/GMT-14 (UTC+14) and Etc/GMT+12 (UTC-12) are 26 hours apart, so their dates always
differ: these tests do not depend on when they run.
"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from irin.settings import Settings
from irin.tasks import TaskStore

from .conftest import FakeOllama, TEST_DB, finish_setup

EAST, WEST = "Etc/GMT-14", "Etc/GMT+12"


def test_task_store_today_follows_its_time_zone(mongo):
    east = TaskStore(mongo[TEST_DB], tz=ZoneInfo(EAST))
    west = TaskStore(mongo[TEST_DB], tz=ZoneInfo(WEST), ensure_indexes=False)
    assert east.today() > west.today()
    added = east.add("Due east-today", due="today")
    assert added["due"] == datetime.now(ZoneInfo(EAST)).date().isoformat()
    # West's "today" is before east's today, so a task due then is overdue only in the east.
    west_task = west.add("Due west-today", due="today")
    assert [t["title"] for t in east.list(overdue=True)] == ["Due west-today"]
    assert west.list(overdue=True) == []
    assert [t["task_id"] for t in west.list(due="today")] == [west_task["task_id"]]


def test_api_uses_settings_time_zone_and_applies_changes_without_restart(client):
    finish_setup(client, timezone=EAST)
    east_today = datetime.now(ZoneInfo(EAST)).date().isoformat()
    assert client.get("/api/tasks").json()["today"] == east_today
    assert client.get("/api/brief").json()["date"] == east_today
    client.post("/api/tasks", json={"title": "x", "due": "today"})
    assert client.get("/api/tasks?filter=today").json()["tasks"][0]["due"] == east_today

    client.patch("/api/settings", json={"timezone": WEST})
    west_today = datetime.now(ZoneInfo(WEST)).date().isoformat()
    assert client.get("/api/tasks").json()["today"] == west_today
    assert client.get("/api/tasks?filter=overdue").json()["tasks"] == []


def test_brief_date_and_greeting_use_settings_time_zone(make_client):
    client = make_client(ollama_fake=FakeOllama(down=True))
    finish_setup(client, timezone=EAST)
    brief = client.post("/api/brief/regenerate").json()["brief"]
    now = datetime.now(ZoneInfo(EAST))
    assert brief["date"] == now.date().isoformat()
    assert brief["source"] == "fallback"
    assert now.strftime("%A") in brief["text"]


def test_chat_prompt_has_local_date(make_client):
    fake = FakeOllama()
    client = make_client(ollama_fake=fake)
    finish_setup(client, timezone=EAST)
    client.post("/api/chat", json={"message": "hi"})
    system = fake.calls[0]["messages"][0]["content"]
    assert datetime.now(ZoneInfo(EAST)).strftime("%Y-%m-%d") in system
    assert "(UTC+1400)" in system


def test_settings_now_is_aware():
    now = Settings(timezone=EAST).now()
    assert now.utcoffset() == timedelta(hours=14)
    assert Settings(timezone="Not/AZone").tz == ZoneInfo("UTC")
