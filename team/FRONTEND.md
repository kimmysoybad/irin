# Frontend build notes

Owner: frontend developer. This file records how the web app in `frontend/` was built and checked.

## What was built

A Vite + React SPA with five pages: Today, Chat, Tasks, Status and Settings. It follows `team/DESIGN.md` and `frontend/src/styles/tokens.css`; the tokens were not changed. Navigation is a side rail on desktop and a bottom tab bar under 768px. Light and dark themes follow the system setting. Every page has loading, empty and error states, and all data comes from the API.

The Docker image builds the app in `node:22-alpine` (`npm ci` with the committed `package-lock.json`) and serves it from `nginx:1.27-alpine`. See `frontend/nginx.conf` for the proxy, caching and security headers.

## Skills run

The `/ui` flow, in the frontend developer's part (DESIGN.md had already done the style, palette and fonts step):

1. **taste (design-taste-frontend)**: used for its anti-slop principles only. Its marketing-site kit and finish gate were not run, because they are made for landing pages and conflict with DESIGN.md for an app UI.
2. **impeccable**: audit and polish of the built app.
3. **break-ui**: report only, with worst-case data entered through the real API (long Polish and CJK task titles, long notes, a long calendar label, a failing calendar link). No demo toggle was added.
4. **emil-design-eng**: press, hover, focus and transition details.

## What changed after the audits

- The Today heading now reads "Saturday, 5 December", with a comma.
- "Setup not finished" in the navigation uses the warning colour, not the danger colour.
- "Add notes" in the task form now moves focus into the notes field. Before, typing went into the title.
- The time zone field label is linked to its input.
- The calendar link form focuses the label field when it opens. The label is limited to 60 characters, the API's limit.
- A zero offset shows as "UTC", not "UTC+0".
- In Chat, only new messages animate in. History that is already on screen does not.
- On Today, only a newly written brief fades in.
- Text selection, the text caret and scrollbars use the theme colours.
- The inset bar on the active combobox option was removed.
- Hover styles on the Settings index apply only on devices that can hover.
- The task check button scales to 0.94 when pressed.
- A task's notes preview shows the full notes as a tooltip.

## What held up under worst-case data

- Long task titles and notes wrap without pushing the row menu off screen, at 375px and 320px.
- CJK and Polish text render correctly in the task list, and Polish text in the brief.
- A failing calendar link shows "Couldn't read this calendar" with the reason, and the link never appears in the page or in the API responses.
- The fallback brief shows its "plain version" note and meta when no model is chosen.
- No page scrolls sideways at 320px.

## Fix round 1 (TASKS.md F1 to F6)

Checked on the real `irin` project at http://127.0.0.1:8080, in the light theme, at desktop width and 375px. Test tasks were added and deleted again; no settings were saved.

- **F1, Chat "Try again": works.** With the backend stopped (`docker compose stop backend`), a sent message showed the inline alert and "Not sent · Try again". After `docker compose start backend`, Try again got a reply. After a reload, the saved conversation held the message once. Two fixes came out of this test:
  - When nginx itself answers 502, 503 or 504 (the backend is down), Chat now says "Irin's server is not reachable" instead of "Ollama may not be running", and it no longer reloads the history.
  - If the model fails after tools already ran, the API keeps the saved messages (API.md, `POST /api/chat`, 502). Chat then says "Irin stopped partway" and offers no Try again, because a resend would save the message twice. This path (Ollama down) was checked by reading the code, not live.
  - `nginx.conf` now resolves `backend` through Docker's DNS on each request (`resolver 127.0.0.11`). Before, nginx kept the backend's IP address from its own start-up, so a backend that came back with a new address could stay unreachable until nginx restarted.
- **F2, done date:** done rows show "Done 5 Dec", from `completed_at` in the Settings time zone, with the year when it is not this year (the year case is checked by code only). A reopened task shows no done date.
- **F3, notes:** the notes preview is now its own line under the tags, with a note icon and a hidden "Notes:" label for screen readers. It is one line, muted, with an ellipsis. Task #1's "At 19:30" no longer sits next to the due date.
- **F4, bounds:** the `BOUNDS` copy is gone. The advanced fields take `min`, `max` and `step`, the helper text and the out-of-range message from `bounds` in `GET /api/settings`. For example, 999999 in Context size shows "Use a number between 2048 and 131072." Retyping the saved value no longer counts as an unsaved change.
- **F5, counts:** the Overdue and Due today tabs show "Overdue · 1" and "Due today · 1" from `counts` in `GET /api/tasks`, and hide the count at 0. The counts updated after add, complete, reopen and delete on the page. After a chat turn that changes tasks, the list and its counts are fetched again; this was checked by code, not live.
- **F6, country:** Status shows "Set: Lisbon, Portugal" when there is a country and "Set: Lisbon" when it is `null` or empty, with no stray comma. The live data has no country, so only the second case was seen on the page; the first was checked against the same code in the browser console.

ISSUES entries 14 to 17 are resolved by these changes.

## Known gaps

- The dark theme was checked in the first round and the light theme in fix round 1. Both use only tokens from `tokens.css`.
