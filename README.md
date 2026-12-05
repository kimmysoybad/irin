# Irin

Irin is a local, private personal assistant. It runs an open language model on your own PC through [Ollama](https://ollama.com), keeps your data in a local MongoDB, and talks to you like a secretary: it tracks your tasks today, and later will give a spoken morning brief, work by voice, and run on desktop and mobile.

Nothing leaves your computer: the model, the database and the app all run locally.

## Status

**Phase 2: morning brief.** Chat with Irin in the terminal (it adds, lists, updates and completes tasks by calling tools), and get a short morning brief built from your tasks, your calendar and the weather.

Roadmap:

1. ~~Text agent with task tools~~
2. ~~Morning brief (tasks, calendar, weather) on a schedule~~ (this release)
3. Voice: speech-to-text (Whisper) and text-to-speech
4. Desktop app
5. Mobile access over a private network
6. More tools: apps, files, reminders, email drafts

## How it works

```
you ──> Irin (Python) ──> Ollama (runs the model on your GPU)
              │   ▲                 │
              │   └── tool call ────┘   e.g. add_task(title="Buy milk", due="today")
              ▼
           MongoDB (tasks)
```

The model never touches the database directly. It asks for a tool by name with arguments, Irin runs the matching Python function, sends the result back, and the model writes the final answer. This loop lives in [`irin/agent.py`](irin/agent.py); the tools are in [`irin/tools.py`](irin/tools.py).

## Requirements

- Python 3.10 or newer
- [Ollama](https://ollama.com) and a model that supports tool calling. The default is `qwen3:4b-instruct` (about 2.5 GB, runs on a 6 GB GPU). Avoid plain `qwen3:4b`: it is the Thinking variant, which reasons at length before every answer and is several times slower.
- MongoDB, local (see below)

## Setup

```powershell
git clone https://github.com/<you>/irin.git
cd irin
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env                # macOS/Linux: cp .env.example .env
ollama pull qwen3:4b-instruct
```

### MongoDB

Pick one:

- **Docker:** `docker compose up -d` (binds to 127.0.0.1 only).
- **Portable zip (Windows, no install):** download the MongoDB Community Server zip from the [official download page](https://www.mongodb.com/try/download/community), extract it, then:
  ```powershell
  .\scripts\start-mongodb.ps1 -MongoHome <extracted folder> -DataDir <folder for data>
  ```
- **Installed MongoDB Community Server**: any local install on `localhost:27017` works.

Keep MongoDB on localhost. Do not expose a MongoDB without authentication to a network.

## Run

```powershell
python -m irin
```

```
you> add buy milk for today and finish the report by Friday, high priority
  [tool] add_task({'title': 'Buy milk', 'due': 'today'}) -> {...}
  [tool] add_task({'title': 'Finish the report', 'due': '2026-12-11', 'priority': 'high'}) -> {...}
irin> Added "Buy milk" for today and "Finish the report" for Friday (high priority).
```

Commands: `/brief` makes a fresh brief, `/tasks` shows open tasks, `/reset` clears the chat, `/quit` exits. Add `--quiet` to hide tool calls.

## Morning brief

When Irin starts, it shows today's brief, and makes it first if it does not exist yet:

```
=== Brief for 2026-12-07 ===
Good morning. Partly cloudy in Jakarta, 26°C, 20% chance of rain. You have a call with the
New York team at 08:00, then the team standup at 10:00 and the dentist at 15:00. The
electricity bill is overdue, and the client invoice is due today (high priority).
First, send the invoice to the client.
```

The brief is built in two steps:

1. **Collect facts** from each source separately ([`irin/brief.py`](irin/brief.py)): open tasks (overdue, due today, due this week), today's calendar events ([`irin/calendar_feed.py`](irin/calendar_feed.py)) and the weather ([`irin/weather.py`](irin/weather.py)). A source that fails is reported as "unavailable" instead of breaking the brief.
2. **Write the brief** with the model, using only those facts. If Ollama is not reachable, a plain-text brief is built from the same facts, so there is always a brief.

Briefs are saved in MongoDB, one per day.

```powershell
python -m irin brief               # make today's brief now
python -m irin brief --if-missing  # only if today's brief does not exist yet
```

**Calendar:** put your calendar's secret iCal address in `IRIN_CALENDAR_ICS_URLS` in `.env`. In Google Calendar: *Settings › your calendar › Integrate calendar › Secret address in iCal format*. Anyone with this link can read your calendar, so keep it only in `.env` (it is gitignored, and Irin never prints or logs it). If it leaks, reset it on the same settings page. Google's iCal feed can lag behind recent edits by a few hours.

**Weather:** set `IRIN_WEATHER_LAT`, `IRIN_WEATHER_LON` and `IRIN_WEATHER_PLACE`. Weather comes from [Open-Meteo](https://open-meteo.com) (free, no key); only the coordinates are sent.

### Run it every morning (Windows)

```powershell
.\scripts\register-schedule.ps1 -MongoHome <mongodb folder> -DataDir <data folder> -Time 07:00
```

This registers two scheduled tasks for your user (no admin, no stored password):

- **Irin MongoDB**: starts MongoDB hidden when you log in.
- **Irin Morning Brief**: makes the brief daily at 07:00. If the PC was off, it runs at your next login. It waits up to 3 minutes for MongoDB and Ollama, and logs to `logs/brief.log`.

Ollama must start at login too (the Ollama app does this by default). Remove the tasks with `.\scripts\register-schedule.ps1 -Unregister`.

## Configuration

Set in `.env` or as environment variables:

| Variable | Default | Meaning |
|---|---|---|
| `MONGODB_URI` | `mongodb://localhost:27017` | MongoDB connection |
| `IRIN_DB` | `irin` | Database name |
| `IRIN_MODEL` | `qwen3:4b-instruct` | Ollama model (must support tools) |
| `IRIN_NUM_CTX` | `8192` | Context window in tokens |
| `IRIN_HISTORY_MESSAGES` | `24` | Recent chat messages sent with each request |
| `IRIN_OLLAMA_HOST` | `OLLAMA_HOST`, else `http://127.0.0.1:11434` | Ollama server to connect to (`0.0.0.0` is mapped to `127.0.0.1`) |
| `IRIN_USER_NAME` | (empty) | Your name, so Irin can address you |
| `IRIN_LANGUAGE` | `English` | Language of the morning brief |
| `IRIN_CALENDAR_ICS_URLS` | (empty) | Secret iCal links, comma-separated |
| `IRIN_WEATHER_PLACE` | (empty) | Place name shown in the brief |
| `IRIN_WEATHER_LAT`, `IRIN_WEATHER_LON` | (empty) | Coordinates for the weather |

## Tests

```powershell
pytest                       # unit tests (need MongoDB; they use a throwaway irin_test database)
$env:IRIN_E2E = "1"; pytest  # also run the end-to-end test with the real model
```

## License

[MIT](LICENSE)
