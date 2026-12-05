"""Request guard, error handlers and logging setup.

There is no CORS: the web app and the API share one origin through nginx. To stop other
websites from triggering the chat (which runs tools) or changing data, every state-changing
request (POST, PUT, PATCH, DELETE) must:
  - have `Content-Type: application/json` (a plain HTML form cannot send that), and
  - if it has an `Origin` header, come from one of the allowed origins.

Unhandled errors are answered with a short 500 and logged by type only, because exception
messages from HTTP libraries can contain request URLs (and calendar links are secrets).
"""
from __future__ import annotations

import json
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError
from starlette.datastructures import Headers

from ..settings import SettingsError
from ..tasks import TaskError

log = logging.getLogger("irin.api")

STATE_CHANGING = frozenset({"POST", "PUT", "PATCH", "DELETE"})
# httpx and httpcore log every request URL (INFO and DEBUG), and pymongo logs whole commands
# and replies at DEBUG. Both would write calendar links into the logs, so only warnings pass.
QUIET_LOGGERS = ("httpx", "httpcore", "pymongo")


class _SkipHealthChecks(logging.Filter):
    """The container healthcheck calls /api/health every few seconds; keep it out of the logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        return "/api/health" not in record.getMessage()


def configure_logging() -> None:
    """Keep libraries that log URLs or database contents at WARNING."""
    for name in QUIET_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, _SkipHealthChecks) for f in access.filters):
        access.addFilter(_SkipHealthChecks())


async def _send_json(send, status: int, body: dict) -> None:
    data = json.dumps(body).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(data)).encode())]})
    await send({"type": "http.response.body", "body": data})


class GuardMiddleware:
    """Pure ASGI middleware: same-origin JSON check, and a last-resort error catcher."""

    def __init__(self, app, allowed_origins: tuple[str, ...]):
        self.app = app
        self.allowed = {o.rstrip("/").lower() for o in allowed_origins}

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        method = scope["method"]
        if method in STATE_CHANGING:
            headers = Headers(scope=scope)
            origin = headers.get("origin")
            if origin is not None and origin.rstrip("/").lower() not in self.allowed:
                log.warning("blocked %s %s from a foreign origin", method, scope.get("path"))
                await _send_json(send, 403, {"detail": "This origin is not allowed to change data."})
                return
            media_type = headers.get("content-type", "").split(";")[0].strip().lower()
            if media_type != "application/json":
                await _send_json(send, 415, {"detail": "Content-Type must be application/json."})
                return

        started = False

        async def tracking_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception as exc:  # noqa: BLE001
            log.error("unhandled %s on %s %s", type(exc).__name__, method, scope.get("path"))
            if not started:
                await _send_json(send, 500, {"detail": f"Internal error ({type(exc).__name__})."})


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(TaskError)
    async def task_error(request: Request, exc: TaskError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(SettingsError)
    async def settings_error(request: Request, exc: SettingsError):
        return JSONResponse(status_code=400, content={"detail": str(exc), "field": exc.field})

    @app.exception_handler(PyMongoError)
    async def mongo_error(request: Request, exc: PyMongoError):
        log.warning("MongoDB error on %s %s (%s)", request.method, request.url.path, type(exc).__name__)
        return JSONResponse(status_code=503, content={"detail": "MongoDB is not reachable."})

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # FastAPI's default answer repeats the rejected input, which could be a calendar link.
        errors = [
            {"loc": [str(p) for p in err.get("loc", ())], "msg": err.get("msg", "invalid value")}
            for err in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": errors})
