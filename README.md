# Irin

Irin is a local, private personal assistant. It runs an open language model on your own PC through [Ollama](https://ollama.com), keeps your data in a local MongoDB, and works like a secretary: it tracks your tasks, chats with you, and has a short morning brief ready when you turn the PC on.

Everything runs on your computer, in Docker, and is reachable only on `127.0.0.1`. You use Irin through its web app at **http://127.0.0.1:8080**. There is no terminal interface.

## How it works

```
browser ──> frontend (nginx, 127.0.0.1:8080) ──/api──> backend (FastAPI) ──> Ollama on the host
                                                           │   ▲               (runs the model)
                                                           │   └── tool call: add_task(title="Buy milk", due="today")
                                                           ▼
                                                       MongoDB (Docker volume)
```

- **frontend**: the web app (Vite + React, served by nginx). nginx also forwards `/api` to the backend, so the browser talks to one origin only.
- **backend**: a thin FastAPI layer over the `irin` Python package:
  - tasks ([`irin/tasks.py`](irin/tasks.py));
  - the chat agent and its tools ([`irin/agent.py`](irin/agent.py), [`irin/tools.py`](irin/tools.py));
  - the morning brief ([`irin/brief.py`](irin/brief.py));
  - settings ([`irin/settings.py`](irin/settings.py));
  - the scheduler that makes the brief every day ([`irin/scheduler.py`](irin/scheduler.py)).
- **mongodb**: MongoDB 8.0. All data lives in the Docker volume `irin-mongo-data`.
- **Ollama** stays on Windows. The backend reaches it at `http://host.docker.internal:11434`.

The model never touches the database directly. It asks for a tool by name with arguments; Irin runs the matching Python function, sends the result back, and the model writes the answer. In chat you see each tool Irin ran, with its arguments and result.

## Requirements

- Windows 11 with [Docker Desktop](https://www.docker.com/products/docker-desktop/). Turn on *Settings › General › Start Docker Desktop when you sign in*, so Irin comes back after a reboot.
- [Ollama](https://ollama.com) with at least one model that supports tool calling, for example `qwen3:4b-instruct` (about 2.5 GB, runs on a 6 GB GPU). Avoid plain `qwen3:4b`: it is the Thinking variant, which reasons at length before every answer and is several times slower.
- **Ollama must listen on all interfaces**, so that the containers can reach it. Set the Windows user environment variable `OLLAMA_HOST=0.0.0.0`, then restart Ollama. **Note:** this also makes Ollama reachable from other devices on your local network (port 11434). Ollama has no password. Only do this on a network you trust, or block port 11434 for other machines in Windows Firewall.

## Setup

```powershell
git clone https://github.com/<you>/irin.git
cd irin
copy .env.example .env      # optional: the defaults work as they are
ollama pull qwen3:4b-instruct
docker compose up --build -d
```

Open **http://127.0.0.1:8080**. On the first run, Today shows "finish setup". Go to **Settings** and choose:

- **Model:** one of the models pulled in Ollama.
- **Location:** search for your city. Irin stores the place name and its coordinates for the weather. Tick "Use the time zone of this place" to set the time zone too.
- **Time zone:** used for every "today", overdue task and brief date.
- **Brief time:** when the morning brief is made (default 07:00).
- **Calendars:** paste a secret iCal link, give it a label and press Test. In Google Calendar the link is under *Settings › your calendar › Integrate calendar › Secret address in iCal format*. Anyone with this link can read your calendar. Irin never shows it again after you save it: the page shows only the label and the provider. If a link leaks, reset it in Google Calendar and replace it here.
- **Also:** language, your name, and the advanced fields (temperature, context size, history length).

Changes apply at once, without a restart.

`docker compose up --build -d` is also how you update Irin after pulling new code. Every service has `restart: unless-stopped`, so after a reboot, Docker Desktop starts Irin again and the backend makes any brief it missed.

### `.env`: infrastructure only

`.env` is optional and holds only infrastructure settings (see [`.env.example`](.env.example)):

| Variable | Default | Meaning |
|---|---|---|
| `IRIN_MONGO_PORT` | `27017` | Port on `127.0.0.1` where MongoDB is published, for MongoDB Compass and the tests |
| `MONGODB_URI` | `mongodb://localhost:27017` | MongoDB for host-side tools (tests, migration). Inside Docker it is always `mongodb://mongodb:27017` |
| `IRIN_OLLAMA_HOST` | `OLLAMA_HOST`, else `http://127.0.0.1:11434` | Ollama for host-side runs. Inside Docker it is always `http://host.docker.internal:11434` |
| `IRIN_DB` | `irin` | Database name |
| `IRIN_ALLOWED_ORIGINS` | `http://127.0.0.1:8080,http://localhost:8080` | Browser origins that may change data |

`.env` is never copied into an image. Compose passes it to the backend at runtime.

## Using Irin

- **Today:** today's brief, with when it was made. **Regenerate** makes a fresh one. A brief marked as the plain version was made without the model, because Ollama was not reachable.
- **Chat:** talk to Irin. It can add, list, complete and update tasks. The conversation is saved; **Reset** deletes it.
- **Tasks:** filter by Open, Done, All, Overdue or Due today. Add, edit, complete, reopen and delete tasks.
- **Status:** whether MongoDB and Ollama are up, whether the chosen model is pulled, and whether the calendar and weather are configured.
- **Settings:** everything personal (see above).

### The morning brief

The backend makes today's brief at the brief time, in your time zone. If the PC was off or asleep at that time, the backend makes the brief soon after it starts or wakes. The backend never replaces a brief that already exists, so a brief you regenerated stays. If Ollama is not up yet, the backend waits up to 3 minutes, then writes a plain brief from the same facts.

The brief is built in two steps:

1. **Collect facts** from each source separately:
   - open tasks: overdue, due today and due this week;
   - today's calendar events ([`irin/calendar_feed.py`](irin/calendar_feed.py));
   - the weather from [Open-Meteo](https://open-meteo.com) ([`irin/weather.py`](irin/weather.py)). It is free and needs no key. Only your coordinates are sent; the city search sends only the typed name.
   
   A source that fails is reported as "unavailable" instead of breaking the brief.
2. **Write the brief** with the model, using only those facts.

The outcome is logged without links:

```powershell
docker compose logs backend
# ... INFO irin.scheduler: brief for 2026-12-07 saved (source: model)
```

## Moving your data from the old setup

This applies only if you used Irin before (terminal chat, host MongoDB and Windows scheduled tasks). Do it once.

1. **Remove the old scheduled tasks** in PowerShell:
   ```powershell
   Unregister-ScheduledTask -TaskName 'Irin MongoDB','Irin Morning Brief' -Confirm:$false
   ```
2. **Keep the old host MongoDB running** on `127.0.0.1:27017`. Start it the way you did before, if needed. It is the copy source.
3. **Start only the Docker MongoDB, on another port**, because 27017 is still in use. Put `IRIN_MONGO_PORT=27018` in `.env`, then run:
   ```powershell
   docker compose up -d mongodb
   ```
4. **Copy the data.** The script copies tasks, the task counter and the briefs, keeping every id. It refuses to run if the Docker MongoDB already holds tasks or briefs. It prints the counts before and after and checks that they match.
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe scripts\migrate_host_mongo.py --source mongodb://127.0.0.1:27017 --target mongodb://127.0.0.1:27018
   ```
5. **Stop the host MongoDB** for good (end its process), and make sure it no longer starts at login.
6. **Move the Docker MongoDB back to port 27017** (optional; it keeps MongoDB Compass connections unchanged). Remove the `IRIN_MONGO_PORT` line from `.env`.
7. **Start everything:**
   ```powershell
   docker compose up --build -d
   ```

**Settings import:** at its first start, the backend imports your old personal `.env` keys into the settings in MongoDB, once. These are:
- `IRIN_CALENDAR_ICS_URLS`;
- `IRIN_WEATHER_LAT`, `IRIN_WEATHER_LON` and `IRIN_WEATHER_PLACE`;
- `IRIN_MODEL`, `IRIN_LANGUAGE` and `IRIN_USER_NAME`;
- `IRIN_NUM_CTX` and `IRIN_HISTORY_MESSAGES`.

The old setup had no time-zone setting, so open **Settings** once and choose your time zone. After that, the database is the source of truth: you can delete those keys from `.env`, and later changes to them are ignored.

## Development

The `irin` package needs Python 3.11.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

- **Tests** need a MongoDB. They use only the throwaway `irin_test*` databases and never touch `irin`. They read `MONGODB_URI` (default `mongodb://localhost:27017`). Tests that need MongoDB are skipped when none is reachable.
- **Fakes:** the tests replace Ollama, the calendar, the weather and the city search with fakes. The secret-link test runs a local HTTP server.
- **End-to-end tests** use the real model:
  ```powershell
  $env:IRIN_E2E = "1"; $env:IRIN_E2E_MODEL = "qwen3:4b-instruct"; .\.venv\Scripts\python.exe -m pytest -q
  ```
- **Run the API on the host** with `.\.venv\Scripts\python.exe -m irin`. It listens on `http://127.0.0.1:8000` and reads `.env`. The Docker setup is the normal way to run Irin.
- **API reference:** [`team/API.md`](team/API.md). **Data model:** [`team/DATA.md`](team/DATA.md).

### Frontend

The web app is in `frontend/`: Vite, React 19 and React Router, in plain JavaScript. The design is in [`team/DESIGN.md`](team/DESIGN.md) and the design tokens are in `frontend/src/styles/tokens.css`.

- `src/pages/`: Today, Chat, Tasks, Status and Settings.
- `src/components/`: shared parts (dialogs, menus, forms, the combobox, the calendar list).
- `src/state/AppState.jsx`: status, the chat conversation and toasts, shared by all pages.
- `src/api.js`: every API call. It sends `Content-Type: application/json` on every request.
- `nginx.conf`: serves the built app, sends unknown paths to `index.html`, and forwards `/api/` to `http://backend:8000` with 900-second timeouts.

Node is not needed on the host. Docker builds the app in two stages: `npm ci` and `npm run build` in `node:22-alpine`, then the files are served by `nginx:1.27-alpine`. Build and run only the frontend image, for example to check a change:

```powershell
docker build -t irin-frontend-check .\frontend
```

`docker compose up --build` rebuilds it with the rest of the stack. To work with live reload, run `npm install` and `npm run dev` inside a `node:22-alpine` container; the Vite dev server forwards `/api` to `http://localhost:8000`, set in `frontend/vite.config.js`. Change that target when the API runs elsewhere, for example `http://host.docker.internal:8000` from inside a container.

Notes on how the frontend was built and checked are in [`team/FRONTEND.md`](team/FRONTEND.md).

## Privacy and security

- **Network:**
  - Every published port is bound to `127.0.0.1`: the web app on 8080 and MongoDB on 27017.
  - The API is not published at all; only nginx reaches it.
  - Ollama is the exception (see Requirements).
- **No accounts, no login.** To stop other websites from using Irin through your browser, every request that changes data must be JSON from Irin's own origin. There is no CORS.
- **Calendar links:**
  - They are stored in plain text in the local MongoDB. Anyone with access to your PC, or to `127.0.0.1:27017`, can read them.
  - They never appear in any API response, error message or log line.
- **What leaves your PC:** the weather request sends only your coordinates. The city search sends only the name you type.

## License

[MIT](LICENSE)
