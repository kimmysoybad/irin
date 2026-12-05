"""The FastAPI app: a thin web layer over the `irin` core, plus the brief scheduler."""
from __future__ import annotations

import asyncio
import contextlib
import logging
import os
from contextlib import asynccontextmanager
from typing import Mapping

from fastapi import FastAPI
from pymongo.errors import PyMongoError

from .. import __version__
from ..config import InfraConfig
from ..scheduler import run_scheduler
from . import routes_brief, routes_chat, routes_settings, routes_status, routes_tasks
from .security import GuardMiddleware, configure_logging, install_error_handlers
from .services import Services

log = logging.getLogger("irin.api")


def create_app(
    infra: InfraConfig | None = None,
    environ: Mapping[str, str] | None = None,
    *,
    start_scheduler: bool = True,
    **service_kwargs,
) -> FastAPI:
    """Build the app.

    `environ` is where the one-time import of the old personal .env keys reads from
    (default: the process environment). `service_kwargs` replace outside calls in tests:
    ollama_factory, ics_fetch, weather_fetch, place_search, mongo_timeout_ms.
    """
    configure_logging()
    env = os.environ if environ is None else environ
    infra = infra or InfraConfig.from_env(env)
    services = Services(infra, env, **service_kwargs)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            await asyncio.to_thread(services.ensure_ready)
        except PyMongoError as exc:
            log.warning("MongoDB not reachable at startup (%s); will retry", type(exc).__name__)
        stop = asyncio.Event()
        task = asyncio.create_task(run_scheduler(services, stop)) if start_scheduler else None
        try:
            yield
        finally:
            stop.set()
            services.stopping.set()
            if task is not None:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await task
            services.close()

    app = FastAPI(title="Irin API", version=__version__, lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
    app.state.services = services
    app.state.chat_lock = asyncio.Lock()
    app.add_middleware(GuardMiddleware, allowed_origins=infra.allowed_origins)
    install_error_handlers(app)
    for module in (routes_status, routes_brief, routes_chat, routes_tasks, routes_settings):
        app.include_router(module.router)
    return app
