"""Chat with Irin. One shared conversation, saved in MongoDB, one message at a time."""
from __future__ import annotations

import asyncio
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from pymongo.errors import PyMongoError

from .. import defaults as D
from ..agent import Agent
from ..tools import ToolRunner
from .deps import get_services
from .services import Services

router = APIRouter(prefix="/api/chat", tags=["chat"])
log = logging.getLogger("irin.chat")


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=D.MAX_CHAT_MESSAGE_LENGTH)


def _parse(result: str):
    try:
        return json.loads(result)
    except (TypeError, ValueError):
        return result


@router.get("")
def history(
    before_seq: int | None = Query(None, ge=1),
    limit: int = Query(200, ge=1, le=500),
    services: Services = Depends(get_services),
):
    messages, has_more = services.chat_store().page(before_seq, limit)
    return {"messages": messages, "has_more": has_more}


def _run_chat(services: Services, text: str) -> dict:
    settings = services.settings()
    if not settings.model:
        raise HTTPException(409, "No model is chosen yet. Pick one in Settings.")
    chat = services.chat_store()
    start_seq = chat.last_seq()
    tool_calls: list[dict] = []
    agent = Agent(ToolRunner(services.tasks(settings)), settings, client=services.ollama(), history=chat)
    try:
        reply = agent.chat(text, on_tool=lambda n, a, r: tool_calls.append(
            {"name": n, "arguments": a, "result": _parse(r)}))
    except PyMongoError:
        raise
    except Exception as exc:  # noqa: BLE001 - Ollama down, model missing, timeout...
        if not tool_calls:
            chat.delete_since(start_seq)  # nothing happened: forget the unanswered message
        log.warning("chat failed (%s)", type(exc).__name__)
        detail = str(exc) if type(exc).__name__ == "ResponseError" else type(exc).__name__
        raise HTTPException(502, f"Irin could not get an answer from the model ({detail}).") from None
    return {"reply": reply, "tool_calls": tool_calls, "messages": chat.since(start_seq)}


@router.post("")
async def send(body: ChatIn, request: Request, services: Services = Depends(get_services)):
    text = body.message.strip()
    if not text:
        raise HTTPException(422, "The message is empty.")
    # One message at a time: later requests wait here. The model call runs in a thread.
    async with request.app.state.chat_lock:
        return await asyncio.to_thread(_run_chat, services, text)


@router.post("/reset")
async def reset(request: Request, services: Services = Depends(get_services)):
    async with request.app.state.chat_lock:
        deleted = await asyncio.to_thread(lambda: services.chat_store().clear())
    log.info("chat history cleared (%d messages)", deleted)
    return {"deleted": deleted}
