# Irin API

Owner: backend developer. The API is served by the `backend` container on port 8000 inside the Docker network. It is not published. The browser reaches it through nginx on the same origin, at `http://127.0.0.1:8080/api/...`. Interactive docs are at `/api/docs` and the schema at `/api/openapi.json`.

## General rules

- **Format:** all requests and responses are JSON. Dates are `YYYY-MM-DD` strings. Timestamps are ISO 8601 with a UTC offset, for example `2026-12-05T07:00:03.120000+00:00`.
- **"Today"** always means today in the time zone from Settings, never the server clock.
- **State-changing requests** are every `POST`, `PUT`, `PATCH` and `DELETE`, including those without a body. They must:
  - send `Content-Type: application/json`. A parameter such as `; charset=utf-8` is fine. Otherwise the answer is **415**.
  - come from an allowed origin. If the request has an `Origin` header, it must be one of `IRIN_ALLOWED_ORIGINS` (default `http://127.0.0.1:8080` and `http://localhost:8080`). Otherwise the answer is **403**. Requests without `Origin` (same-origin GETs, curl) pass.
  
  The frontend should send `Content-Type: application/json` on every request, with a body of `{}` when there is nothing to send.
- **There is no CORS.** The API sends no `Access-Control-*` headers.
- **Long requests:**
  - `POST /api/chat` can take several minutes: up to 6 model rounds, each limited to 120 s.
  - `POST /api/brief/regenerate` usually takes up to about a minute, at most about 3 minutes.
  
  nginx and the frontend must not time out earlier. Set `proxy_read_timeout 900s;` for `/api`, and use no client-side timeout shorter than that.
- **Errors** always have a `detail` field:

| Status | When | Body |
|---|---|---|
| 400 | Invalid task or settings input | `{"detail": "due must be 'today', 'tomorrow' or YYYY-MM-DD, got 'x'"}`. Settings errors also have `"field": "<name>"` |
| 403 | Foreign `Origin` on a state-changing request | `{"detail": "This origin is not allowed to change data."}` |
| 404 | Unknown calendar id | `{"detail": "No calendar with this id."}` |
| 409 | Chat while no model is chosen | `{"detail": "No model is chosen yet. Pick one in Settings."}` |
| 415 | Missing or wrong `Content-Type` | `{"detail": "Content-Type must be application/json."}` |
| 422 | Request shape is wrong (missing field, wrong type, unknown field) | `{"detail": [{"loc": ["body", "title"], "msg": "Field required"}]}`. The rejected input is never echoed |
| 502 | The model or the place search failed | `{"detail": "Irin could not get an answer from the model (ConnectionError)."}` |
| 503 | MongoDB is down | `{"detail": "MongoDB is not reachable."}` |
| 500 | Unexpected error | `{"detail": "Internal error (RuntimeError)."}` |

**Secrets:** no response ever contains a calendar link or any part of it. Error messages name only the error type or the HTTP status.

---

## Health and status

### `GET /api/health`
Liveness for the container healthcheck. It does not touch MongoDB or Ollama.
- **200** `{"ok": true}`

### `GET /api/status`
The health of each service. It always answers 200, even when MongoDB or Ollama is down. Each check has a timeout of about 3 seconds.

```json
{
  "mongodb": {"up": true},
  "ollama": {"up": true, "model": "qwen3:4b-instruct", "model_pulled": true},
  "calendar": {"configured": true, "count": 2, "labels": ["Work", ""]},
  "weather": {"configured": true, "place": "Lisbon", "country": "Portugal"},
  "brief": {"time": "07:00", "timezone": "Europe/Lisbon", "today": "2026-12-05", "today_exists": true},
  "setup_complete": true,
  "setup_missing": []
}
```

- When MongoDB is down, the settings are unknown:
  - `mongodb.up` is `false`;
  - `ollama.model` and `ollama.model_pulled` are `null`;
  - `calendar.configured`, `calendar.count`, `weather.configured`, `weather.place`, `weather.country` and every `brief` field are `null`;
  - `setup_complete` is `null` and `setup_missing` is `[]`.
- When Ollama is down, `ollama.up` is `false` and `ollama.model_pulled` is `null`.
- `model` is `null` when no model is chosen. `labels` may contain empty strings for calendars without a label.
- `setup_missing` lists which of `"model"`, `"timezone"` and `"location"` are not set yet. Setup is complete when the list is empty. The time zone counts as set only once the user saves one: the default UTC does not count.
- `weather.country` comes from the saved location. It is `null` when the location has no country (for example, one imported from the old `.env`).
- No coordinates are returned.

---

## Brief

### `GET /api/brief`
Today's brief, or `null` if it is not made yet.

```json
{
  "date": "2026-12-05",
  "brief": {
    "date": "2026-12-05",
    "text": "Good morning, ...",
    "source": "model",
    "model": "qwen3:4b-instruct",
    "facts": "Now: Saturday 2026-12-05, 07:00 (good morning)\nWeather: ...",
    "created_at": "2026-12-05T00:00:41.512000+00:00"
  },
  "setup_complete": true,
  "setup_missing": []
}
```

- `brief` is `null` when no brief exists for today.
- `source` is `"model"` or `"fallback"`. A fallback is the plain version, made because the model was not reachable or no model is chosen. Its `model` is `null`.
- `facts` is the text the model received. It holds event titles, never links.

### `POST /api/brief/regenerate`
Makes a fresh brief now and replaces today's. Body: `{}`.
- **200** `{"date": "2026-12-05", "brief": { ...same shape as above... }}`
- If the model fails, the answer is still 200, with `source: "fallback"`.
- This request and the scheduled brief are serialized, so they never run at the same time.

**Automatic brief (no endpoint):** the backend makes today's brief at the brief time from Settings, in the Settings time zone. It catches up after a start or a wake from sleep. It skips the run if today's brief already exists, so a regenerated brief is never overwritten. It waits up to 180 s for Ollama, then writes the plain brief.

---

## Chat

One shared conversation, saved in MongoDB. The server processes one message at a time: a second request waits until the first one is finished.

### `GET /api/chat?limit=200&before_seq=<seq>`
The saved conversation, oldest first. It is paged from the newest end.
- `limit`: 1 to 500, default 200.
- `before_seq` (optional): only messages with a lower `seq`. Use it to load older pages.
- **200**:

```json
{
  "messages": [
    {"seq": 1, "role": "user", "content": "Add buy milk for today", "created_at": "..."},
    {"seq": 2, "role": "assistant", "content": "", "tool_calls": [{"name": "add_task", "arguments": {"title": "Buy milk", "due": "today"}}], "created_at": "..."},
    {"seq": 3, "role": "tool", "content": "{\"added\": {\"task_id\": 7, ...}}", "tool_name": "add_task", "created_at": "..."},
    {"seq": 4, "role": "assistant", "content": "Added Buy milk for today.", "tool_calls": [], "created_at": "..."}
  ],
  "has_more": false
}
```

- `role` is `user`, `assistant` or `tool`.
- Assistant messages always have `tool_calls`, which may be an empty list. Tool messages have `tool_name`, and their `content` is the JSON result as a string.

### `POST /api/chat`
Send one message.
- **Request:** `{"message": "What do I have today?"}`. The message must be 1 to 4000 characters and must not be only spaces.
- **200**:

```json
{
  "reply": "You have one task due today: #7 Buy milk.",
  "tool_calls": [
    {"name": "list_tasks", "arguments": {"due": "today"}, "result": {"tasks": [{"task_id": 7, "title": "Buy milk", "due": "2026-12-05", "priority": "normal", "status": "open", "notes": null}]}}
  ],
  "messages": [ ...every message saved by this request, same shape as GET /api/chat... ]
}
```

- `tool_calls` lists the tools Irin ran, in order. `result` is the parsed JSON result. A tool error looks like `{"error": "no task with task_id 9"}`.
- If any tool call is named `add_task`, `complete_task` or `update_task`, the frontend should reload the task list.
- **Errors:**
  - **409:** no model is chosen.
  - **422:** the message is empty or too long.
  - **502:** Ollama failed. If no tool ran, the unanswered user message is removed, so the chat stays clean. If tools already ran, the saved messages are kept.
  - **503:** MongoDB is down.

### `POST /api/chat/reset`
Deletes the whole saved conversation. Body: `{}`.
- **200** `{"deleted": 12}`

---

## Tasks

A task as returned by the API:

```json
{"task_id": 7, "title": "Buy milk", "due": "2026-12-05", "priority": "normal", "status": "done", "notes": null, "overdue": false, "completed_at": "2026-12-05T09:14:02.511000+00:00"}
```

- `due` is `YYYY-MM-DD` or `null`.
- `priority` is `low`, `normal` or `high`.
- `status` is `open` or `done`.
- `overdue` is true for an open task whose due date is before today.
- `completed_at` is when the task was completed: an ISO timestamp in UTC. It is `null` while the task is open, including after a reopen. Format it in the Settings time zone.
- Chat tool results (in `POST /api/chat`) keep the shorter shape, without `overdue` and `completed_at`.

### `GET /api/tasks?filter=open&limit=200`
- `filter`: `open` (default), `done`, `all`, `overdue` (open tasks due before today) or `today` (open tasks due today).
- `limit`: 1 to 500, default 200.
- **200** `{"filter": "open", "today": "2026-12-05", "counts": {"overdue": 2, "today": 1}, "tasks": [ ...tasks... ]}`
- `counts` is the same for every filter: `overdue` is the number of open tasks due before today, `today` the number of open tasks due today, in the Settings time zone. They match the Overdue and Due-today lists.
- Order: tasks with a due date come first, soonest first, then tasks without a date, then by `task_id`.
- **422:** unknown filter.

### `POST /api/tasks`
- **Request:** `{"title": "Buy milk", "due": "today", "priority": "high", "notes": "2 litres"}`. Only `title` is required.
- `due` accepts `today`, `tomorrow` or `YYYY-MM-DD`. `null`, `""` or `none` means no due date.
- **201:** the new task. It gets the next `task_id`.
- **400:** an invalid title, date or priority, with the `TaskError` message.

### `PATCH /api/tasks/{task_id}`
Change any of `title`, `due`, `priority` and `notes`. Only the fields that are sent change.
- `"due": null` or `"due": ""` clears the due date.
- `"notes": null` or `"notes": ""` clears the notes.
- An empty `title` is rejected.
- **200:** the updated task.
- **400:** an invalid value, nothing to update, or `no task with task_id N`.

### `POST /api/tasks/{task_id}/complete`
Body: `{}`. Marks the task done.
- **200:** the task.
- **400:** the task does not exist.

### `POST /api/tasks/{task_id}/reopen`
Body: `{}`. Makes a done task open again, clears `completed_at` and keeps the same `task_id`.
- **200:** the task.
- **400:** the task does not exist.

### `DELETE /api/tasks/{task_id}`
Removes the task for good. Send `Content-Type: application/json`; a body is optional. Deleted ids are never reused. The frontend asks for confirmation first.
- **200** `{"deleted": 7}`
- **400** `no task with task_id 7`

Reopen and delete exist only in the API. The chat tools cannot use them.

---

## Settings

### `GET /api/settings`

```json
{
  "values": {
    "calendars": [{"id": "3f9a12c0", "label": "Work", "set": true, "kind": "Google Calendar"}],
    "location": {"place": "Lisbon", "country": "Portugal", "lat": 38.72, "lon": -9.14},
    "timezone": "Europe/Lisbon",
    "brief_time": "07:00",
    "language": "English",
    "user_name": "",
    "model": "qwen3:4b-instruct",
    "temperature": 0.2,
    "num_ctx": 8192,
    "history_messages": 24
  },
  "bounds": {
    "temperature": {"min": 0.0, "max": 2.0, "step": 0.1},
    "num_ctx": {"min": 2048, "max": 131072, "step": 1},
    "history_messages": {"min": 2, "max": 200, "step": 1}
  },
  "defaults": {"calendars": [], "location": null, "timezone": "UTC", "brief_time": "07:00", "language": "English", "user_name": "", "model": "", "temperature": 0.2, "num_ctx": 8192, "history_messages": 24},
  "is_default": {"calendars": false, "location": false, "timezone": false, "brief_time": true, "language": true, "user_name": true, "model": false, "temperature": true, "num_ctx": true, "history_messages": true},
  "setup_complete": true,
  "setup_missing": [],
  "updated_at": "2026-12-05T08:12:00+00:00"
}
```

- Calendar links are **write-only**. A calendar shows only:
  - `id`;
  - `label`, which may be empty;
  - `set`;
  - `kind`, the provider name taken from the host only: `Google Calendar`, `Outlook`, `iCloud Calendar`, `Fastmail`, `Proton Calendar`, `Yahoo Calendar`, `Zoho Calendar`, or `iCal link` for anything else.
- `location` is `null` until a place is chosen. Coordinates are returned here only, for the Settings page.
- `is_default[field]` is true when the user never set the field, so the default is in use.
- `bounds` gives the inclusive `min` and `max`, and the form `step`, of the advanced fields. They come from `irin/defaults.py`, which the server also uses to validate. Use them for the inputs, the helper text and the out-of-range message; never copy them into the frontend.

### `PATCH /api/settings`
Change one or more fields. Every field is validated before anything is saved, so a single invalid field saves nothing.

| Field | Rule |
|---|---|
| `timezone` | IANA name from `GET /api/settings/timezones`, for example `Europe/Lisbon` |
| `brief_time` | `HH:MM`, 24-hour, `00:00` to `23:59` |
| `language` | 1 to 40 characters |
| `user_name` | 0 to 60 characters |
| `model` | 1 to 200 characters. Normally a name from `GET /api/settings/models` |
| `temperature` | number within `bounds.temperature` (default 0 to 2) |
| `num_ctx` | whole number within `bounds.num_ctx` (default 2048 to 131072) |
| `history_messages` | whole number within `bounds.history_messages` (default 2 to 200) |
| `location` | `{"place": "Lisbon", "country": "Portugal", "lat": 38.72, "lon": -9.14}`. `place` is 1 to 100 characters, `lat` is from -90 to 90, `lon` is from -180 to 180 |

- To use a place's time zone, send it in the same request: `{"location": {...}, "timezone": "<result.timezone>"}`.
- **200:** the same body as `GET /api/settings`.
- **400** `{"detail": "brief_time must be HH:MM in 24-hour time, such as 07:00", "field": "brief_time"}`. Unknown fields, including `calendars`, are rejected with `field` set to their name.
- Changes apply at once: the next chat, the next brief and the scheduler's next check (at most 60 s later) use them.

### `POST /api/settings/reset`
- **Request:**
  - one or more fields: `{"fields": ["timezone"]}`;
  - everything: `{"all": true}`.
- **Reset all does not remove calendars.** Their links are write-only and could not be recovered. Calendars are removed one at a time with `DELETE /api/settings/calendars/{id}`. Sending `"calendars"` in `fields` gives 400.
- **200:** the same body as `GET /api/settings`.
- **400:** an unknown field, `calendars`, or neither `fields` nor `all`.

### `POST /api/settings/calendars`
Add a calendar.
- **Request:** `{"url": "https://calendar.google.com/calendar/ical/.../basic.ics", "label": "Work"}`. `label` is optional, up to 60 characters.
- The link must be `http`, `https` or `webcal`. `webcal` is stored as `https`. At most 10 calendars.
- **201** `{"id": "3f9a12c0", "label": "Work", "set": true, "kind": "Google Calendar"}`
- **400** `{"detail": "the calendar link must be an http, https or webcal address", "field": "url"}`. The link is never repeated.

### `PATCH /api/settings/calendars/{id}`
Replace the link, rename the calendar, or both.
- **Request:** `{"url": "..."}`, `{"label": "Home"}`, or both.
- **200:** the calendar, without its link.
- **400:** an invalid link or label, or neither field sent.
- **404:** unknown id.

### `DELETE /api/settings/calendars/{id}`
- **200** `{"deleted": "3f9a12c0"}`
- **404:** unknown id.

### `POST /api/settings/calendars/test`
Fetch a calendar and count today's events.
- **Request:**
  - a saved calendar: `{"id": "3f9a12c0"}`;
  - a new link, before it is saved: `{"url": "https://..."}`.
- **200:**
  - success: `{"ok": true, "events_today": 3, "error": null}`;
  - failure: `{"ok": false, "events_today": null, "error": "HTTP 404"}`.
  
  Other errors are `network error (ConnectTimeout)` and `the link did not return a valid iCal calendar`. The result never contains the link.
- **400:** both or neither of `id` and `url` sent, or an invalid link.
- **404:** unknown id.

### `GET /api/settings/places?q=Lisbon`
City search. The backend calls Open-Meteo geocoding (`https://geocoding-api.open-meteo.com/v1/search`) and sends only the typed name. `q` must be 2 to 100 characters.
- **200** `{"results": [{"name": "Lisbon", "country": "Portugal", "admin": "Lisbon", "lat": 38.72, "lon": -9.13, "timezone": "Europe/Lisbon"}]}`. `results` is empty when nothing matches.
- **502:** Open-Meteo is not reachable.
- **422:** `q` is too short or too long.

### `GET /api/settings/models`
The models pulled in Ollama.
- **200** `{"reachable": true, "models": [{"name": "qwen3:4b-instruct", "size": 2497293931}]}`. `size` is in bytes.
- **200** `{"reachable": false, "models": []}` when Ollama is down.

### `GET /api/settings/timezones`
- **200** `{"timezones": ["Africa/Abidjan", "...", "UTC", "..."]}`, sorted IANA names.
