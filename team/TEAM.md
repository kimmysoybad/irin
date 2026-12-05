# Irin dev team

Project: **Irin**, a local personal secretary (Ollama + MongoDB). Folder: `E:\work\irin` (refactor mode, existing project).

## Roles
1. Senior project manager: requirements (`REQUIREMENTS.md`), task lists (`TASKS.md`)
2. Senior frontend dev: `frontend/` (Vite + React, served by nginx)
3. Senior backend dev: Python FastAPI layer over the existing `irin/` package, `API.md`, `DATA.md`, `docker-compose.yml`
4. Senior web designer: `DESIGN.md`, `frontend/src/styles/tokens.css`

## Decisions from the user (2026-12-05)
- Frontend: Vite + React, built in Docker, served by nginx (Node only inside the build container).
- Backend: stays Python. FastAPI + uvicorn on top of `irin/` (TaskStore, Agent, make_brief). `irin/` stays where it is.
- Database: Docker MongoDB becomes the only database, published on `127.0.0.1:27017` (user asked). Existing `tasks`, `counters`, `briefs` are copied in once; the "Irin MongoDB" logon task is removed; Docker Desktop starts at login.
- Ollama stays on the host; containers reach it at `http://host.docker.internal:11434`.
- No git commits or pushes as part of this work.
- Remove all terminal use (user, 2026-12-05): the terminal chat and the `python -m irin brief` CLI go away; the backend container makes the 07:00 brief and catches up at startup; both Windows scheduled tasks are removed. Irin runs only through Docker and the website.

## Status
- Phase: done
- Loop: 1 done

## Log
- Phase 0: team set up; stack and database decided by the user.
- Phase 1: REQUIREMENTS.md written and approved by the user (5 pages incl. Settings; chat history saved; task delete/reopen; nothing user-specific hardcoded).
- Phase 2: backend dev (FastAPI in `irin/api/`, scheduler, settings, compose, migration script) and designer (DESIGN.md, tokens.css) started. Backend tests compose only under project `irin-devtest`; the real `irin` project, data migration, scheduled-task removal and Docker autostart are left to the team lead in Phase 4.
- Phase 2 done: designer ("the morning letter": paper, ink, clay accent; Newsreader/Figtree/JetBrains Mono) and backend (70 passed, 2 skipped; devtest smoke OK). Lead decisions: "Reset all" keeps calendar links. Note: the host mongod shut down at 22:14 (console terminated), data is on disk; start it manually for the migration. Time zone must be set to the user's time zone after migration (not in old .env).
- Phase 3: frontend dev built all 5 pages (React 19, nginx).
- Phase 4 (lead, 2026-12-05): scheduled tasks unregistered; host data backed up to a dated backup folder next to the old data; migration 1 task / 1 brief / counter 1 verified; real stack up on 127.0.0.1:8080; time zone set to the user's time zone; 70 tests pass; no URL in logs. REVIEW.md written. Docker Desktop autostart turned on by the user (AutoStart=true, Run key present).
- Round 1: TASKS.md B1-B4 (completed_at, bounds, counts, country) and F1-F6 done and verified on the live stack (72 tests pass). 8 test chat messages (seq 1-8, all from team tests) removed.
- Final: designer review fixed the hidden selected filter tab on phones (DESIGN.md section 16). Final lead check: 3 services healthy, 72 passed / 2 skipped, 0 secret matches in logs, data intact. Open: a 2026-12-06 brief was made by a Regenerate at 00:06 local time, which makes the 07:00 run skip; a real reboot is not yet observed; nothing committed.
- After: the midnight brief was deleted at the user's request so the 07:00 run writes a fresh one; the refactor was committed and pushed at the user's request.
