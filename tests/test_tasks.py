import json
from datetime import date, timedelta

import pytest

from irin.config import ollama_url
from irin.tasks import TaskError, parse_due
from irin.tools import ToolRunner


def test_parse_due():
    today = date(2026, 12, 5)
    assert parse_due("today", today) == "2026-12-05"
    assert parse_due("Tomorrow", today) == "2026-12-06"
    assert parse_due("2026-12-31", today) == "2026-12-31"
    assert parse_due(None, today) is None
    assert parse_due("none", today) is None
    with pytest.raises(TaskError):
        parse_due("next week", today)
    with pytest.raises(TaskError):
        parse_due("2026-02-30", today)


def test_ollama_url():
    assert ollama_url(None) == "http://127.0.0.1:11434"
    assert ollama_url("0.0.0.0") == "http://127.0.0.1:11434"
    assert ollama_url("0.0.0.0:11500") == "http://127.0.0.1:11500"
    assert ollama_url("http://localhost:11434/") == "http://localhost:11434"
    assert ollama_url("[::]:11434") == "http://127.0.0.1:11434"
    assert ollama_url("https://my-box:8080") == "https://my-box:8080"


def test_add_list_complete(store):
    a = store.add("Buy milk", due="today")
    b = store.add("Write report", due="tomorrow", priority="high")
    c = store.add("Read a book")
    assert [a["task_id"], b["task_id"], c["task_id"]] == [1, 2, 3]
    assert a["due"] == date.today().isoformat()

    # Dated tasks first (soonest first), undated last.
    assert [t["title"] for t in store.list()] == ["Buy milk", "Write report", "Read a book"]
    assert [t["title"] for t in store.list(due="tomorrow")] == ["Write report"]

    done = store.complete(1)
    assert done["status"] == "done"
    assert [t["task_id"] for t in store.list("open")] == [2, 3]
    assert [t["task_id"] for t in store.list("done")] == [1]
    assert len(store.list("all")) == 3


def test_update_and_errors(store):
    store.add("Call mom")
    updated = store.update(1, due="2030-01-02", priority="low")
    assert updated["due"] == "2030-01-02" and updated["priority"] == "low"
    assert store.update(1, due="none")["due"] is None
    with pytest.raises(TaskError):
        store.complete(99)
    with pytest.raises(TaskError):
        store.add("   ")
    with pytest.raises(TaskError):
        store.update(1)


def test_overdue(store):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    store.add("Old thing", due=yesterday)
    store.add("Today thing", due="today")
    assert [t["title"] for t in store.list(overdue=True)] == ["Old thing"]


def test_tool_runner_never_raises(store):
    runner = ToolRunner(store)
    added = json.loads(runner.run("add_task", {"title": "Pay rent", "due": "tomorrow"}))
    assert added["added"]["task_id"] == 1
    assert "error" in json.loads(runner.run("complete_task", {"task_id": "abc"}))
    assert "error" in json.loads(runner.run("no_such_tool", {}))
    # Arguments as a JSON string and task ids like "#1" are accepted.
    done = json.loads(runner.run("complete_task", '{"task_id": "#1"}'))
    assert done["completed"]["status"] == "done"
