"""Irin from the terminal.

    python -m irin                          chat (shows today's brief first)
    python -m irin brief                    make today's brief and print it
    python -m irin brief --if-missing       only if today's brief does not exist yet
    python -m irin brief --wait 180 --log   for scheduled runs: wait for MongoDB/Ollama, log to logs/
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
from pymongo.errors import PyMongoError

from .agent import Agent
from .brief import BriefStore, make_brief
from .config import settings
from .tasks import TaskStore
from .tools import ToolRunner

HELP = "Commands: /brief (new brief), /tasks (open tasks), /reset (forget this chat), /quit"
LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
log = logging.getLogger("irin")


def connect_store(wait_seconds: float = 0) -> TaskStore:
    deadline = time.monotonic() + wait_seconds
    while True:
        try:
            return TaskStore.connect(settings.mongodb_uri, settings.db_name)
        except PyMongoError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(5)


def wait_for_ollama(wait_seconds: float) -> bool:
    deadline = time.monotonic() + wait_seconds
    while True:
        try:
            httpx.get(f"{settings.ollama_host}/api/version", timeout=5).raise_for_status()
            return True
        except httpx.HTTPError:
            if time.monotonic() >= deadline:
                return False
            time.sleep(5)


def print_brief(brief: dict) -> None:
    note = "" if brief["source"] == "model" else "  (plain version: the model was not reachable)"
    print(f"\n=== Brief for {brief['date']} ==={note}\n{brief['text']}\n")


def run_brief(args) -> int:
    if args.log:
        LOG_DIR.mkdir(exist_ok=True)
        logging.basicConfig(filename=LOG_DIR / "brief.log", level=logging.INFO,
                            format="%(asctime)s %(levelname)s %(message)s")
        # httpx logs every request URL at INFO level, which would write the
        # secret calendar link into the log file. Only keep its warnings.
        for noisy in ("httpx", "httpcore"):
            logging.getLogger(noisy).setLevel(logging.WARNING)
    try:
        store = connect_store(args.wait)
    except PyMongoError as exc:
        log.error("MongoDB not reachable: %s", type(exc).__name__)
        print(f"Cannot reach MongoDB at {settings.mongodb_uri}. Is mongod running?")
        return 1
    today = datetime.now().astimezone().date()
    if args.if_missing:
        existing = BriefStore(store.db).get(today)
        if existing:
            log.info("brief for %s already exists, skipping", today)
            print_brief(existing)
            return 0
    if args.wait and not wait_for_ollama(args.wait):
        log.warning("Ollama not reachable after %ss, using the plain brief", args.wait)
    brief = make_brief(store, settings)
    log.info("brief for %s saved (source: %s)", brief["date"], brief["source"])
    print_brief(brief)
    return 0


def run_chat(args) -> int:
    try:
        store = connect_store()
    except PyMongoError as exc:
        print(f"Cannot reach MongoDB at {settings.mongodb_uri}. Is mongod running?\n  {exc}")
        return 1

    agent = Agent(ToolRunner(store), settings)
    briefs = BriefStore(store.db)

    def show_tool(name: str, tool_args: dict, result: str) -> None:
        if not args.quiet:
            print(f"  [tool] {name}({tool_args}) -> {result}")

    # Show today's brief first; make it now if the scheduled run missed it.
    brief = briefs.get(datetime.now().astimezone().date())
    if brief is None and not args.no_brief:
        print("Preparing today's brief...")
        brief = make_brief(store, settings)
    if brief:
        print_brief(brief)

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
        if text == "/brief":
            print_brief(make_brief(store, settings))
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="irin", description="Irin, your local assistant.")
    parser.add_argument("--quiet", action="store_true", help="hide tool calls in chat")
    parser.add_argument("--no-brief", action="store_true", help="do not make a brief when chat starts")
    sub = parser.add_subparsers(dest="command")
    b = sub.add_parser("brief", help="make today's brief")
    b.add_argument("--if-missing", action="store_true", help="skip if today's brief already exists")
    b.add_argument("--wait", type=float, default=0, help="seconds to wait for MongoDB and Ollama")
    b.add_argument("--log", action="store_true", help="also write to logs/brief.log")
    args = parser.parse_args(argv)
    return run_brief(args) if args.command == "brief" else run_chat(args)


if __name__ == "__main__":
    sys.exit(main())
