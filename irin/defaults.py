"""Generic defaults for every user-facing setting, and the bounds used to validate them.

This is the only place where default values live. Nothing here is specific to one user:
no city, coordinates, model name or calendar. A field missing from the MongoDB `settings`
document falls back to the value below.
"""
from __future__ import annotations

# User-facing settings (stored in the MongoDB `settings` document, editable in the app).
DEFAULTS: dict = {
    "calendars": [],          # list of {id, label, url, kind}
    "location": None,         # {place, country, lat, lon}
    "timezone": "UTC",        # IANA time zone name
    "brief_time": "07:00",    # HH:MM in `timezone`
    "language": "English",    # language of the brief and of chat replies
    "user_name": "",
    "model": "",              # empty until the user picks a model pulled in Ollama
    "temperature": 0.2,
    "num_ctx": 8192,          # context window in tokens
    "history_messages": 24,   # recent chat messages sent with each request
}

# Inclusive bounds for the advanced numeric fields, and the step the form uses.
# The API returns these in GET /api/settings, so the web app never copies them.
BOUNDS: dict = {
    "temperature": {"min": 0.0, "max": 2.0, "step": 0.1},
    "num_ctx": {"min": 2048, "max": 131072, "step": 1},
    "history_messages": {"min": 2, "max": 200, "step": 1},
}

# Text limits.
MAX_LABEL_LENGTH = 60
MAX_LANGUAGE_LENGTH = 40
MAX_USER_NAME_LENGTH = 60
MAX_MODEL_LENGTH = 200
MAX_PLACE_LENGTH = 100
MAX_CALENDAR_URL_LENGTH = 2000
MAX_CALENDARS = 10
MAX_CHAT_MESSAGE_LENGTH = 4000

# Internal behaviour (not user-facing).
MAX_TOOL_ROUNDS = 5               # model rounds per chat message, after the first
CHAT_TIMEOUT_SECONDS = 120        # one Ollama request during chat or brief writing (6 rounds max per message)
STATUS_TIMEOUT_SECONDS = 3        # Ollama and MongoDB checks on the Status page
SCHEDULER_MAX_SLEEP_SECONDS = 60  # the scheduler wakes at least this often
OLLAMA_WAIT_SECONDS = 180         # scheduled brief: how long to wait for Ollama before the plain brief
OLLAMA_WAIT_INTERVAL_SECONDS = 10
