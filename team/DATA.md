# Irin data

Owner: backend developer. MongoDB 8.0 runs in the `mongodb` container. The data lives in the named volume `irin-mongo-data`; with the Compose project name `irin`, Docker calls it `irin_irin-mongo-data`. The database is `irin` (set by `IRIN_DB`). MongoDB is published on `127.0.0.1:${IRIN_MONGO_PORT:-27017}` only, for MongoDB Compass and the host-side tests.

The backend creates every index at startup, and again on the first request if MongoDB was down at startup. All timestamps are stored as UTC BSON dates. Calendar dates (`due`, `date`) are `YYYY-MM-DD` strings in the user's time zone from Settings.

## Collections

### `tasks`

| Field | Type | Notes |
|---|---|---|
| `_id` | ObjectId | MongoDB's id. Never shown to the model or the user |
| `task_id` | int | The short id the user and the model see (1, 2, 3, ...). Unique. Never reused |
| `title` | string | Required, trimmed |
| `due` | string or null | `YYYY-MM-DD`. "today" and "tomorrow" are resolved in the Settings time zone |
| `priority` | string | `low`, `normal` (default) or `high` |
| `status` | string | `open` or `done` |
| `notes` | string or null | |
| `created_at` | date | |
| `completed_at` | date or null | Set by complete. Cleared by reopen |

Indexes:
- `task_id` (unique);
- `(status, due)`.

Behaviour:
- `TaskStore.list()` returns at most 50 tasks by default; the API asks for up to 200, and at most 500.
- Overdue means an open task with `due` before today.
- Delete removes the document and leaves the counter alone, so ids are never reused.

### `counters`

| `_id` | `seq` | Notes |
|---|---|---|
| `"task_id"` | int | The last `task_id` handed out. The next task gets `seq + 1` |
| `"chat_seq"` | int | The last chat message `seq` handed out. **New.** Reset does not touch it |

### `briefs`

| Field | Type | Notes |
|---|---|---|
| `date` | string | `YYYY-MM-DD` in the Settings time zone. Unique: one brief per date |
| `text` | string | The brief |
| `source` | string | `model` or `fallback` (the plain version, made without the model) |
| `model` | string or null | The model that wrote it; `null` for a fallback |
| `facts` | string | The facts the model received. It holds event titles, never calendar links |
| `created_at` | date | |

Index: `date` (unique).

Writes:
- **Regenerate** replaces the day's brief.
- **The scheduler** only inserts. If a brief for the date already exists, the unique index rejects the insert and the existing brief stays.

### `chat_messages` (new)

| Field | Type | Notes |
|---|---|---|
| `seq` | int | Unique, increasing. Gives the order |
| `role` | string | `user`, `assistant` or `tool` |
| `content` | string | The text, or for `tool` the JSON result as a string |
| `tool_calls` | list | Assistant messages only: `[{"name": "add_task", "arguments": {...}}]`, possibly empty |
| `tool_name` | string | Tool messages only |
| `created_at` | date | |

Index: `seq` (unique).

Behaviour:
- There is one shared conversation.
- Only the last `history_messages` messages, by `seq`, go to the model. The cut starts at a user message, so a tool result is never sent without the call that produced it.
- Reset deletes every document.
- If the model fails before any tool runs, the unanswered user message is deleted again.

### `settings` (new)

One document with `_id: "user"`. A field that is missing falls back to the default in `irin/defaults.py`. The document is read fresh for every request and every scheduler check, so changes apply without a restart.

| Field | Type | Default | Notes |
|---|---|---|---|
| `calendars` | list | `[]` | Items are `{id, label, url, kind}`. `id` is 8 hex characters. `url` is the secret iCal link and is never returned by the API. `kind` is the provider name taken from the host. At most 10 |
| `location` | object or null | `null` | `{place, country, lat, lon}`. Used for the weather |
| `timezone` | string | `UTC` | IANA name. Every "today", "overdue", brief date and greeting uses it |
| `brief_time` | string | `07:00` | `HH:MM` in `timezone` |
| `language` | string | `English` | Language of the brief and of chat replies |
| `user_name` | string | `""` | |
| `model` | string | `""` | An Ollama model. Empty until the user picks one |
| `temperature` | number | `0.2` | 0 to 2 |
| `num_ctx` | int | `8192` | 2048 to 131072 |
| `history_messages` | int | `24` | 2 to 200 |
| `updated_at` | date | | The last change |
| `imported_from_env` | bool | | `true` once the one-time `.env` import has run (even if nothing was imported) |

- **Setup is complete** when `model`, `timezone` and `location` are all stored in the document. The default UTC does not count as a chosen time zone.
- **Reset** removes fields from the document, so their defaults apply again. "Reset all" never removes `calendars`, because their links are write-only and could not be recovered. Calendars are removed one at a time.
- **Security:** the calendar links are stored as plain text. Anyone with access to the PC or to `127.0.0.1:27017` (for example through MongoDB Compass) can read them. They are kept out of every API response and every log line. The app sets the `httpx`, `httpcore` and `pymongo` loggers to WARNING, because those libraries log request URLs and whole database commands.

### One-time import from `.env`

At the first start, if there is no `settings` document, the backend creates it from these old `.env` keys:

| `.env` key | Becomes |
|---|---|
| `IRIN_CALENDAR_ICS_URLS` (comma-separated) | `calendars`, with empty labels |
| `IRIN_WEATHER_LAT`, `IRIN_WEATHER_LON`, `IRIN_WEATHER_PLACE` | `location` (`country` empty) |
| `IRIN_MODEL` | `model` |
| `IRIN_LANGUAGE` | `language` |
| `IRIN_USER_NAME` | `user_name` |
| `IRIN_NUM_CTX` | `num_ctx` |
| `IRIN_HISTORY_MESSAGES` | `history_messages` |

- Invalid values are skipped. The log names the key, never its value.
- The document is created with `insert_one`, so the import cannot run twice.
- From then on the database is the source of truth, and these keys are ignored.
- The old setup had no time-zone setting; it used the PC clock. So after the import, the time zone is still unset, and the app shows "finish setup" until the user picks one.

## Migration from the host MongoDB

`scripts/migrate_host_mongo.py` copies `tasks`, `counters` and `briefs` from the old host MongoDB into the Docker MongoDB. `chat_messages` and `settings` are new and are not copied.

```powershell
.\.venv\Scripts\python.exe scripts\migrate_host_mongo.py --source mongodb://127.0.0.1:27017 --target mongodb://127.0.0.1:27018
```

- **Ids:** every document keeps its `_id`, and every task keeps its `task_id`. `counters.task_id` is copied, so the next new task gets the old counter + 1.
- **Refusal:** it refuses to run (exit code 3) if the target database already holds tasks or briefs. With `--force`, it upserts by `_id`; that is safe to repeat and never moves a counter backwards.
- **Output:** it prints the counts of the three collections before and after. It checks that every source `_id` and `task_id` is in the target, that the counts match (without `--force`), and that the counter is the same.
- **Exit codes:**
  - 0: the copy was verified;
  - 1: the verification failed;
  - 2: source and target are the same database;
  - 3: refused.
- **Options:** `--db` (default `irin`) names the database on both sides. `--target-db` names a different database on the target.

The steps around it (ports, stopping the host `mongod`) are in the README, under "Moving your data from the old setup".
