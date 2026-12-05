"""The agent loop: the model talks, asks for tools, Irin runs them, and the model answers.

One user message can take several rounds:
    user -> model -> tool call -> tool result -> model -> ... -> final text answer
The loop is capped (max_tool_rounds) so a confused model cannot loop forever.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Callable

from ollama import Client

from .config import Settings
from .tools import TOOL_SCHEMAS, ToolRunner

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


def clean_reply(text: str | None) -> str:
    """Remove reasoning text that some models (like Qwen3) put before the answer.

    The reasoning is wrapped in <think>...</think>, but the opening tag is sometimes
    part of the prompt template, so only the closing tag shows up in the output.
    """
    text = _THINK_RE.sub("", text or "")
    if "</think>" in text:
        text = text.rsplit("</think>", 1)[1]
    return text.strip()


def unique_tool_calls(tool_calls) -> list:
    """Drop exact duplicate calls in one response (small models sometimes repeat a call)."""
    seen, unique = set(), []
    for call in tool_calls or []:
        key = (call.function.name, repr(sorted(dict(call.function.arguments or {}).items())))
        if key not in seen:
            seen.add(key)
            unique.append(call)
    return unique

SYSTEM_PROMPT = """You are Irin, a personal assistant and secretary{user_part}.
You help manage tasks and plan the day. Be brief, warm and practical.

Current local date and time: {now}

Rules:
- Use the tools for anything about tasks. Never invent tasks, task numbers or results.
- To complete or change a task the user names in words, call list_tasks first to find its task_id.
- Due dates: pass 'today', 'tomorrow' or YYYY-MM-DD. Work out dates like "Friday" from the current date above.
- After a tool runs, confirm what changed in one short sentence.
- If a tool returns an error, fix the arguments and try again, or ask the user.
- Reply in the same language the user writes in."""

ToolCallback = Callable[[str, dict, str], None]


def _role(msg) -> str:
    return msg.get("role", "") if isinstance(msg, dict) else getattr(msg, "role", "")


class Agent:
    def __init__(self, runner: ToolRunner, settings: Settings):
        self.runner = runner
        self.settings = settings
        self.client = Client(host=settings.ollama_host)
        self.history: list = []

    def reset(self) -> None:
        self.history = []

    def _system_message(self) -> dict:
        now = datetime.now().astimezone().strftime("%A %Y-%m-%d %H:%M (UTC%z)")
        user_part = f" for {self.settings.user_name}" if self.settings.user_name else ""
        content = SYSTEM_PROMPT.format(now=now, user_part=user_part)
        model = self.settings.model.lower()
        if "qwen3" in model and "instruct" not in model:
            # Soft switch that asks hybrid Qwen3 models to skip their reasoning step.
            # (Thinking-only variants ignore it; the instruct variant never reasons.)
            content += "\n/no_think"
        return {"role": "system", "content": content}

    def _recent_history(self) -> list:
        """The last N messages, starting at a user message so tool results keep their call."""
        recent = self.history[-self.settings.history_messages:]
        for i, msg in enumerate(recent):
            if _role(msg) == "user":
                return recent[i:]
        return recent

    def chat(self, user_text: str, on_tool: ToolCallback | None = None) -> str:
        self.history.append({"role": "user", "content": user_text})
        for _ in range(self.settings.max_tool_rounds + 1):
            response = self.client.chat(
                model=self.settings.model,
                # The system prompt is rebuilt every call so the date and time stay current.
                messages=[self._system_message(), *self._recent_history()],
                tools=TOOL_SCHEMAS,
                think=False,
                options={"temperature": 0.2, "num_ctx": self.settings.num_ctx},
            )
            message = response.message
            calls = unique_tool_calls(message.tool_calls)
            reply = clean_reply(message.content)
            # Store the cleaned message, so old reasoning text does not fill the context.
            stored = {"role": "assistant", "content": reply}
            if calls:
                stored["tool_calls"] = calls
            self.history.append(stored)
            if not calls:
                return reply
            for call in calls:
                name = call.function.name
                args = dict(call.function.arguments or {})
                result = self.runner.run(name, args)
                if on_tool:
                    on_tool(name, args, result)
                self.history.append({"role": "tool", "content": result, "tool_name": name})
        return "Sorry, I got stuck using my tools. Could you rephrase that?"
