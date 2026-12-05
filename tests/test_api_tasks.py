from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .conftest import TEST_DB, finish_setup


def _today(tz="Asia/Jakarta"):
    return datetime.now(ZoneInfo(tz)).date()


def test_add_list_filters_and_flags(client):
    finish_setup(client)
    today = _today()
    yesterday = (today - timedelta(days=1)).isoformat()
    assert client.post("/api/tasks", json={"title": "Old bill", "due": yesterday}).status_code == 201
    r = client.post("/api/tasks", json={"title": "Invoice", "due": "today", "priority": "high", "notes": "PDF"})
    assert r.status_code == 201
    assert r.json() == {"task_id": 2, "title": "Invoice", "due": today.isoformat(), "priority": "high",
                        "status": "open", "notes": "PDF", "overdue": False,
                        "completed_at": None}
    client.post("/api/tasks", json={"title": "Someday"})
    client.post("/api/tasks/3/complete")

    def titles(f):
        r = client.get(f"/api/tasks?filter={f}")
        assert r.status_code == 200, r.text
        return [t["title"] for t in r.json()["tasks"]]

    assert titles("open") == ["Old bill", "Invoice"]
    assert titles("done") == ["Someday"]
    assert titles("all") == ["Old bill", "Invoice", "Someday"]
    assert titles("overdue") == ["Old bill"]
    assert titles("today") == ["Invoice"]
    listed = client.get("/api/tasks").json()
    assert listed["today"] == today.isoformat()
    assert [t["overdue"] for t in listed["tasks"]] == [True, False]
    # Counts of open tasks per filter, independent of the filter asked for.
    for f in ("open", "done", "all", "overdue", "today"):
        assert client.get(f"/api/tasks?filter={f}").json()["counts"] == {"overdue": 1, "today": 1}
    client.post("/api/tasks/2/complete")
    assert client.get("/api/tasks?filter=done").json()["counts"] == {"overdue": 1, "today": 0}
    assert client.get("/api/tasks?filter=bogus").status_code == 422


def test_update_clears_due_and_notes(client):
    client.post("/api/tasks", json={"title": "Call mom", "due": "2030-01-02", "notes": "Sunday"})
    r = client.patch("/api/tasks/1", json={"priority": "low", "title": "Call mum"})
    assert r.json()["priority"] == "low" and r.json()["title"] == "Call mum"
    r = client.patch("/api/tasks/1", json={"due": None, "notes": None})
    assert r.json()["due"] is None and r.json()["notes"] is None
    assert client.patch("/api/tasks/1", json={}).status_code == 400
    assert client.patch("/api/tasks/1", json={"title": "  "}).json()["detail"] == "title must not be empty"


def test_task_errors_are_400_with_message(client):
    r = client.post("/api/tasks", json={"title": "x", "due": "next week"})
    assert r.status_code == 400
    assert "due must be" in r.json()["detail"]
    assert client.post("/api/tasks", json={"title": "  "}).json() == {"detail": "title is required"}
    assert client.post("/api/tasks/99/complete").json() == {"detail": "no task with task_id 99"}
    assert client.post("/api/tasks", json={"title": "x", "priority": "urgent"}).status_code == 400


def test_reopen_clears_completed_at(client, mongo):
    client.post("/api/tasks", json={"title": "Water plants"})
    client.post("/api/tasks/1/complete")
    assert mongo[TEST_DB]["tasks"].find_one({"task_id": 1})["completed_at"] is not None
    done = client.get("/api/tasks?filter=done").json()["tasks"][0]
    stored = mongo[TEST_DB]["tasks"].find_one({"task_id": 1})["completed_at"]
    assert done["completed_at"] == stored.isoformat() and done["completed_at"].endswith("+00:00")
    r = client.post("/api/tasks/1/reopen")
    assert r.status_code == 200 and r.json()["status"] == "open" and r.json()["task_id"] == 1
    assert r.json()["completed_at"] is None
    assert client.get("/api/tasks?filter=all").json()["tasks"][0]["completed_at"] is None
    assert mongo[TEST_DB]["tasks"].find_one({"task_id": 1})["completed_at"] is None
    assert client.post("/api/tasks/1/complete").json()["completed_at"] is not None


def test_delete_never_reuses_ids(client):
    client.post("/api/tasks", json={"title": "A"})
    client.post("/api/tasks", json={"title": "B"})
    assert client.delete("/api/tasks/2").json() == {"deleted": 2}
    assert client.delete("/api/tasks/2").status_code == 400
    assert client.post("/api/tasks", json={"title": "C"}).json()["task_id"] == 3
    assert [t["task_id"] for t in client.get("/api/tasks?filter=all").json()["tasks"]] == [1, 3]


def test_chat_tools_cannot_delete_or_reopen():
    from irin.tools import TOOL_SCHEMAS

    names = {t["function"]["name"] for t in TOOL_SCHEMAS}
    assert names == {"add_task", "list_tasks", "complete_task", "update_task"}


def test_chat_tool_results_stay_without_completed_at(store):
    import json

    from irin.tools import ToolRunner

    runner = ToolRunner(store)
    runner.run("add_task", {"title": "x"})
    result = json.loads(runner.run("complete_task", {"task_id": 1}))["completed"]
    assert "completed_at" not in result and "overdue" not in result
