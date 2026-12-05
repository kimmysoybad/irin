# Open issues and decisions (backend)

Owner: backend developer. These are points where the brief was wrong, incomplete or impossible as written, with the choice that was made instead.

1. **No host MongoDB was listening on 127.0.0.1:27017 during this work.** The brief said it was. The tests were run against a throwaway MongoDB in the Compose test project `irin-devtest`, published on 127.0.0.1:27019:
   ```powershell
   $env:MONGODB_URI = 'mongodb://127.0.0.1:27019'
   .\.venv\Scripts\python.exe -m pytest -q
   ```
   Without any MongoDB, the database tests are skipped, not failed. The real `irin` database was never opened.

2. **The time zone is not part of the one-time `.env` import.** The old setup had no time-zone key; it used the Windows clock. After the import, `timezone` stays unset, so:
   - Today shows "finish setup" until the user picks a time zone in Settings.
   - Until then, the scheduler uses the default UTC. The 07:00 brief therefore runs at 07:00 UTC, for example 14:00 at UTC+7.
   
   The team lead should set the time zone in Settings right after the migration. No network lookup was added to the import.

3. **Port conflict during the migration.** The Docker MongoDB is published on `${IRIN_MONGO_PORT:-27017}`, the same port the host `mongod` uses. The README's migration steps handle this: start the Docker MongoDB with `IRIN_MONGO_PORT=27018`, copy the data, stop the host `mongod`, then remove the override. `docker compose up` fails with "port is already allocated" while the host `mongod` still runs on 27017.

4. **Content-Type on requests without a body.** Every POST, PUT, PATCH and DELETE must send `Content-Type: application/json`, including `DELETE /api/tasks/{id}`, `POST /api/tasks/{id}/complete` and `POST /api/brief/regenerate`. Otherwise the answer is 415. The frontend should send the header on every request, with `{}` as the body where there is nothing to send.

5. **Proxy timeouts (frontend and nginx).** A chat message can take up to 6 model rounds of up to 120 s each. nginx needs `proxy_read_timeout 900s;` (and a matching `proxy_send_timeout`) for `/api`. nginx must also pass the browser's `Origin` header through unchanged, which is its default.

6. **Ollama is exposed to the LAN.** Ollama listens on `0.0.0.0:11434` so the containers can reach it through `host.docker.internal`. This also exposes it, without a password, to the local network. The README says so and suggests a Windows Firewall rule. Not changed here.

7. **The full stack cannot start before the frontend exists.** `frontend: build: ./frontend` needs `frontend/Dockerfile` and the nginx config from the frontend developer. Until then, only `mongodb backend` can be started. They were smoke-tested in the `irin-devtest` project.

8. **pymongo also logs secrets at DEBUG.** pymongo writes whole commands and replies to the `pymongo.*` loggers at DEBUG, including the calendar links in the `settings` document. Besides `httpx` and `httpcore`, the app therefore sets `pymongo` to WARNING. The secret-link test captures every record at DEBUG and checks this.

9. **"Reset all" keeps calendars** (team lead decision). Calendar links are write-only, so `POST /api/settings/reset` never removes them, and `"calendars"` cannot be reset by name. They are removed one at a time.

10. **Calendar links are stored in plain text** in MongoDB, as REQUIREMENTS section 7 accepts. Anyone with MongoDB Compass access to `127.0.0.1:27017` can read them.

11. **Forced migration and duplicate dates.** If the Docker backend has already made a brief before the copy, `--force` cannot copy the old brief for that same date, because `briefs.date` is unique. The script then reports the skipped documents and the verification fails (exit code 1). The README order avoids this: it starts only `mongodb` before the copy, not the backend.

12. **One model-family check in code.** `irin/agent.py` adds `/no_think` to the system prompt for hybrid Qwen3 models. This is behaviour for a model family, not a user setting, so it stays in code. The model itself is chosen only in Settings; its default is empty, in `irin/defaults.py`.

13. **The frontend needs its own `.dockerignore`.** The root `.dockerignore` covers only the backend build, whose context is the repository root. The frontend's build context is `./frontend`, so the root file's `frontend/node_modules` line has no effect there. The frontend developer should add `frontend/.dockerignore` (with `node_modules` and `dist`).

# Frontend notes

Owner: frontend developer. Entries 1 to 13 above are unchanged.

## For backend

14. **The bounds of the advanced settings are not in the API.** DESIGN.md 9.21 asks the form to take the minimum and maximum of each advanced field from the API, but `GET /api/settings` returns only values and defaults. The frontend copies the bounds from `irin/defaults.py` into `frontend/src/pages/Settings.jsx` (`BOUNDS`). If the backend changes a bound, the form must be changed too. A `bounds` object in `GET /api/settings` would remove the copy. The server still checks every value, and its 422 message is shown under the field.

15. **`GET /api/tasks` has no counts per filter.** The filter tabs (Open, Today, Overdue, Done, All) therefore show no numbers. Counting would need one request per filter.

16. **Task responses have no `completed_at`.** The Done list cannot say when a task was done (for example "Done 4 Dec"), so it shows only the "Done" tag.

17. **The weather part of `GET /api/status` gives the place name only, with no country.** Status shows "Lisbon", which is ambiguous for common place names. Settings shows the country because it comes from the city search.

## For the designer

18. **The impeccable audit flags two choices that DESIGN.md asks for.** It reports the small "TODAY" label above the date heading (a "kicker above heading" pattern) and the cream palette as common AI-made patterns. Both were kept, because DESIGN.md specifies them. Change DESIGN.md if you want them changed.
