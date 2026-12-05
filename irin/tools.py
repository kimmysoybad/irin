"""Tools Irin's model can call, described in the JSON-schema format Ollama expects.

The model never touches MongoDB directly. It asks for a tool by name with arguments,
Irin runs the matching Python function, and the JSON result goes back to the model.
"""
from __future__ import annotations

import json
from typing import Any, Callable

from .tasks import TaskError, TaskStore

TOOL_SCHEMAS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "add_task",
            "description": "Add a new task to the user's task list.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Short task title, e.g. 'Buy milk'."},
                    "due": {"type": "string", "description": "Due date: 'today', 'tomorrow' or YYYY-MM-DD. Omit if no date."},
                    "priority": {"type": "string", "enum": ["low", "normal", "high"], "description": "Default is normal."},
                    "notes": {"type": "string", "description": "Optional extra details."},
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_tasks",
            "description": "List the user's tasks. Use this before answering questions about tasks or before completing/updating one by name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {"type": "string", "enum": ["open", "done", "all"], "description": "Default is open."},
                    "due": {"type": "string", "description": "Only tasks due on this day: 'today', 'tomorrow' or YYYY-MM-DD."},
                    "overdue": {"type": "boolean", "description": "Only tasks whose due date has passed."},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "complete_task",
            "description": "Mark a task as done. Needs the task_id number (use list_tasks to find it).",
            "parameters": {
                "type": "object",
                "properties": {"task_id": {"type": "integer", "description": "The task's number, e.g. 3."}},
                "required": ["task_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_task",
            "description": "Change a task's title, due date, priority or notes. Needs the task_id number.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_id": {"type": "integer", "description": "The task's number, e.g. 3."},
                    "title": {"type": "string"},
                    "due": {"type": "string", "description": "'today', 'tomorrow', YYYY-MM-DD, or 'none' to remove the date."},
                    "priority": {"type": "string", "enum": ["low", "normal", "high"]},
                    "notes": {"type": "string"},
                },
                "required": ["task_id"],
            },
        },
    },
]


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("true", "1", "yes")


class ToolRunner:
    """Runs a tool call from the model and always returns a JSON string (never raises)."""

    def __init__(self, store: TaskStore):
        self.store = store
        self._handlers: dict[str, Callable[[dict], Any]] = {
            "add_task": lambda a: {"added": store.add(a.get("title", ""), a.get("due"), a.get("priority"), a.get("notes"))},
            "list_tasks": lambda a: {"tasks": store.list(a.get("status") or "open", a.get("due"), _as_bool(a.get("overdue", False)))},
            "complete_task": lambda a: {"completed": store.complete(a.get("task_id"))},
            "update_task": lambda a: {"updated": store.update(a.get("task_id"), a.get("title"), a.get("due"), a.get("priority"), a.get("notes"))},
        }

    def run(self, name: str, arguments: Any) -> str:
        if isinstance(arguments, str):  # some models send arguments as a JSON string
            try:
                arguments = json.loads(arguments) if arguments.strip() else {}
            except json.JSONDecodeError:
                return json.dumps({"error": "arguments were not valid JSON"})
        if not isinstance(arguments, dict):
            arguments = {}
        handler = self._handlers.get(name)
        if handler is None:
            return json.dumps({"error": f"unknown tool {name!r}"})
        try:
            return json.dumps(handler(arguments), ensure_ascii=False)
        except TaskError as exc:
            return json.dumps({"error": str(exc)}, ensure_ascii=False)
