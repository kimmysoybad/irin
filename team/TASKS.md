# Tasks, loop round 1

Owner: project manager. Sources: `REVIEW.md` round 0 and `ISSUES.md` 14-17. Only open fixes are listed, in priority order. The backend items come first, because frontend items depend on them.

The following are not tasks:
- Docker Desktop autostart: the user or team lead does it.
- ISSUES 18: the user approved the design direction.
- The empty country on the imported location: the user can pick the city again in Settings.

Rule for every task: `pytest -q` still passes (currently 70 passed, 2 skipped), and `docker compose up --build -d` still comes up healthy. Update `API.md` whenever a response shape changes.

## Backend

**B1. `completed_at` in task responses** (ISSUES 16; REQUIREMENTS F4, DESIGN "Done 4 Dec").
- What: add `completed_at` to every task object the API returns: ISO time, or `null` when the task is open. Chat tool results stay unchanged.
- Done when: after a complete, `GET /api/tasks?status=done` shows `completed_at` set. After a reopen, the same task shows `null`. A test covers both.

**B2. Advanced-setting bounds from the API** (ISSUES 14; REQUIREMENTS no-hardcode rule, DESIGN 9.21).
- What: `GET /api/settings` returns a `bounds` object: min, max and step for `temperature`, `num_ctx` and `history_messages`. The values are read from `irin/defaults.py`.
- Done when: the response has `bounds`. Changing a bound in `irin/defaults.py` changes the response, and a test checks this.

**B3. Per-filter counts** (ISSUES 15; DESIGN "Filter tab labels and counts").
- What: `GET /api/tasks` also returns counts of open tasks that are overdue and due today, in the configured time zone.
- Done when: the response has `counts.overdue` and `counts.today`, matching the Overdue and Due-today lists. A test covers both.

**B4. Country in Status weather** (ISSUES 17).
- What: `GET /api/status` returns `weather.country` next to `weather.place`. It is empty or `null` when the location has no country.
- Done when: the field is present and comes from the saved location. No coordinates are added.

## Frontend

**F1. Verify Chat "Try again"** (REVIEW item 6; REQUIREMENTS F3). This is a self-check, not a new feature.
- What: make a reply fail, for example by stopping Ollama or pointing the backend at a wrong host. Check that the inline alert appears and that Try again resends. Fix it if it doesn't work.
- Done when: after a failure, Try again (with Ollama back) gets a reply. The saved conversation holds the user's message only once after a reload. Record the result in `FRONTEND.md`.

**F2. "Done 4 Dec" on done tasks** (needs B1).
- What: done rows show "Done" plus the date of `completed_at`, in the configured time zone.
- Done when: on the Done filter, a task completed today shows today's date. A reopened task shows no done date.

**F3. Notes are clearly notes** (REVIEW item 5).
- What: show the notes preview as DESIGN.md specifies: one line, text-muted, with an ellipsis. Mark it as a note (an icon or a label) so that "At 19:30" no longer looks like the due time.
- Done when: task #1 (notes "At 19:30") shows a visibly distinct note line, apart from the due date. The full notes show in Edit.

**F4. Settings uses API bounds** (needs B2).
- What: remove the `BOUNDS` copy from `frontend/src/pages/Settings.jsx`. Take `min`, `max` and `step`, the helper text and the out-of-range message from `bounds` in `GET /api/settings`.
- Done when: `BOUNDS` no longer exists. The helper text matches the API, and an out-of-range value shows the API's numbers.

**F5. Counts on Overdue and Due today tabs** (needs B3).
- What: show "Overdue · 2" and "Due today · 1" only when the count is above 0, as DESIGN.md specifies. Read counts from the API, never from the list on screen. Refresh them after any task change, including changes made in chat.
- Done when: the counts match the lists, update after complete, reopen, delete or add, and are hidden at 0.

**F6. Country on Status** (needs B4).
- What: show "Lisbon, Portugal" when a country exists, and only the place when it does not, with no stray comma.
- Done when: both cases render correctly.

## Designer

None.
