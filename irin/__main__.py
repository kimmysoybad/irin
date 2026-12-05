"""Terminal chat with Irin. Run with:  python -m irin"""
from __future__ import annotations

import sys

from pymongo.errors import PyMongoError

from .agent import Agent
from .config import settings
from .tasks import TaskStore
from .tools import ToolRunner

HELP = "Commands: /tasks (show open tasks), /reset (forget this chat), /quit"


def main() -> int:
    try:
        store = TaskStore.connect(settings.mongodb_uri, settings.db_name)
    except PyMongoError as exc:
        print(f"Cannot reach MongoDB at {settings.mongodb_uri}. Is mongod running?\n  {exc}")
        return 1

    agent = Agent(ToolRunner(store), settings)
    verbose = "--quiet" not in sys.argv

    def show_tool(name: str, args: dict, result: str) -> None:
        if verbose:
            print(f"  [tool] {name}({args}) -> {result}")

    print(f"Irin is ready (model: {settings.model}). {HELP}")
    while True:
        try:
            text = input("\nyou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not text:
            continue
        if text in ("/quit", "/exit"):
            return 0
        if text == "/reset":
            agent.reset()
            print("Chat history cleared.")
            continue
        if text == "/tasks":
            for t in store.list("open"):
                due = f" (due {t['due']})" if t["due"] else ""
                print(f"  #{t['task_id']} [{t['priority']}] {t['title']}{due}")
            continue
        if text == "/help":
            print(HELP)
            continue
        try:
            reply = agent.chat(text, on_tool=show_tool)
        except Exception as exc:  # keep the chat alive if Ollama hiccups
            print(f"  [error] {exc}")
            continue
        print(f"irin> {reply}")


if __name__ == "__main__":
    sys.exit(main())
