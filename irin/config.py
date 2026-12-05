"""Settings for Irin, read from environment variables (and a local .env file)."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Load .env from the repository root if it exists. Real environment variables win.
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)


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


@dataclass(frozen=True)
class Settings:
    mongodb_uri: str = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    db_name: str = os.getenv("IRIN_DB", "irin")
    # The instruct variant answers directly. Plain "qwen3:4b" is the Thinking variant,
    # which always writes a long hidden reasoning step first (several times slower).
    model: str = os.getenv("IRIN_MODEL", "qwen3:4b-instruct")
    # IRIN_OLLAMA_HOST wins; otherwise reuse Ollama's own OLLAMA_HOST setting.
    ollama_host: str = ollama_url(os.getenv("IRIN_OLLAMA_HOST") or os.getenv("OLLAMA_HOST"))
    user_name: str = os.getenv("IRIN_USER_NAME", "")
    max_tool_rounds: int = int(os.getenv("IRIN_MAX_TOOL_ROUNDS", "5"))
    # Context window in tokens. Ollama's default (4096) fills up after a few tool calls,
    # and then it silently drops the oldest text, including Irin's instructions.
    num_ctx: int = int(os.getenv("IRIN_NUM_CTX", "8192"))
    # How many recent chat messages to send with each request.
    history_messages: int = int(os.getenv("IRIN_HISTORY_MESSAGES", "24"))

    # Morning brief.
    # Secret iCal links (comma-separated). Treat them like passwords: keep them in .env only.
    calendar_ics_urls: tuple = tuple(
        u.strip() for u in os.getenv("IRIN_CALENDAR_ICS_URLS", "").split(",") if u.strip()
    )
    weather_lat: str = os.getenv("IRIN_WEATHER_LAT", "")
    weather_lon: str = os.getenv("IRIN_WEATHER_LON", "")
    weather_place: str = os.getenv("IRIN_WEATHER_PLACE", "")
    language: str = os.getenv("IRIN_LANGUAGE", "English")


settings = Settings()
