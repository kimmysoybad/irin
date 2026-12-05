"""Task storage in MongoDB.

Each task gets a short integer `task_id` (1, 2, 3, ...) in addition to MongoDB's `_id`.
Small models handle "complete task 3" far better than a 24-character ObjectId.
Dates are stored as "YYYY-MM-DD" strings, which sort correctly and are easy for the model to read.
"Today" (for 'today', 'tomorrow', overdue and due-today) is the date in the store's time zone,
which the app sets from the user's settings, never the container clock.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone, tzinfo

from pymongo import ASCENDING, MongoClient, ReturnDocument
from pymongo.collection import Collection
from pymongo.database import Database

PRIORITIES = ("low", "normal", "high")
STATUSES = ("open", "done")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class TaskError(ValueError):
    """Raised for invalid task input. The message is shown to the model so it can retry."""


def parse_due(value: str | None, today: date | None = None) -> str | None:
    """Turn 'today', 'tomorrow' or 'YYYY-MM-DD' into a 'YYYY-MM-DD' string (or None)."""
    if value is None:
        return None
    text = str(value).strip().lower()
    if text in ("", "none", "null", "no", "no due date"):
        return None
    today = today or date.today()
    if text == "today":
        return today.isoformat()
    if text == "tomorrow":
        return (today + timedelta(days=1)).isoformat()
    if not _DATE_RE.match(text):
        raise TaskError(f"due must be 'today', 'tomorrow' or YYYY-MM-DD, got {value!r}")
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError as exc:
        raise TaskError(f"due is not a real date: {value!r}") from exc


def parse_priority(value: str | None) -> str:
    if value is None or str(value).strip() == "":
        return "normal"
    text = str(value).strip().lower()
    if text not in PRIORITIES:
        raise TaskError(f"priority must be one of {', '.join(PRIORITIES)}, got {value!r}")
    return text


def parse_task_id(value) -> int:
    try:
        task_id = int(str(value).strip().lstrip("#"))
    except (TypeError, ValueError) as exc:
        raise TaskError(f"task_id must be a number, got {value!r}") from exc
    if task_id < 1:
        raise TaskError(f"task_id must be 1 or more, got {task_id}")
    return task_id


def _public(doc: dict) -> dict:
    """The fields the model and the user see (no MongoDB internals)."""
    return {
        "task_id": doc["task_id"],
        "title": doc["title"],
        "due": doc.get("due"),
        "priority": doc.get("priority", "normal"),
        "status": doc.get("status", "open"),
        "notes": doc.get("notes") or None,
    }


class TaskStore:
    def __init__(self, db: Database, tz: tzinfo | None = None, ensure_indexes: bool = True):
        self.db = db
        self.tz = tz
        self.tasks: Collection = db["tasks"]
        self.counters: Collection = db["counters"]
        if ensure_indexes:
            self.ensure_indexes()

    def ensure_indexes(self) -> None:
        self.tasks.create_index([("task_id", ASCENDING)], unique=True)
        self.tasks.create_index([("status", ASCENDING), ("due", ASCENDING)])

    def today(self) -> date:
        """Today's date in the store's time zone (the system's local date if none is set)."""
        return datetime.now(self.tz).date() if self.tz is not None else date.today()

    @classmethod
    def connect(cls, uri: str, db_name: str, timeout_ms: int = 3000) -> "TaskStore":
        client = MongoClient(uri, serverSelectionTimeoutMS=timeout_ms)
        client.admin.command("ping")  # fail fast with a clear error if MongoDB is not running
        return cls(client[db_name])

    def _next_id(self) -> int:
        doc = self.counters.find_one_and_update(
            {"_id": "task_id"},
            {"$inc": {"seq": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return int(doc["seq"])

    def add(self, title: str, due: str | None = None, priority: str | None = None,
            notes: str | None = None) -> dict:
        title = (title or "").strip()
        if not title:
            raise TaskError("title is required")
        doc = {
            "task_id": self._next_id(),
            "title": title,
            "due": parse_due(due, self.today()),
            "priority": parse_priority(priority),
            "status": "open",
            "notes": (notes or "").strip() or None,
            "created_at": datetime.now(timezone.utc),
            "completed_at": None,
        }
        self.tasks.insert_one(doc)
        return _public(doc)

    def list(self, status: str = "open", due: str | None = None, overdue: bool = False,
             limit: int = 50) -> list[dict]:
        status = (status or "open").strip().lower()
        if status not in (*STATUSES, "all"):
            raise TaskError("status must be 'open', 'done' or 'all'")
        query: dict = {} if status == "all" else {"status": status}
        if overdue:
            query["due"] = {"$lt": self.today().isoformat()}
        elif due is not None:
            parsed = parse_due(due, self.today())
            if parsed is not None:
                query["due"] = parsed
        # Tasks with a due date first (soonest first), then tasks without one.
        docs = list(self.tasks.find(query).sort([("due", ASCENDING), ("task_id", ASCENDING)]).limit(limit))
        docs.sort(key=lambda d: (d.get("due") is None, d.get("due") or "", d["task_id"]))
        return [_public(d) for d in docs]

    def get(self, task_id) -> dict:
        task_id = parse_task_id(task_id)
        doc = self.tasks.find_one({"task_id": task_id})
        if doc is None:
            raise TaskError(f"no task with task_id {task_id}")
        return _public(doc)

    def complete(self, task_id) -> dict:
        task_id = parse_task_id(task_id)
        doc = self.tasks.find_one_and_update(
            {"task_id": task_id},
            {"$set": {"status": "done", "completed_at": datetime.now(timezone.utc)}},
            return_document=ReturnDocument.AFTER,
        )
        if doc is None:
            raise TaskError(f"no task with task_id {task_id}")
        return _public(doc)

    def update(self, task_id, title: str | None = None, due: str | None = None,
               priority: str | None = None, notes: str | None = None) -> dict:
        task_id = parse_task_id(task_id)
        changes: dict = {}
        if title is not None and str(title).strip():
            changes["title"] = str(title).strip()
        if due is not None:
            changes["due"] = parse_due(due, self.today())
        if priority is not None and str(priority).strip():
            changes["priority"] = parse_priority(priority)
        if notes is not None:
            changes["notes"] = str(notes).strip() or None
        if not changes:
            raise TaskError("nothing to update: give title, due, priority or notes")
        doc = self.tasks.find_one_and_update(
            {"task_id": task_id}, {"$set": changes}, return_document=ReturnDocument.AFTER
        )
        if doc is None:
            raise TaskError(f"no task with task_id {task_id}")
        return _public(doc)

    def reopen(self, task_id) -> dict:
        """Turn a done task back into an open one (web app only, not a chat tool)."""
        task_id = parse_task_id(task_id)
        doc = self.tasks.find_one_and_update(
            {"task_id": task_id},
            {"$set": {"status": "open", "completed_at": None}},
            return_document=ReturnDocument.AFTER,
        )
        if doc is None:
            raise TaskError(f"no task with task_id {task_id}")
        return _public(doc)

    def delete(self, task_id) -> dict:
        """Remove a task for good (web app only, not a chat tool).

        The counter is not touched, so a deleted task_id is never reused.
        """
        task_id = parse_task_id(task_id)
        doc = self.tasks.find_one_and_delete({"task_id": task_id})
        if doc is None:
            raise TaskError(f"no task with task_id {task_id}")
        return _public(doc)
