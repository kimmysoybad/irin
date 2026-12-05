# Irin refactor brief

Owner: project manager. Date: 2026-12-05. It was revised the same day: all terminal use removed, chat history saved, task Delete and Reopen added, and a Settings page added with nothing hardcoded. Fixed decisions are in `TEAM.md`. API shapes go in `API.md`, data details in `DATA.md`, and the look in `DESIGN.md`. This file covers behaviour only.

## 1. Goal and users

Irin becomes a web app that runs entirely in Docker and replaces the terminal chat. There is one user, on their own Windows PC. Everything runs locally and is reachable only on `127.0.0.1`. There are no accounts and no login. The user turns the PC on and today's brief is ready, with no commands. Everything personal can be changed in the app, and none of it is hardcoded: calendars, location, time zone, brief time, language, name and model.

## 2. Refactor goals

**Backend**
- Add a thin FastAPI layer over the core `irin` package: `TaskStore`, `ToolRunner`, `Agent`, `make_brief` and `BriefStore`. `irin/` may be reorganised, but the core logic stays importable as `irin`. The API layer does not copy or rewrite it.
- Remove all terminal use:
  - the chat loop and its `/brief`, `/tasks`, `/reset` and `/quit` commands;
  - the `python -m irin brief` CLI;
  - both Windows scheduled tasks;
  - `scripts/start-mongodb.ps1` and `scripts/register-schedule.ps1`, unless something else still needs them.
- The backend container makes the morning brief itself, on a schedule, and catches up at startup.
- Docker MongoDB becomes the only database. The data is copied once and the host MongoDB is retired.
- User settings move from `.env` and the frozen `Settings` dataclass into MongoDB. They are read fresh, so changes apply without a restart or rebuild.
- Secret-safe by default:
  - no calendar URL in any log or response;
  - the calendar link is write-only through the API.

**Frontend**
- Add a new Vite + React web app, built in Docker and served by nginx. nginx proxies `/api` to the backend, so the browser and the API share one origin.
- The web app is now the only way to use Irin. Keep it simple and clear. It may later be reused for desktop or mobile, but that is not in this scope.

## 3. Features

**F1. Today's brief.** As the user, I open the app and see today's morning brief.
- [ ] The app shows today's brief: its date, its text and when it was made. If no brief exists yet, the app says so and offers to make it now.
- [ ] If the brief's `source` is `fallback`, the app says it is the plain version because the model was not reachable.
- [ ] A Regenerate button makes a fresh brief and replaces today's. While it runs (calendar plus model, up to about a minute), the page shows a pending state and does not time out.
- [ ] If setup is not finished, a "finish setup" prompt links to Settings. Setup counts as unfinished when no model, no time zone or no location is set.

**F2. Automatic morning brief.** As the user, I get the brief without doing anything.
- [ ] The backend makes today's brief at the brief time set in Settings, in the time zone set in Settings.
- [ ] Catch-up at startup: if the brief time has already passed and today's brief is missing (for example, the PC was off at that time), the backend makes it. A run missed while the PC was asleep is made soon after it wakes.
- [ ] A changed brief time or time zone takes effect without a restart.
- [ ] There is at most one brief per date. The scheduled run and the catch-up run skip if today's brief already exists, so they never overwrite one the user regenerated. If Ollama is not up yet, the run waits a bounded time, then falls back to the plain brief. The outcome (date and source) appears in `docker compose logs`, without URLs.

**F3. Chat with Irin.** As the user, I type a message and Irin answers. Irin can add, list, complete and update tasks through its tools.
- [ ] Each tool Irin ran is shown with the reply: name, arguments and result.
- [ ] Only one message is processed at a time. Send is disabled while a reply is pending, and the server also serializes requests. A slow reply (up to 6 model rounds) does not time out.
- [ ] The conversation, including tool results, is saved in MongoDB. After a page reload or a container restart, the Chat page shows it again.
  - Only the last N messages (the history length setting) go to the model.
  - The cut keeps each tool result together with the call it answers, as `Agent._recent_history` does now.
- [ ] A Reset button, with a confirm step, deletes the saved conversation. If Ollama fails, the chat shows an error and stays usable. After a task change made in chat, the Tasks page shows it without a manual reload.

**F4. Tasks.** As the user, I view, add, complete, reopen, edit and delete my tasks without the model.
- [ ] Filters: Open, Done, All, Overdue, Due today. They match `TaskStore.list`: overdue means an open task with a due date before today. "Today" is in the configured time zone.
- [ ] Add a task:
  - title (required);
  - due date (optional);
  - priority: low, normal or high (default normal);
  - notes (optional).
  
  The task gets the next integer `task_id`.
- [ ] Complete a task, or edit its title, due date (including clearing it), priority or notes. Invalid input shows the `TaskError` message. Each task shows `#task_id`, title, due date, priority and status. Overdue tasks are clearly marked.
- [ ] Reopen turns a done task back into an open one, clears `completed_at` and keeps the same `task_id`.
- [ ] Delete asks for confirmation, then removes the task for good; cancelling changes nothing. Deleted ids are not reused, because the counter is unchanged. Delete and Reopen exist only in the web app. The chat tools stay as they are (add, list, complete, update), so Irin cannot delete tasks.

**F5. Status.** As the user, I can see whether Irin's services are working.
- [ ] MongoDB: reachable yes/no.
- [ ] Ollama: reachable yes/no, and whether the chosen model is pulled. The model name may be shown.
- [ ] Calendar: configured yes/no, with a count. Weather: configured yes/no, with the place name. No calendar URL, or any part of it, appears on the page or in the API response, and no coordinates appear either.
- [ ] The page loads even when MongoDB or Ollama is down; it shows "down" instead of an error page. It shows the "finish setup" prompt when setup is not finished.

**F6. Run and migrate.** As the user, I start Irin once, it comes back by itself after a reboot, and my existing data is still there.
- [ ] `docker compose up --build -d` starts MongoDB, the API and the web app. The web app is on `http://127.0.0.1:<port>`. Every service has `restart: unless-stopped`, and Docker Desktop starts at login. After a reboot, the app and today's brief are available with no commands.
- [ ] After the one-time copy from the host MongoDB, all tasks and briefs are in Docker MongoDB with the same `task_id`s and the same counts. `counters.task_id` is copied too, so the next added task gets the old highest id + 1.
- [ ] The copy refuses to run, or is safe to repeat, if the Docker volume `irin-mongo-data` already holds data.
- [ ] On first startup, if the `settings` document is empty, the old `.env` keys are imported into it once. The keys are:
  - `IRIN_CALENDAR_ICS_URLS`;
  - `IRIN_WEATHER_LAT`, `IRIN_WEATHER_LON` and `IRIN_WEATHER_PLACE`;
  - `IRIN_MODEL`, `IRIN_LANGUAGE` and `IRIN_USER_NAME`;
  - `IRIN_NUM_CTX` and `IRIN_HISTORY_MESSAGES`.
  
  After that, the database is the source of truth, and those `.env` keys are ignored.
- [ ] The README covers:
  - the new setup: Docker, the web URL and the infrastructure-only `.env`;
  - the one-time data copy and settings import;
  - that the old `.env` user keys can be deleted after the import.
  
  It drops the terminal and scheduled-task instructions.

**F7. Settings.** As the user, I change anything personal in the app. It is saved in MongoDB and applied without a rebuild or restart. The scheduler picks up a new brief time or time zone, and the next chat or brief uses the new model, language, location and calendars.
- [ ] **Calendars**: a list of iCal links, each with an optional label. I can add, replace or remove a link.
  - Links are write-only. After saving, the page and the API show only the label, "set", and the kind of host (for example "Google Calendar"), never the URL or any part of its path.
  - A Test button fetches the link and reports one of: ok with today's event count, or an error. The result never includes the URL. Test works on a saved calendar, and on a new link before it is saved.
- [ ] **Location for weather**: search by city name with the Open-Meteo geocoding API (no key; only the typed name is sent), then pick a result. Irin stores the place name, country, latitude and longitude.
  - An option "Use the time zone of this place" sets the time zone from the result.
  - Coordinates appear only on the Settings page.
- [ ] **Other fields**:
  - time zone (IANA, chosen from a picker);
  - brief time (HH:MM);
  - language of the brief and replies;
  - the user's name;
  - the model, chosen from the models pulled in Ollama.
  
  Advanced fields with sane bounds: temperature, context size (`num_ctx`) and history length.
- [ ] Every field validates and shows a clear error. Each field has "Reset to default", and there is one Reset for all fields.

## 4. Pages and flow

- **Today** (home): today's brief, Regenerate, and the "finish setup" prompt when it applies.
- **Chat**: the conversation with Irin, its tool results, and Reset.
- **Tasks**: filter tabs, the task list, and add, complete, reopen, edit and delete (with a confirm step).
- **Status**: service health.
- **Settings**: calendars, location, time zone, brief time, language, name, model, and the advanced fields.

A persistent navigation reaches all five pages.
- **First run:** Today shows "finish setup", the user goes to Settings, then back to Today.
- **Daily:** open the app and read Today. Then go to Chat or Tasks to act on the brief, and come back to Today to Regenerate if needed.
- **When something looks wrong:** Status. When a service is down or setup is unfinished, other pages may link to Status or Settings.

## 5. Data (MongoDB database `irin`, Docker only)

| Collection | Key fields | Notes |
|---|---|---|
| `tasks` | `task_id` (int, unique), `title`, `due` (`YYYY-MM-DD` or null), `priority` (low/normal/high), `status` (open/done), `notes`, `created_at`, `completed_at` | Existing. Index on `(status, due)`. `list()` returns at most 50 by default. |
| `counters` | `_id: "task_id"`, `seq` | Existing. Must be copied in the migration. |
| `briefs` | `date` (unique, `YYYY-MM-DD`), `text`, `source` (model/fallback), `model`, `facts`, `created_at` | Existing. One per local date. `facts` holds event titles, never the URL. |
| `chat_messages` | `seq` (int, unique, gives the order), `role` (user/assistant/tool), `content`, `tool_calls` (assistant only: list of `{name, arguments}`), `tool_name` (tool only), `created_at` | **New.** One shared conversation. Reset deletes every document. The model gets the last N by `seq`. The page loads the whole conversation, paged if long. |
| `settings` | `_id: "user"`; `calendars` (list of `{id, label, url, kind}`); `location` (`{place, country, lat, lon}`); `timezone`; `brief_time`; `language`; `user_name`; `model`; `temperature`; `num_ctx`; `history_messages`; `updated_at`; `imported_from_env` (bool) | **New.** One document. Fields that are missing fall back to the defaults module. `url` is never returned by the API. |

## 6. Must not break

- [ ] `irin/` stays the core package. It may be reorganised, but the core logic stays importable as `irin`, and `pyproject.toml` still builds it.
- [ ] `pytest -q` passes.
  - The existing 16 tests pass, or are rewritten where they covered the removed CLI. For example, `test_logging.py` becomes an API or scheduler test.
  - The 2 e2e tests still skip without `IRIN_E2E`.
  - New tests may be added.
- [ ] The backend container makes the brief at the configured time. When today's brief is missing, it is made at startup once that time has passed.
- [ ] The secret iCal URL never appears in any log or API response, including `docker compose logs` and the Settings API. httpx request logging stays off.
  - Settings changes are logged without secrets, for example "calendar 1 updated".
  - Tests prove it: regenerate a brief, save a calendar and test a calendar, each with a fake secret URL. Then assert the URL appears in neither the responses nor the captured logs.
- [ ] Existing tasks and briefs are in Docker MongoDB after the one-time copy, with the same task ids and a correct counter (see F6). The old `.env` user values are imported once, so nothing is lost.
- [ ] Nothing user-specific is hardcoded. Code holds no city, coordinates, time zone, model name, language, name or URLs.
  - Defaults live in one defaults module and are generic. Suggested: brief time 07:00, language English, time zone UTC, model empty until chosen, `num_ctx` 8192, history 24.
  - Every "today", "overdue" and brief date uses the configured time zone, not the container's clock zone.
  - First run works with an empty `settings` document and shows the "finish setup" prompt.
- [ ] `.env` holds only infrastructure: `MONGODB_URI`, `IRIN_OLLAMA_HOST`, `IRIN_DB` (the existing name for the database setting) and the published ports. `.env` is never baked into an image: it is in `.dockerignore` and passed only at runtime. Inside the containers, `MONGODB_URI` points at the `mongodb` service and `IRIN_OLLAMA_HOST` at `http://host.docker.internal:11434`, even if `.env` still has the old localhost values.
- [ ] Everything starts with `docker compose up --build -d`. Every published port is bound to `127.0.0.1`.
- [ ] There is no CORS wildcard. The app is same-origin through nginx, so it needs no CORS at all. State-changing endpoints accept only JSON requests from the app's own origin, so other websites cannot trigger the tool-running chat or change settings. These endpoints are chat, regenerate, task changes and settings.
- [ ] Both Windows scheduled tasks are unregistered, and the host `mongod` no longer runs at login.

## 7. Out of scope, assumptions, open questions

**Out of scope:**
- voice, a desktop app, a mobile app;
- remote or LAN access, user accounts;
- new assistant tools, including delete or reopen through chat;
- multiple chat conversations;
- streaming replies;
- any terminal interface;
- editing infrastructure settings (`.env`) from the web.

**Assumptions**
- Single user, no login. Localhost binding plus the same-origin check are the security boundary.
- Calendar links are stored as plain text in the local MongoDB. Anyone with access to the PC or to `127.0.0.1:27017` (for example through Compass) can read them. Encrypting them is not in scope.
- MongoDB stays published on `127.0.0.1:27017`, localhost only, so MongoDB Compass works and tests can run from the host. The app itself does not need it.
- The web app is served on `127.0.0.1:8080`. The API is reachable only through nginx.
- The API runs as a single process, so exactly one scheduler runs. A unique index on `briefs.date` backs this up.
- The backend calls Open-Meteo geocoding and fetches calendars for Test, never the browser.
- Replies arrive whole: a "thinking" state is enough, with no streaming. Regenerating overwrites today's brief, and there is no brief history page.
- Ollama on this PC already listens on `0.0.0.0:11434` (the user's `OLLAMA_HOST`), so the containers reach it at `http://host.docker.internal:11434`. The README notes that this also exposes Ollama to the local network.

**Open questions:** none at the moment.
