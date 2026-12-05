"""Tasks: list with filters, add, edit, complete, reopen and delete (no model involved)."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict

from ..tasks import TaskError
from .deps import get_services
from .services import Services

router = APIRouter(prefix="/api/tasks", tags=["tasks"])

Filter = Literal["open", "done", "all", "overdue", "today"]


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str
    due: str | None = None
    priority: str | None = None
    notes: str | None = None


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = None
    due: str | None = None
    priority: str | None = None
    notes: str | None = None


def _with_flags(task: dict, today: str, completed_at=None) -> dict:
    task = dict(task)
    task["overdue"] = task["status"] == "open" and bool(task["due"]) and task["due"] < today
    task["completed_at"] = completed_at if task["status"] == "done" else None
    return task


def _completed_times(store, task_ids: list[int]) -> dict:
    """completed_at per task_id. The core keeps it out of task dicts, so chat tool results stay as they were."""
    docs = store.tasks.find({"task_id": {"$in": task_ids}}, {"_id": 0, "task_id": 1, "completed_at": 1})
    return {d["task_id"]: d.get("completed_at") for d in docs}


def _out(store, task: dict) -> dict:
    times = _completed_times(store, [task["task_id"]]) if task["status"] == "done" else {}
    return _with_flags(task, store.today().isoformat(), times.get(task["task_id"]))


@router.get("")
def list_tasks(
    filter: Filter = "open",
    limit: int = Query(200, ge=1, le=500),
    services: Services = Depends(get_services),
):
    settings = services.settings()
    store = services.tasks(settings)
    today = store.today().isoformat()
    if filter == "overdue":
        tasks = store.list("open", overdue=True, limit=limit)
    elif filter == "today":
        tasks = store.list("open", due="today", limit=limit)
    else:
        tasks = store.list(filter, limit=limit)
    times = _completed_times(store, [t["task_id"] for t in tasks if t["status"] == "done"])
    counts = {
        "overdue": store.tasks.count_documents({"status": "open", "due": {"$ne": None, "$lt": today}}),
        "today": store.tasks.count_documents({"status": "open", "due": today}),
    }
    return {"filter": filter, "today": today, "counts": counts,
            "tasks": [_with_flags(t, today, times.get(t["task_id"])) for t in tasks]}


@router.post("", status_code=201)
def add_task(body: TaskCreate, services: Services = Depends(get_services)):
    store = services.tasks(services.settings())
    return _out(store, store.add(body.title, body.due, body.priority, body.notes))


@router.patch("/{task_id}")
def update_task(task_id: int, body: TaskUpdate, services: Services = Depends(get_services)):
    store = services.tasks(services.settings())
    given = body.model_fields_set
    if "title" in given and not (body.title or "").strip():
        raise TaskError("title must not be empty")
    if "priority" in given and not (body.priority or "").strip():
        raise TaskError("priority must be one of low, normal, high")
    due = None
    if "due" in given:
        due = body.due if (body.due or "").strip() else "none"  # null or "" clears the date
    notes = None
    if "notes" in given:
        notes = body.notes or ""  # null or "" clears the notes
    task = store.update(task_id, title=body.title if "title" in given else None, due=due,
                        priority=body.priority if "priority" in given else None, notes=notes)
    return _out(store, task)


@router.post("/{task_id}/complete")
def complete_task(task_id: int, services: Services = Depends(get_services)):
    store = services.tasks(services.settings())
    return _out(store, store.complete(task_id))


@router.post("/{task_id}/reopen")
def reopen_task(task_id: int, services: Services = Depends(get_services)):
    store = services.tasks(services.settings())
    return _out(store, store.reopen(task_id))


@router.delete("/{task_id}")
def delete_task(task_id: int, services: Services = Depends(get_services)):
    store = services.tasks(services.settings())
    task = store.delete(task_id)
    return {"deleted": task["task_id"]}
