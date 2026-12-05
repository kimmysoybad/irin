"""Infrastructure settings for Irin, read from environment variables.

Only infrastructure lives here: where MongoDB and Ollama are, the database name, the
address the API listens on and which browser origins may change data. Everything personal
(calendars, location, time zone, model, language, ...) is stored in MongoDB; see
`irin.settings` and `irin.defaults`.

This module does not read `.env` by itself. `python -m irin` loads it for runs on the host;
inside Docker, Compose passes the variables in.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Mapping

DEFAULT_ALLOWED_ORIGINS = "http://127.0.0.1:8080,http://localhost:8080"


def ollama_url(raw: str | None) -> str:
    """Turn an Ollama host setting into a URL a client can connect to.

    OLLAMA_HOST is also the *server's* listen address, so it is often set to
    0.0.0.0 ("listen on every network"). That is not a connectable address,
    so it is mapped to 127.0.0.1. A missing scheme or port is filled in.
    """
    value = (raw or "").strip() or "127.0.0.1:11434"
    scheme = "http"
    if "://" in value:
        scheme, value = value.split("://", 1)
    value = value.rstrip("/")
    if value.startswith("["):  # IPv6 like [::]:11434
        host, _, port = value[1:].partition("]")
        port = port.lstrip(":")
    elif value.count(":") == 1:
        host, port = value.split(":")
    else:
        host, port = value, ""
    if host in ("", "0.0.0.0", "::"):
        host = "127.0.0.1"
    host = f"[{host}]" if ":" in host else host
    return f"{scheme}://{host}:{port or '11434'}"


def _origins(raw: str | None) -> tuple[str, ...]:
    value = raw if raw is not None and raw.strip() else DEFAULT_ALLOWED_ORIGINS
    return tuple(o.strip().rstrip("/") for o in value.split(",") if o.strip())


@dataclass(frozen=True)
class InfraConfig:
    mongodb_uri: str = "mongodb://localhost:27017"
    db_name: str = "irin"
    ollama_host: str = "http://127.0.0.1:11434"
    allowed_origins: tuple[str, ...] = field(default_factory=lambda: _origins(None))
    api_host: str = "127.0.0.1"
    api_port: int = 8000

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "InfraConfig":
        env = os.environ if environ is None else environ
        return cls(
            mongodb_uri=env.get("MONGODB_URI") or "mongodb://localhost:27017",
            db_name=env.get("IRIN_DB") or "irin",
            # IRIN_OLLAMA_HOST wins; otherwise reuse Ollama's own OLLAMA_HOST setting.
            ollama_host=ollama_url(env.get("IRIN_OLLAMA_HOST") or env.get("OLLAMA_HOST")),
            allowed_origins=_origins(env.get("IRIN_ALLOWED_ORIGINS")),
            api_host=env.get("IRIN_API_HOST") or "127.0.0.1",
            api_port=int(env.get("IRIN_API_PORT") or 8000),
        )
