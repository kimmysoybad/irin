# Review, round 0 (team lead, 2026-12-05, real `irin` project)

Checked on the running stack (`docker compose up --build -d`, all three services healthy), not from agent reports.

## Setup done by the team lead
- Both Windows scheduled tasks unregistered. Host MongoDB data backed up to a dated backup folder next to the old data.
- Migration: host 27017 → Docker 27018, then the stack restarted on 27017. Source and target both: 1 task, 1 brief, max id 1, counter 1. Host `mongod` shut down cleanly.
- Settings imported once from `.env` (1 Google calendar, the weather place, `qwen3:4b-instruct`, name). Time zone set to the user's time zone through the API; `setup_complete` is true.
- Docker Desktop "start at login" is still OFF; the user must tick it in Docker Desktop Settings → General.

## Acceptance criteria
| Area | Result | Evidence |
|---|---|---|
| F1 Today | pass | Brief shown with date, time, model, Regenerate; regenerate via API returned `source: model` |
| F2 Automatic brief | partial | Scheduler unit-tested; real 07:00 run and reboot catch-up not yet observed |
| F3 Chat | pass | Real message created task #3 with an "Added task #3" chip; saved history; Tasks page showed it |
| F4 Tasks | pass with gaps | Add via API got id 2 (max+1), delete worked, id 3 after it (never reused). Gaps: no `completed_at` in responses (ISSUES 16), no counts per filter (ISSUES 15) |
| F5 Status | pass | Mongo up, Ollama up, model pulled, calendar configured (1), weather set, brief 07:00 the user's time zone |
| F6 Run and migrate | pass, except Docker autostart | See above |
| F7 Settings | pass | No URL in the page HTML; calendar Test ok (0 events today); time zone saved; cross-origin PATCH → 403 |
| Secret URL | pass | `docker compose logs` has 0 matches for `calendar.google.com`, `private-`, `.ics` after Test and Regenerate |
| Tests | pass | `70 passed, 2 skipped` against the Docker MongoDB (only `irin_test*` databases used; real data unchanged) |
| Responsive / themes | pass | 375px: bottom tab bar, no horizontal scroll; light and dark both render; no console errors |

## Open problems
1. ISSUES 16: task responses lack `completed_at`, so Done tasks cannot show when they were done (REQUIREMENTS F4 Reopen mentions clearing it).
2. ISSUES 15: no per-filter counts on the Tasks tabs.
3. ISSUES 14: advanced-field bounds are duplicated in the frontend; expose them from the API.
4. ISSUES 17: Status weather shows no country; the imported location has an empty country (old `.env` had none).
5. Task notes are shown as a bare line ("At 19:30") under the title, which reads like a time; label or style it as a note.
6. Not verified: Chat "Try again" after a failed reply.
