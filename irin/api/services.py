"""Shared resources for the API and the scheduler: one MongoDB client, the stores and Ollama.

Outside calls (calendar, weather, place search, Ollama) are injectable, so tests can run
without the network or a model.
"""
from __future__ import annotations

import threading
from typing import Any, Callable, Mapping

from ollama import Client
from pymongo import MongoClient

from .. import defaults as D
from ..brief import BriefStore, make_brief
from ..calendar_feed import fetch_ics
from ..chat_store import ChatStore
from ..config import InfraConfig
from ..settings import Settings, SettingsStore
from ..tasks import TaskStore
from ..weather import fetch_weather, search_places

OllamaFactory = Callable[[str, float], Any]


def default_ollama_factory(host: str, timeout: float) -> Client:
    return Client(host=host, timeout=timeout)


def model_pulled(model: str, names: list[str]) -> bool:
    if not model:
        return False
    return model in names or (":" not in model and f"{model}:latest" in names)


class Services:
    def __init__(
        self,
        infra: InfraConfig,
        environ: Mapping[str, str],
        ollama_factory: OllamaFactory | None = None,
        ics_fetch: Callable[[str, str], str] = fetch_ics,
        weather_fetch: Callable[[str, str], dict] = fetch_weather,
        place_search: Callable[[str], list] = search_places,
        mongo_timeout_ms: int = 3000,
    ):
        self.infra = infra
        self.environ = dict(environ)
        self.ollama_factory = ollama_factory or default_ollama_factory
        self.ics_fetch = ics_fetch
        self.weather_fetch = weather_fetch
        self.place_search = place_search
        self.mongo = MongoClient(
            infra.mongodb_uri,
            serverSelectionTimeoutMS=mongo_timeout_ms,
            connectTimeoutMS=mongo_timeout_ms,
            tz_aware=True,
        )
        self.db = self.mongo[infra.db_name]
        self.brief_lock = threading.Lock()
        self.stopping = threading.Event()
        self._ready = False
        self._ready_lock = threading.Lock()

    def close(self) -> None:
        self.stopping.set()
        self.mongo.close()

    # MongoDB ------------------------------------------------------------

    def ensure_ready(self) -> None:
        """Create indexes and import the old .env settings once. Raises PyMongoError if MongoDB is down."""
        if self._ready:
            return
        with self._ready_lock:
            if self._ready:
                return
            TaskStore(self.db)
            BriefStore(self.db)
            ChatStore(self.db)
            SettingsStore(self.db).import_env_once(self.environ)
            self._ready = True

    def mongo_up(self) -> bool:
        try:
            self.mongo.admin.command("ping")
            return True
        except Exception:  # noqa: BLE001
            return False

    def settings_store(self) -> SettingsStore:
        self.ensure_ready()
        return SettingsStore(self.db)

    def settings(self) -> Settings:
        """Read fresh from MongoDB on every call, so changes apply without a restart."""
        return self.settings_store().load(self.infra)

    def tasks(self, settings: Settings) -> TaskStore:
        self.ensure_ready()
        return TaskStore(self.db, tz=settings.tz, ensure_indexes=False)

    def briefs(self) -> BriefStore:
        self.ensure_ready()
        return BriefStore(self.db, ensure_indexes=False)

    def chat_store(self) -> ChatStore:
        self.ensure_ready()
        return ChatStore(self.db, ensure_indexes=False)

    # Ollama -------------------------------------------------------------

    def ollama(self, timeout: float = D.CHAT_TIMEOUT_SECONDS):
        return self.ollama_factory(self.infra.ollama_host, timeout)

    def ollama_models(self, timeout: float = D.STATUS_TIMEOUT_SECONDS) -> list[dict]:
        """Models pulled in Ollama. Raises if Ollama is not reachable."""
        response = self.ollama(timeout).list()
        models = []
        for m in getattr(response, "models", None) or []:
            name = getattr(m, "model", None) or getattr(m, "name", None)
            if name:
                models.append({"name": name, "size": getattr(m, "size", None)})
        return sorted(models, key=lambda m: m["name"])

    def ollama_up(self, timeout: float = D.STATUS_TIMEOUT_SECONDS) -> bool:
        try:
            self.ollama_models(timeout)
            return True
        except Exception:  # noqa: BLE001
            return False

    # Brief --------------------------------------------------------------

    def make_brief(self, settings: Settings, now=None, client=None, overwrite: bool = True):
        return make_brief(
            self.tasks(settings), settings, now=now, client=client or self.ollama(),
            overwrite=overwrite, weather_fn=self.weather_fetch, ics_fn=self.ics_fetch,
        )
