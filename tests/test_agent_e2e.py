"""End-to-end test with the real model in Ollama. Slow, so it only runs with IRIN_E2E=1.

It checks what ends up in MongoDB, not the model's exact wording.
"""
import os
from datetime import date

import pytest

from irin.agent import Agent
from irin.config import settings
from irin.tools import ToolRunner

pytestmark = pytest.mark.skipif(os.getenv("IRIN_E2E") != "1", reason="set IRIN_E2E=1 to run")


def test_add_list_complete_by_voice_style_requests(store):
    calls = []
    agent = Agent(ToolRunner(store), settings)
    track = lambda name, args, result: calls.append(name)  # noqa: E731

    agent.chat("Add buy milk to my tasks for today.", on_tool=track)
    agent.chat("Also remind me to finish the project report tomorrow, it's high priority.", on_tool=track)

    open_tasks = store.list("open")
    titles = " | ".join(t["title"].lower() for t in open_tasks)
    assert len(open_tasks) == 2, open_tasks
    assert "milk" in titles and "report" in titles
    milk = next(t for t in open_tasks if "milk" in t["title"].lower())
    report = next(t for t in open_tasks if "report" in t["title"].lower())
    assert milk["due"] == date.today().isoformat()
    assert report["priority"] == "high"

    reply = agent.chat("What do I need to do today?", on_tool=track)
    assert "milk" in reply.lower()

    agent.chat("I bought the milk, mark it done.", on_tool=track)
    assert store.get(milk["task_id"])["status"] == "done"
    assert store.get(report["task_id"])["status"] == "open"
    assert "complete_task" in calls
