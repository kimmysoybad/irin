# Irin design

Owner: senior web designer. Date: 2026-12-05. Tokens live in `frontend/src/styles/tokens.css`, and this file explains how to use them. Behaviour comes from `REQUIREMENTS.md`. If the two ever disagree, the requirements win, and the frontend dev logs the conflict in `team/ISSUES.md`. The frontend dev does not change tokens or the direction without a note in `ISSUES.md`.

---

## 1. Direction: "the morning letter"

Irin should feel like a calm secretary who leaves a short letter on your desk each morning, not like a server console. The app is set on warm paper with dark ink and a single clay accent. **Irin's own words (the brief and its chat replies) are set in a reading serif. Everything you type, and all the controls, are set in a plain sans.** That split is the one memorable idea. You can tell at a glance which words are Irin's, and it carries over to future voice, desktop and mobile apps without a redesign.

Why it fits Irin:
- It is personal and private. There is one user, at home, often first thing in the morning. A quiet, readable page suits that better than a dense dashboard.
- The main content is text: a brief of under 130 words, plus chat replies. A reading serif with a comfortable line length makes it pleasant to read.
- The layout is one calm column, with a side rail on desktop and a bottom tab bar on phones. It works at 360px wide, so the same design can later move into a mobile shell.

What we avoid:
- purple or blue SaaS gradients;
- grids of stat cards ("card soup");
- glassmorphism;
- emoji as icons;
- hover-only controls;
- more than one accent color.

Status pages and settings are plain lists with dividers, not tiles.

## 2. Fonts and how to load them

| Role | Family | Package (self-hosted) | Use |
|---|---|---|---|
| Serif (Irin's voice, headings) | Newsreader (variable: `opsz` 6–72, `wght` 200–800, italic) | `@fontsource-variable/newsreader` | Brief text, Irin's chat replies, page titles, the dateline, the wordmark |
| Sans (UI, the user's voice) | Figtree (variable: `wght` 300–900) | `@fontsource-variable/figtree` | Everything else: nav, buttons, labels, inputs, task titles, user bubbles |
| Mono (data) | JetBrains Mono (variable) | `@fontsource-variable/jetbrains-mono` | Task ids (`#12`), tool arguments and results, coordinates, model names |

All three are SIL OFL fonts, and all are at version 5.3.0 on npm (checked 2026-12-05). Self-hosting means the app works offline on localhost and never calls a font CDN.

**Loading (frontend dev):**
1. Run `npm i @fontsource-variable/newsreader @fontsource-variable/figtree @fontsource-variable/jetbrains-mono`.
2. In `main.jsx`, import the fonts once, before `tokens.css`:
   ```js
   import "@fontsource-variable/newsreader/opsz.css";        // opsz + wght axes
   import "@fontsource-variable/newsreader/opsz-italic.css";
   import "@fontsource-variable/figtree";
   import "@fontsource-variable/jetbrains-mono";
   import "./styles/tokens.css";
   ```
   `opsz.css` and `opsz-italic.css` exist in version 5.3.0 (checked on jsDelivr). They declare weights 200–800, so they carry the optical-size and weight axes together. The plain `import "@fontsource-variable/newsreader"` gives the `wght` axis only. Use it only as a fallback.
3. Family names are already set in the tokens: `"Newsreader Variable"`, `"Figtree Variable"` and `"JetBrains Mono Variable"`, each with system fallbacks. Use `font-family: var(--font-serif)` and the other font tokens. Never type a family name in a component.
4. Set `font-optical-sizing: auto` on serif text, so large titles get the display cut and the brief gets the text cut.
5. Use `font-variant-numeric: tabular-nums` for times, dates, counts and task ids.

**Language coverage:** Newsreader covers Latin, Latin Extended and Vietnamese. Figtree covers Latin and Latin Extended. The language setting is free, so a brief in Cyrillic, Greek, CJK or Arabic falls back to the system fonts in each stack (Georgia/serif and Segoe UI). That is acceptable. Do not add more font packages for it.

## 3. Color

Use the semantic tokens only (`--color-*`). Never use raw hex in components. Light values sit on `:root`. Dark values apply when the OS asks for dark, unless `<html data-theme="light">` is set. `data-theme="dark"` forces dark. `data-theme` is a hook for later apps. **There is no theme picker in Settings.** Each theme sets `color-scheme`, so native date and time inputs, selects and scrollbars follow it.

### 3.1 Light ("paper")

| Token | Hex | Used for |
|---|---|---|
| `--color-bg` | `#F6F1E8` | Page background |
| `--color-surface` | `#FFFCF6` | The letter (brief card), task list, dialogs, inputs |
| `--color-surface-sunken` | `#EDE6DA` | Composer tray, skeletons, tool-chip detail well |
| `--color-user-bubble` | `#ECE4D6` | The user's chat bubble |
| `--color-text` | `#221E19` | Body text, ink |
| `--color-text-muted` | `#5C5348` | Secondary text, helper text |
| `--color-text-subtle` | `#6F6559` | Meta text, timestamps, placeholders |
| `--color-border` | `#E1D8C9` | Decorative dividers only |
| `--color-border-strong` | `#8C8172` | Input, checkbox and select outlines |
| `--color-accent` / `-hover` / `-active` | `#9A4A1F` / `#7F3C18` / `#6A3214` | Primary button, links, active nav text, focus ring |
| `--color-on-accent` | `#FFFFFF` | Text on accent |
| `--color-accent-soft` / `--color-accent-ink` | `#F4E4D6` / `#7A3A16` | Selected nav pill, selected filter tab, tool chip, setup banner |
| `--color-success` / `-soft` / `--color-on-success` | `#2F6B3F` / `#E3EEDF` / `#FFFFFF` | Done, Up, Test ok |
| `--color-warning` / `-soft` | `#8A5300` / `#F7E9CF` | Due today, fallback brief, Not set |
| `--color-danger` / `-hover` / `-soft` / `--color-on-danger` | `#A3173F` / `#86102F` / `#F7E1E6` / `#FFFFFF` | Overdue, Down, errors, Delete |
| `--color-info` / `-soft` | `#2B5C7E` / `#E0EBF2` | "Thinking" and neutral notices |

### 3.2 Dark ("lamp-lit desk")

| Token | Hex |
|---|---|
| `--color-bg` | `#171512` |
| `--color-surface` | `#211E1A` |
| `--color-surface-sunken` | `#110F0D` |
| `--color-user-bubble` | `#2C2822` |
| `--color-text` / `-muted` / `-subtle` | `#EEE7DB` / `#B7AD9F` / `#A0968A` |
| `--color-border` / `-strong` | `#3A342D` / `#7D7366` |
| `--color-accent` / `-hover` / `-active` | `#E59A68` / `#F0B088` / `#F5C2A0` |
| `--color-on-accent` | `#1C0F09` (dark text on the light clay) |
| `--color-accent-soft` / `-ink` | `#3A2618` / `#F3BE98` |
| `--color-success` / `-soft` / `--color-on-success` | `#8FCB9C` / `#1E2E22` / `#0F1A12` |
| `--color-warning` / `-soft` | `#E9B85F` / `#33270F` |
| `--color-danger` / `-hover` / `-soft` / `--color-on-danger` | `#F38BA6` / `#F7A9BC` / `#3D1C25` / `#1F0A10` |
| `--color-info` / `-soft` | `#8EBEDF` / `#18283A` |

In dark mode, filled buttons use **dark text** (`--color-on-accent`, `--color-on-danger`, `--color-on-success`). White text on these fills fails AA (about 2.3:1).

### 3.3 Contrast (WCAG 2.x, computed)

Text needs 4.5:1 and controls need 3:1. Every pair below passes AA.

| Pair | Light | Dark |
|---|---|---|
| text on bg / surface / sunken / user bubble | 14.7 / 16.2 / 13.4 / 13.1 | 14.8 / 13.5 / 15.6 / 11.9 |
| text-muted on bg / surface / user bubble | 6.7 / 7.4 / 6.0 | 8.2 / 7.5 / 6.6 |
| text-subtle on bg / surface / sunken | 5.1 / 5.6 / 4.6 | 6.3 / 5.7 / 6.6 |
| accent on bg / surface (links) | 5.5 / 6.1 | 7.9 / 7.2 |
| on-accent on accent / accent-hover | 6.2 / 8.2 | 8.2 / 10.1 |
| accent-ink on accent-soft | 6.9 | 8.6 |
| on-danger on danger | 7.6 | 8.1 |
| on-success on success | 6.4 | 9.5 |
| danger on danger-soft | 6.1 | 6.5 |
| warning on warning-soft | 5.3 | 8.0 |
| success on success-soft | 5.3 | 7.6 |
| info on info-soft | 5.9 | 7.5 |
| border-strong on bg / surface (control outline, 3:1) | 3.4 / 3.7 | 3.9 / 3.6 |
| focus ring on bg / surface (3:1) | 5.5 / 6.0 | 7.9 / 7.2 |

**Color is never the only signal.** Overdue, Down, Not set, errors and Done always carry an icon and a word. The clay accent (hue about 21°) and the crimson danger (hue about 343°) are kept apart on purpose. Even so, a destructive button is outlined everywhere except inside the confirm dialog, so a Delete button never looks like a primary action.

## 4. Typography

The base is 16px. Inputs are never smaller than 16px, which stops the iOS zoom on focus.

| Token | Size | Font, weight, leading | Use |
|---|---|---|---|
| `--text-display` | clamp 32–48px | serif 500, `--leading-tight`, `--tracking-tight` | Today's dateline ("Saturday, 5 December") |
| `--text-2xl` | 32px | serif 500, tight | Page title on desktop |
| `--text-xl` | 24px | serif 500, tight | Page title on phone, dialog title |
| `--text-lg` | 20px | serif 400, `--leading-relaxed` | Brief text on desktop; serif section titles in Settings (500) |
| `--text-md` | 18px | serif 400, relaxed (Irin) or sans 400, normal (user) | Brief text on phone, chat messages |
| `--text-base` | 16px | sans 400/500, `--leading-normal` | Body, inputs, buttons, task titles (500) |
| `--text-sm` | 14px | sans 400/500, normal | Labels (500), helper text, meta, tags |
| `--text-xs` | 13px | sans 500 or mono 400 | Timestamps, tab-bar labels, chip meta, eyebrow labels (uppercase, `--tracking-wide`) |

Other rules:
- Line length: brief text and chat messages are at most `--measure` (62ch) wide.
- Headings use `text-wrap: balance`, and body text uses `text-wrap: pretty`.
- Weights used are 400, 500 and 600 only. Never use bold serif for body text.
- Italic serif is used only for Irin's small asides, such as "This is the plain version…".

## 5. Spacing, radius, elevation, layout

- **Spacing:** use the 4px scale `--space-1` to `--space-16`.
  - Inside controls: `--space-3`/`--space-4`.
  - Between related items: `--space-2`/`--space-3`.
  - Between sections: `--space-8` on phone, `--space-12` on desktop.
  - Page side padding: `--space-4` on phone, `--space-8` on desktop.
- **Radius:**
  - `--radius-sm` (8px): inputs, buttons, chips;
  - `--radius-md` (12px): the letter, lists, toasts;
  - `--radius-lg` (20px): dialogs, chat bubbles;
  - `--radius-pill`: filter tabs, nav pill, toggles, status dots.
- **Elevation is low and warm.**
  - `--shadow-1` is for the letter and the task list.
  - `--shadow-2` is for menus, the city results list and toasts.
  - `--shadow-3` is for dialogs.
  - In dark mode, rely on surface steps and `--color-border` more than on shadow.
- **Sizing:**
  - `--control-height` (44px) is the default for buttons, inputs and selects.
  - `--touch-target` (44px) is the minimum hit area for anything clickable, including icon buttons, checkboxes and filter tabs.
- **Breakpoints:**
  - phone: under 768px;
  - tablet and desktop: 768px and up;
  - wide: 1200px and up, where the content column simply centers.
  - Design from 360px up. No horizontal scroll at any width, except the filter-tab row on phone, which scrolls by design.
- **Content width:**
  - `--content-max` (720px) for Today, Chat, Status and Settings;
  - `--content-max-wide` (880px) for Tasks.

## 6. Motion

Motion confirms an action or shows where something went. It never decorates. Animate only `transform` and `opacity`. Never animate `width`, `height`, `top` or `left`.

| Token | Value | Use |
|---|---|---|
| `--duration-instant` | 80ms | Press feedback (`scale(0.98)` on buttons) |
| `--duration-fast` | 140ms | Hover and color changes, toggle knob, checkbox fill |
| `--duration-base` | 200ms | Menus, tool-chip expand, toast enter, new chat message enter |
| `--duration-slow` | 280ms | Dialog enter, route content fade |
| `--duration-exit` | 120ms | Anything leaving. Exits are faster than entrances |
| `--ease-out` | `cubic-bezier(0.22, 1, 0.36, 1)` | Entering and expanding |
| `--ease-in` | `cubic-bezier(0.55, 0, 1, 0.45)` | Leaving |
| `--ease-in-out` | `cubic-bezier(0.65, 0, 0.35, 1)` | Moving on screen |
| `--pulse-duration` | 1600ms | Skeleton pulse, "thinking" dots |

Specific motions:
- **Route change:** the content fades in (opacity 0 to 1, `--duration-slow`). It does not slide. The nav does not move.
- **New chat message:** opacity 0 to 1 with `translateY(4px)` to 0, `--duration-base`, `--ease-out`.
- **Dialog:** the scrim fades in. The panel goes from opacity 0 and `scale(0.98)` to opacity 1 and scale 1, `--duration-slow`. It closes in `--duration-exit`.
- **Toast:** enters with `translateY(8px)` and fade. It leaves with a fade only.
- **Task completed:** the checkbox fills (`--duration-fast`), and the row shows its done state. When the current filter hides done tasks, the row fades out after 600ms. The gap closes without animation; a FLIP animation is optional and uses transform only. An Undo toast appears.
- **Skeleton:** pulses opacity between 0.55 and 1. It never uses a moving gradient.

**Reduced motion** (`prefers-reduced-motion: reduce`):
- The tokens already set every duration to 0ms.
- Components must also:
  - turn off loops (skeleton pulse and thinking dots become static, and the "Irin is thinking…" text carries the meaning);
  - drop all `translate` and `scale`;
  - use plain opacity or no transition.
- Scrolling to a new chat message uses `behavior: "auto"`, not `"smooth"`.

## 7. Navigation

There are five destinations, always reachable: **Today, Chat, Tasks, Status, Settings**. Use Lucide icons (`lucide-react`, from npm): `Sun`, `MessageCircle`, `ListChecks`, `Activity` and `SlidersHorizontal`.

**Desktop and tablet (768px and up): side rail**, `--rail-width` (232px), fixed on the left, `--color-bg` with a right `--color-border`.
- At the top is the wordmark "Irin" (serif 600, `--text-xl`). It is not a link to an external site; it links to Today.
- Then come the 5 items. Each has a 20px icon and a label (sans 500, `--text-base`) and is 44px tall.
  - The active item has an `--color-accent-soft` pill background, `--color-accent-ink` text, and `aria-current="page"`.
  - On hover, the item gets an `--color-surface-sunken` background.
- At the foot is a quiet health line: a status dot plus "All good" or "Ollama is down", linking to Status. It is hidden while health is loading.

**Phone (under 768px): bottom tab bar**, `--tabbar-height` (64px) plus `env(safe-area-inset-bottom)`.
- It has a `--color-surface` background and a top `--color-border`.
- It holds 5 equal items: a 22px icon over a label (`--text-xs`, 500).
- The active item has accent-ink text and a small accent-soft pill behind the icon.
- Labels are always visible, never icon-only.
- A **top app bar** (56px, not sticky on Today, sticky on Chat and Tasks) shows the page title (serif, `--text-xl`) and at most two page actions as icon buttons with text tooltips and `aria-label`: Chat has "Reset chat", and Tasks has "Add task".

The nav is a `<nav aria-label="Main">`. Each page has an `<h1>`, which is the page title. Deep links work (`/`, `/chat`, `/tasks`, `/status`, `/settings`, plus `#calendars` and the other anchors on Settings). The browser Back button behaves normally. Add `viewport-fit=cover` to the viewport meta and pad the layout with `env(safe-area-inset-*)`.

## 8. Page layouts

### 8.1 Today (`/`)

**Desktop, in one centered column (720px):**
1. Finish-setup banner, when it applies (section 9.19).
2. Eyebrow: "TODAY", in `--text-xs`, uppercase, subtle.
3. Dateline: the brief's date, written out ("Saturday, 5 December"), in `--text-display` serif.
4. **The letter** (brief card, section 9.9), which holds the brief text.
5. Below the letter, two quiet text links: "Ask Irin →" (Chat) and "See your tasks →" (Tasks). Do not use cards or counts.

**Phone:** the same order, full width, with `--space-4` side padding. The letter loses its shadow and keeps its border. Regenerate moves into the letter's footer as a full-width secondary button.

**States:**
- **Loading:** a skeleton shows the dateline bar and 5 text lines.
- **No brief yet:** the letter shows the empty state.
- **Fallback:** a warning note sits above the text.
- **Regenerating:** the pending state (section 9.9).
- **API down:** an inline error in the letter with "Try again", and a link to Status.

### 8.2 Chat (`/chat`)

**Layout:** a full-height column (720px max) with three parts:
- a header with the h1 "Chat" and a "Reset chat" ghost button with an icon;
- the scrolling message list (`role="log"`);
- the composer, pinned to the bottom.

On phone, the composer sits above the tab bar. When the keyboard opens, the tab bar is hidden: use `interactive-widget=resizes-content` in the viewport meta, or a `visualViewport` check. The composer stays visible above the keyboard.

**Message list:**
- It starts scrolled to the newest message.
- A "Show earlier messages" button sits at the top when there are more pages. After loading, the scroll position stays where it was.
- When the user has scrolled up and a reply arrives, do not jump. Show a "New reply ↓" pill above the composer instead.

**Message layout:**
- Irin's messages are left-aligned with no bubble fill. They carry a small "Irin" label with the time (`--text-xs`, subtle), then the tool chips in order, then the reply text in serif `--text-md`.
- The user's messages are right-aligned bubbles (section 9.10).
- Line breaks in replies are kept (`white-space: pre-wrap`). Replies are plain text; never render HTML from the model.

**Empty chat:**
- A centered serif line: "Ask me to add a task, plan your day, or check what's due."
- Below it, three suggestion chips: "What's due today?", "Add a task for tomorrow", "What's overdue?". Clicking a chip fills the composer and focuses it; it does not send.

**Pending:**
- An Irin row shows the thinking indicator (section 9.18).
- Send is disabled. The textarea stays editable, so the user can type the next message.
- After 15s, the indicator adds: "Still working. Replies that change tasks can take a minute."
- There is no timeout message.

**Error:**
- An inline alert row on Irin's side (danger-soft, `role="alert"`) reads: "I couldn't reply. Ollama may not be running." It has the actions [Try again] and [Check Status].
- The user's message stays in the list, and the chat stays usable.

### 8.3 Tasks (`/tasks`)

**Desktop (880px column):**
1. A header with the h1 "Tasks" and an "Add task" primary button.
2. The add form, which opens in place under the header when "Add task" is pressed.
3. The filter tabs: Open · Due today · Overdue · Done · All. Open is the default.
4. The task list: one `--color-surface` sheet with `--radius-md` and rows separated by `--color-border`. These are rows, not cards.

**Phone:**
- "Add task" becomes an icon button labelled "Add task" in the top bar.
- The add form opens full width at the top of the list.
- Filter tabs become a single horizontally scrolling row, with 44px-tall pills and scroll-snap.

**Filter tab labels and counts:** show a count only for Overdue and Due today, only when the API returns one, and only when it is above 0, for example "Overdue 2". Do not compute counts from the list on screen.

**Empty states, per filter:**
- Open: "Nothing open. Enjoy the quiet."
- Due today: "Nothing due today."
- Overdue: "Nothing overdue. Nice."
- Done: "No finished tasks yet."
- All: "No tasks yet. Add one here, or ask Irin in Chat."

**List limit:** the list shows up to 50 tasks (the `TaskStore.list` default). When exactly 50 come back, show a quiet note under the list: "Showing the first 50."

The list refreshes after any change made in Chat (F3), with no flash: keep the old rows until the new ones arrive.

### 8.4 Status (`/status`)

**Layout:** a single column.
1. The h1 "Status", with "Checked at 09:14" (subtle) and a "Check again" secondary button.
2. The finish-setup banner, when it applies.
3. One sheet of rows. Each row has the service name, a status indicator (word plus dot or icon) and a detail line:
   - **MongoDB:** "Up" or "Down". Detail when down: "Irin can't save or load anything until it's back."
   - **Ollama:** "Up" or "Down". Detail when down: "Start Ollama on this PC."
   - **Model:** the model name in mono, and "Ready" or "Not pulled". If no model is chosen: "Not set", with a link to "Choose a model in Settings".
   - **Calendar:** "Set: 2 calendars" or "Not set", with a link to Settings → Calendars. Never show any part of a URL.
   - **Weather:** "Set: Berlin, Germany" (place name only, never coordinates) or "Not set".
   - **Morning brief:** "Every day at 07:00, Europe/Berlin".

**Phone:** the same layout. The status word wraps under the name when the row is narrow.

The page always renders. If a check fails, that row says "Down" instead of breaking the page. While loading, rows show "Checking…" with a neutral dot.

### 8.5 Settings (`/settings`)

**Layout:**
- Desktop: a single 720px column, with an in-page index on the left inside the main area at 1200px and up. The index is a sticky list of anchor links.
- Phone: the sections are stacked, with no index.

**Sections, in order:**
1. **About you** (`#about`): name (text input), language (9.23).
2. **Time** (`#time`): time zone, brief time.
3. **Weather location** (`#location`): city search, the selected place, and "Use the time zone of this place".
4. **Calendars** (`#calendars`): the list of secret fields, and "Add calendar".
5. **Model** (`#model`): the model picker.
6. **Advanced** (`#advanced`): temperature, context size, history length. This section starts collapsed (`<details>`) unless a value differs from its default.
7. **Reset everything** (`#reset`): one outlined danger button.

**Save model: each section saves on its own.**
- Sections 1, 2, 3, 5 and 6 each end with a "Save" primary button. It is disabled until something in that section changes. The section shows "Unsaved changes" (warning text with a dot) while it has edits.
- On success, the button shows "Saved" with a check for 2 seconds, and a toast says "Time settings saved".
- Leaving the page with unsaved changes asks "Leave without saving?" with the native `beforeunload` prompt and the router's blocker.
- **Calendars are different.** Add, Replace and Remove act immediately on each calendar, because the link is write-only and there is nothing to hold in a draft.
- **Per-field "Reset to default":** a small text button to the right of each field's label. It shows only when the value differs from the default. It puts the default into the field, marks the section as changed, and still needs Save. Its accessible name includes the field, for example "Reset brief time to default (07:00)".
- **Reset everything:** a confirm dialog that lists exactly what will be reset. Then it applies immediately.
- **Errors:** inline, under the field, with `aria-invalid="true"` and `aria-describedby`. An error clears as soon as the value becomes valid. If Save fails on the server, an alert at the top of the section shows the server's message, and focus moves to the first invalid field.

## 9. Components and states

Every interactive component has these states:
- **default**;
- **hover**, on pointer devices only, inside `@media (hover: hover)`;
- **focus-visible**: `box-shadow: var(--focus-ring)`, or `outline: 2px solid var(--color-focus); outline-offset: 2px`. Never remove it, and never show it on mouse click;
- **active (pressed)**: `scale(0.98)` for `--duration-instant`, plus the darker active color;
- **disabled**: 0.5 opacity, `cursor: not-allowed`, and no hover. Use `aria-disabled` when the control must stay focusable to explain why;
- **loading**: the label stays, an inline spinner is added, the control is not clickable, and `aria-busy="true"`.

The sections below list only what differs for each component.

### 9.1 Nav item
See section 7.
- Hover: `--color-surface-sunken` background.
- Active page: accent-soft pill, accent-ink text, `aria-current="page"`.
- Focus: ring inside the rail; on phone tabs the ring is inset.

### 9.2 Buttons

| Variant | Default | Hover | Active |
|---|---|---|---|
| Primary | accent fill, on-accent text | accent-hover | accent-active |
| Secondary | surface fill, 1px border-strong, text color | sunken fill | sunken fill, darker border |
| Ghost | no fill, text-muted | sunken fill, text color | — |
| Danger (only inside the confirm dialog) | danger fill, on-danger text | danger-hover | — |
| Danger outline (everywhere else) | 1px danger border, danger text | danger-soft fill | — |
| Icon button | 44×44 hit area, 20px icon, ghost style | ghost hover | — |

- Buttons are 44px tall, with `--radius-sm`, sans 500 `--text-base`, and `--space-4` horizontal padding. An icon plus text has an 8px gap.
- An icon button always has an `aria-label` and a tooltip on hover and focus.
- Loading: a spinner replaces the leading icon, and the label changes to the "-ing" form: "Saving…", "Writing…", "Testing…". The width stays fixed.

### 9.3 Text input and textarea
- Default: 44px tall (a textarea starts at 3 lines), surface fill, 1px border-strong, `--radius-sm`, sans 16px.
- The placeholder uses text-subtle. A placeholder is never the label.
- Hover: the border turns to text-muted.
- Focus-visible: the focus ring, and the border turns to accent.
- Disabled: sunken fill, text-subtle.
- Error: a 1px danger border plus an alert-circle icon and the message under the field (danger, `--text-sm`), with `aria-invalid` set.
- Read-only: no border, sunken fill.
- Each field has a visible `<label>` above it (sans 500 `--text-sm`). Optional helper text goes under the label (text-muted, `--text-sm`). The order is label, then helper, then field, then error.

### 9.4 Select
- Use a native `<select>`, styled like the input, with a custom chevron (`ChevronDown`, 16px) and `appearance: none`.
- Loading: disabled, with the placeholder option "Loading…".
- Empty: disabled, with the reason shown as helper text (see the model picker in 9.20).
- Error: the same as the input error state (danger border, icon and message).

### 9.5 Time and date fields
- Use native `<input type="time">` (brief time, `step="60"`) and `<input type="date">` (task due date), styled like the input. `color-scheme` makes the picker follow the theme.
- A due date can be cleared with a "Clear" ghost button inside the field row. Its label is "Clear due date". Do not rely on the browser's own clear control.
- Time zone uses the **combobox** pattern from 9.17. The options come from `Intl.supportedValuesOf("timeZone")`, so there are 400 or more. Some browsers leave `UTC` out of that list. Add it at the top when it is missing, because it is the default. Each option shows its current offset, for example "Europe/Berlin (UTC+1)". Typing filters by name or city.

### 9.6 Toggle (switch) and checkbox
- **Switch:** `role="switch"` with `aria-checked`. The track is 44×24 inside a 44px-tall hit row, `--radius-pill`. Off: border-strong outline, sunken track. On: accent track, with an on-accent knob. The knob slides with `--duration-fast`. The text label sits to the left and is clickable. It is used for "Use the time zone of this place".
- **Checkbox:** a native checkbox, restyled, with a 20px box and a 44px hit area.

### 9.7 Filter tabs (Tasks)
- Use `role="tablist"` with a `role="tab"` on each button, controlling one `role="tabpanel"` list. Arrow keys move between tabs, Home and End jump to the ends, and Enter or Space selects.
- Each tab is a 44px pill with `--radius-pill`.
  - Default: text-muted on transparent.
  - Hover: sunken background.
  - Selected: accent-soft background, accent-ink text, 600 weight, `aria-selected="true"`.
  - Focus-visible: the ring.
- Counts appear as `· 2` in the same color, also read out ("Overdue, 2 tasks").
- While the list for a tab is loading, the tab is selected immediately and the list shows a skeleton.

### 9.8 Task row
**Layout**, left to right:
- a **round check button**: 24px circle in a 44px hit area;
  - open: 1.5px border-strong ring, which fills with accent-soft on hover;
  - done: success fill with a check icon;
  - its label is "Complete task #5: Buy milk" or "Reopen task #5";
- the **content**:
  - title: sans 500 `--text-base`, wraps fully and is never truncated;
  - meta line, `--text-sm`, with 8px gaps:
    - `#5` in mono, subtle;
    - the due tag;
    - the priority tag;
    - a notes preview: one line, text-muted, ellipsis. The full text shows in edit;
- a **More** icon button (`MoreHorizontal`, label "More actions for task #5"). It opens a menu with Edit, Complete or Reopen, and Delete. Delete is in danger text, last, after a divider.

**Tags** are 24px tall, `--radius-xs`, `--text-xs` 500, with an icon:
- Overdue: `AlertCircle`, danger on danger-soft, "Overdue · 2 Dec".
- Due today: `Clock`, warning on warning-soft, "Today".
- Future due: `Calendar`, text-muted with no fill, "Fri 11 Dec", or "11 Dec 2027" when it is not this year.
- High priority: `ArrowUp`, accent-ink on accent-soft, "High".
- Normal priority: `Minus`, text-subtle with no fill, "Normal".
- Low priority: `ArrowDown`, text-subtle with no fill, "Low".

Every task shows its priority (F4). High is the only filled priority tag, so it stands out.

**States:**
- **Hover:** row background turns to sunken.
- **Focus-within:** the row gets a subtle sunken background. Each control has its own ring.
- **Done:** the title is text-muted, without strikethrough (it hurts reading). The meta line shows "Done 4 Dec".
- **Pending:** while complete, reopen, save or delete is in flight, the check button shows a spinner and the row has `aria-busy`.
- **Error:** an inline danger line under the row carries the `TaskError` message and a "Try again" link.

**Edit:** the row expands in place into the task form (9.22). The title gets focus. There are Save and Cancel buttons, and Escape cancels. On save, focus returns to the row's More button.

**Delete:** opens the confirm dialog (9.13). After it is confirmed, the row fades out, a toast says "Task #5 deleted", and focus moves to the next row's check button, or to the filter tabs if the list is now empty.

### 9.9 Brief card ("the letter")
**Look:** a `--color-surface` sheet with `--radius-md`, `--shadow-1` and a 1px border. Padding is `--space-8` on desktop and `--space-5` on phone. The brief text is serif `--text-lg` (`--text-md` on phone), `--leading-relaxed`, at most 62ch wide.

**Footer:** separated by a border.
- Left: meta in `--text-sm`, subtle. Examples: "Written at 07:00 with qwen3:4b-instruct", or "Written at 07:00 (plain version)".
- Right: a **Regenerate** secondary button with a `RefreshCw` icon.

**States:**
- **Loading:** a skeleton of 5 text lines.
- **Empty (no brief yet):** "No brief yet for today." in serif, then "I can write it now. It takes up to a minute.", then the primary button "Write today's brief".
- **Fallback (`source: fallback`):** a warning note above the text, with an `Info` icon and italic serif: "This is the plain version. The model wasn't reachable when it was written." It includes a "Regenerate" link.
- **Pending (regenerate running, up to about 60s):**
  - The button shows "Writing…" with a spinner and is disabled.
  - The old text stays, dimmed to 0.55 opacity with `aria-busy="true"`.
  - An info line above it reads "Writing a fresh brief. This can take up to a minute." It is announced politely, once.
  - There is no timeout copy.
  - When the new text arrives, it fades in.
- **Error:** a danger note in place of the info line: "Couldn't write a new brief. Your previous one is still here." It has [Try again] and [Check Status]. The old text stays at full opacity.

### 9.10 Chat messages
- **User bubble:**
  - right-aligned, max 80% width (85% on phone);
  - `--color-user-bubble` fill, `--radius-lg` with a 6px bottom-right corner;
  - sans `--text-md`, text color, padding `--space-3` `--space-4`;
  - time below it, `--text-xs` subtle.
  - Failed send: a danger `AlertCircle` plus "Not sent · Try again" under the bubble.
- **Irin message:**
  - no bubble, left-aligned, max 62ch;
  - the "Irin" label (sans 600 `--text-xs`, uppercase, accent-ink) plus the time;
  - then the tool chips, stacked with an 8px gap;
  - then the reply in serif `--text-md`.
- Long words and URLs wrap (`overflow-wrap: anywhere`).
- The time is shown on every message in `--text-xs`. Consecutive messages from the same side within 2 minutes hide the repeated label.

### 9.11 Tool-action chip
- **Collapsed:** an inline-flex button, 32px tall inside a 44px hit row, `--radius-sm`, with an accent-soft background and accent-ink text in `--text-sm` 500.
  - Icon per tool: `Plus` for add_task, `List` for list_tasks, `Check` for complete_task, `Pencil` for update_task, and `Wrench` for an unknown tool.
  - Then a plain summary built from the tool name and its result:
    - "Added task #5";
    - "Listed 3 tasks";
    - "Completed task #2";
    - "Updated task #4".
  - These come from the result JSON in `irin/tools.py`. Each task object has `task_id`, `title`, `due`, `priority`, `status` and `notes`.

    | Tool | Result | Summary |
    |---|---|---|
    | `add_task` | `{"added": task}` | "Added task #" + `added.task_id` |
    | `list_tasks` | `{"tasks": [...]}` | "Listed N tasks", or "No tasks found" when the list is empty |
    | `complete_task` | `{"completed": task}` | "Completed task #" + `completed.task_id` |
    | `update_task` | `{"updated": task}` | "Updated task #" + `updated.task_id` |
    | any tool | `{"error": "..."}` | error variant, below |

  - If the summary can't be built, show "Ran update_task".
  - It ends with a `ChevronDown` icon.
- **Error result** (the result JSON has `error`): danger on danger-soft, with an `AlertCircle` icon: "Couldn't update task #9".
- **Expanded** (`aria-expanded="true"`, with the chevron rotated 180°): a sunken panel below the chip with three labelled blocks:
  - "Tool" (the name, in mono);
  - "Arguments" (pretty-printed JSON, mono `--text-xs`);
  - "Result" (pretty-printed JSON).
  - The text is `white-space: pre-wrap` and `overflow-wrap: anywhere`, the panel is at most 240px tall with its own scroll, and it has `tabindex="0"` so keyboard users can scroll it.
  - It expands with opacity plus `translateY(-4px)`, `--duration-base`.
- **Hover:** the chip background darkens slightly (mix with accent at 8%).

### 9.12 Status indicator
- A dot (8px circle) or a 16px icon, plus a word. Never the dot alone.
  - Up: success dot, "Up".
  - Down: danger `XCircle`, "Down".
  - Not set: warning hollow dot (1.5px ring), "Not set".
  - Checking: subtle hollow dot, "Checking…".
  - Ready and Not pulled (the model row): success "Ready" or warning "Not pulled".
- The word is sans 500 `--text-sm` in the same status color. The whole row is announced as "Ollama: Down. Start Ollama on this PC."

### 9.13 Confirm dialog
- Use a native `<dialog>` opened with `showModal()`, with `aria-labelledby` (the title) and `aria-describedby` (the body).
- The scrim is `--color-overlay`. The panel is surface, `--radius-lg`, `--shadow-3`, at most 420px wide, with `--space-6` padding.
- Contents: title (serif `--text-xl`), body (`--text-base`, text-muted), then the actions, right-aligned: [Cancel] secondary, then [Delete] danger fill.
- **Focus:** it starts on **Cancel**. Tab is trapped inside. Escape and a click on the scrim cancel. On close, focus returns to the control that opened it.
- **Loading:** the confirm button shows "Deleting…" and both buttons are disabled.
- **Error:** an inline danger line above the actions, and the dialog stays open.
- **Phone:** the panel docks to the bottom, full width, with a top radius of `--radius-lg` and safe-area padding. The buttons are stacked full width: the destructive one on top, Cancel below.
- **Uses:**
  - Delete a task: "Delete task #5?" / "Buy milk will be removed for good. This can't be undone." / [Delete task].
  - Reset chat: "Clear the conversation?" / "This deletes every saved message. Your tasks stay as they are." / [Clear conversation].
  - Remove a calendar: "Remove Work calendar?" / "Irin will stop reading it. You'd need the secret link to add it again." / [Remove].
  - Reset everything: "Reset all settings?" / a list of what changes / [Reset everything].

### 9.14 Toast
- Toasts are for **success confirmations only**, optionally with one action such as Undo. Errors are never toast-only. They stay inline or in an alert until fixed or dismissed.
- **Position:**
  - desktop: bottom-right, `--space-6` from the edges;
  - phone: bottom-center, above the tab bar and safe area.
- **Look:** a surface panel with `--radius-md` and `--shadow-2`. It has a success `CheckCircle2` icon, the text (`--text-sm`), an optional action as an accent text button, and a close icon button.
- **Behavior:**
  - It lives in a region with `role="status"` and `aria-live="polite"`.
  - It stays 5s, or 8s when it has an action.
  - The timer pauses on hover and focus.
  - At most 2 toasts show at once; older ones leave.
- **Examples:**
  - "Task #5 done." [Undo]
  - "Task #5 deleted."
  - "Time settings saved."
  - "Calendar saved."

### 9.15 Settings section
- `<section aria-labelledby>`, with a serif `--text-lg` 500 heading and an optional one-line description (text-muted).
- The fields are stacked with `--space-5` between them, and the footer row holds "Unsaved changes" on the left and Save on the right.
- Sections are separated by a `--color-border` rule and `--space-12`. They are not cards.
- **States:**
  - Clean: Save is disabled.
  - Dirty: the "Unsaved changes" note shows and Save is enabled.
  - Saving: Save shows "Saving…" and the fields are read-only.
  - Saved: "Saved" with a `Check` icon for 2s, plus a toast.
  - Error: a section alert plus field errors.
  - Loading: a skeleton for each field (label bar plus field box).

### 9.16 Secret field (calendar link, write-only)
**Each saved calendar is a row:**
- a `CalendarDays` icon;
- the label, in sans 500. If there is none, use "Calendar 1", "Calendar 2" and so on;
- the host kind under it, text-muted `--text-sm`, for example "Google Calendar" or "Other calendar";
- a "Set" tag with a success `Check` icon;
- the actions on the right: **Test**, **Replace** and **Remove** (danger outline).
  - On phone, these drop to a second row as three equal-width buttons.

**The URL is never shown, never put back into an input, and never logged to the console.**

**Add or Replace form**, inline under the row or at the end of the list:
- "Label (optional)": a text input.
- "Secret iCal link":
  - `type="url"`, `autocomplete="off"`, `spellcheck="false"`, `autocapitalize="off"`;
  - helper text: "Paste the secret address in iCal format. After saving, it is hidden for good.";
  - Replace starts with an empty field, never the old link.
- Actions: [Test link] secondary, [Save] primary, [Cancel] ghost.
- On save, the input is cleared from React state, and the toast says "Calendar saved".

**Test result:** an inline line under the row or form with `aria-live="polite"`:
- testing: "Testing…" with a spinner;
- ok: a success `CheckCircle2` with "Works. 3 events today.";
- error: a danger `AlertCircle` with "Couldn't read this calendar." plus the server's short reason. Never echo the link.

**Empty list:** "No calendars yet. Add the secret iCal link of any calendar you want in your brief." with an [Add calendar] secondary button.

**Remove:** opens the confirm dialog (9.13).

### 9.17 City search (combobox with results list)
- This uses the ARIA 1.2 combobox pattern: an input with `role="combobox"`, `aria-expanded`, `aria-controls` pointing to a `role="listbox"`, and `aria-activedescendant`.
- The label is "City", with the helper text "Only the name you type is sent to Open-Meteo to find the place."
- **Search behavior:**
  - The search starts after 2 or more characters, with a 300ms debounce.
  - Arrow Up and Down move through the results, Enter picks one, Escape closes the list, and Tab leaves the field.
- **Results panel:** surface, `--shadow-2`, `--radius-md`, at most 320px tall with its own scroll. Each result is 44px or taller and shows:
  - the place name in 500;
  - the region and country in text-muted;
  - the time zone in subtle `--text-xs`, on the right on desktop and below on phone.
  - Hover and active-descendant rows get a sunken background.
- **Panel states:**
  - loading: the row "Searching…";
  - no results: "No places found for 'Xyzabad'. Check the spelling.";
  - error: "City search isn't working right now. Check your internet connection and try again." It is a danger line, with a retry button.
- **Selected:**
  - The field is replaced by a summary: place, region and country in 500, and below it the coordinates in mono subtle ("52.52, 13.41"). This is the only place in the app where coordinates appear.
  - There is a [Change] ghost button.
  - Under it is the switch "Use the time zone of this place (Europe/Berlin)".
- Changing the place marks the Location section as changed, and it needs Save.
- **No location set:** an empty field with the helper text, plus a warning "Not set" tag next to the heading.

### 9.18 Skeleton and loading
- **Skeleton blocks:** `--color-surface-sunken`, `--radius-xs`. Text lines are 12px tall, with the last line at 60% width. They pulse as described in section 6. The container has `aria-busy="true"`, and a visually hidden "Loading" message is announced.
- **Delay:** show a skeleton only after 300ms, so fast loads don't flash. Once shown, keep it at least 300ms.
- **Inline spinner:** a 16px `Loader2`, rotating at 800ms per turn. It is static under reduced motion.
- **Thinking indicator (chat):** three 6px dots in text-subtle, pulsing in sequence (`--pulse-duration`), plus the text "Irin is thinking…" (`--text-sm`, text-muted). The text is always present, so it still makes sense with motion off.

### 9.19 "Finish setup" banner
- It appears when any of model, time zone or location is missing. It shows on **Today** and **Status**. It cannot be dismissed; it goes away once setup is complete.
- **Look:** accent-soft background, `--radius-md`, `--space-4`/`--space-5` padding, and a `Compass` icon in accent-ink.
  - Title: "Finish setting up Irin", in sans 600.
  - Body: lists only what is missing, for example "Still needed: a model, your time zone and a location for the weather."
  - Action: [Open Settings], a primary button. It deep-links to the first missing section (`/settings#model`, `#time` or `#location`).
- **Phone:** the button goes full width under the text.
- It is a `<section aria-labelledby>`, not an alert, so it is not announced on every visit.

### 9.20 Model picker
- A native select listing the models pulled in Ollama (the name in mono inside the option text is fine).
- Loading: "Loading models…".
- **Empty:** the select is disabled, with the helper text "No models found. Ollama may not be running, or no model is pulled yet." and a link to Status.
- The saved model is missing from Ollama: a warning line, "qwen3:4b-instruct isn't pulled in Ollama. Pick another or pull it."
- Helper text (always shown): "The model must support tool calling."

### 9.21 Advanced number fields
- Temperature, context size and history length.
- Each is an `<input type="number">` with `inputmode="decimal"` or `inputmode="numeric"`, plus `min`, `max` and `step` from the API's bounds.
- Helper text shows the bounds and the default, for example "Between 0 and 2. Default 0.7."
- Out of range: "Use a number between 2048 and 32768." Use the bounds from the API, never hardcode them in copy.

### 9.22 Task form (Add and Edit)
- **Container:** a surface panel with `--radius-md` and a 1px border. Padding is `--space-5`. On phone it is full width.
- **Fields, in order:**
  1. **Title** (required). Text input, placeholder "What needs doing?". Pressing Enter here submits the form.
  2. **Due date** (optional). Date field (9.5) with a "Clear" button. Quick buttons "Today" and "Tomorrow" sit next to it as small secondary buttons.
  3. **Priority.** A segmented radio group: `role="radiogroup"` with three 44px options, Low · Normal · High. Normal is the default. The selected option has an accent-soft background and accent-ink text. Arrow keys move the choice.
  4. **Notes** (optional). Hidden behind an "Add notes" ghost button, which reveals a 3-line textarea. In Edit, the notes field is open when notes exist.
- **Actions:** Add: [Add task] primary and [Cancel] ghost. Edit: [Save] primary and [Cancel] ghost. Escape cancels.
- **Validation:** an empty title shows "Give the task a title." under the field, on submit. It clears as soon as text is typed.
- **Saving:** the primary button shows "Adding…" or "Saving…" with a spinner, and the fields are read-only.
- **Server error:** the `TaskError` message shows in a danger line above the actions, and the form keeps the values.
- **After Add:** the form clears and stays open, focus returns to Title, and a toast says "Added task #12". Cancel closes the form and returns focus to the "Add task" button.

### 9.23 Language field
- A text input with a `<datalist>` of common languages (English, German, French, Spanish, Italian, Dutch, Portuguese, Polish, Czech, Ukrainian, Russian, Japanese, Chinese, Korean). The value is free text, because the backend stores a string.
- Helper text: "Irin writes the brief and replies in this language."
- Empty value error: "Enter a language, for example English."

### 9.24 State matrix

✓ means the state has a defined look (in 9.1–9.23 or in the shared baseline at the top of section 9). "—" means the state does not apply.

| Component | Default | Hover | Focus-visible | Active | Disabled | Loading | Empty | Error |
|---|---|---|---|---|---|---|---|---|
| Nav item | ✓ | ✓ | ✓ | ✓ current page | — | health line hidden | — | health line says what is down |
| Button (all variants) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ spinner + "-ing" label | — | — |
| Text input / textarea | ✓ | ✓ | ✓ | — | ✓ | — | placeholder | ✓ |
| Select | ✓ | ✓ | ✓ | — | ✓ | ✓ "Loading…" | ✓ reason as helper | ✓ |
| Time / date field | ✓ | ✓ | ✓ | — | ✓ | — | ✓ Clear | ✓ |
| Time zone combobox | ✓ | ✓ | ✓ | ✓ active option | ✓ | — | ✓ "No matching time zone" | ✓ |
| Switch / checkbox | ✓ | ✓ | ✓ | ✓ | ✓ | — | — | ✓ message under the row |
| Filter tabs | ✓ | ✓ | ✓ | ✓ selected | — | ✓ list skeleton | ✓ per-filter copy | ✓ list error with Try again |
| Task row | ✓ | ✓ | ✓ within | ✓ check press | — | ✓ spinner + `aria-busy` | — | ✓ TaskError line |
| Task form | ✓ | — | ✓ | — | ✓ read-only while saving | ✓ | ✓ cleared after Add | ✓ |
| Brief card | ✓ | — | — | — | — | ✓ skeleton and pending | ✓ "No brief yet" | ✓ |
| Chat bubble (user) | ✓ | — | — | — | — | — | — | ✓ "Not sent · Try again" |
| Chat message (Irin) | ✓ | — | — | — | — | ✓ thinking indicator | ✓ empty chat with suggestions | ✓ alert row |
| Chat composer | ✓ | ✓ | ✓ | ✓ | ✓ Send disabled while pending | ✓ | Send disabled when empty | ✓ via alert row |
| Tool chip | ✓ | ✓ | ✓ | ✓ expanded | — | — | — | ✓ |
| Status indicator | ✓ | — | — | — | — | ✓ "Checking…" | ✓ "Not set" | ✓ "Down" |
| Settings section | ✓ | — | — | — | ✓ read-only while saving | ✓ skeleton, "Saving…" | — | ✓ |
| Secret field | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ "Testing…" and saving | ✓ "No calendars yet" | ✓ |
| City search | ✓ | ✓ | ✓ | ✓ active option | ✓ | ✓ "Searching…" | ✓ "No places found" and not set | ✓ |
| Model picker | ✓ | ✓ | ✓ | — | ✓ | ✓ | ✓ "No models found" | ✓ not pulled |
| Confirm dialog | ✓ | ✓ buttons | ✓ starts on Cancel | ✓ | ✓ while confirming | ✓ "Deleting…" | — | ✓ |
| Toast | ✓ | ✓ pauses timer | ✓ pauses timer | ✓ action | — | — | — | never used for errors |
| Skeleton / spinner | ✓ | — | — | — | — | ✓ | — | — |
| Finish-setup banner | ✓ | ✓ button | ✓ button | ✓ button | — | hidden until known | hidden when setup is done | — |

## 10. Accessibility rules

- **Contrast:** AA everywhere (section 3.3). Do not add a new color pair without checking it.
- **Focus:**
  - every focusable element shows the ring from `--focus-ring` on `:focus-visible`;
  - the ring is never clipped (no `overflow: hidden` on its direct parent without padding);
  - focus is never hidden under the sticky composer or the tab bar (`scroll-padding-bottom` equals the composer or tab-bar height).
- **Touch targets:** 44×44px minimum, with at least 8px between targets.
- **Keyboard order:**
  1. a skip link, "Skip to content", the first tab stop, visible on focus;
  2. the nav;
  3. the page header actions;
  4. the content, top to bottom;
  5. the composer, last on Chat.
- **Focus on route change:** move focus to the page `<h1>` (`tabindex="-1"`). On Chat, the composer does not steal focus on load; the user tabs to it, or clicks a suggestion chip.
- **Chat keys:** Enter sends, and Shift+Enter adds a new line. Ignore Enter while an IME is composing (`e.isComposing` or keyCode 229). The Send button is always present for touch keyboards.
- **Live regions:**
  - Chat: one visually hidden `aria-live="polite"` region gets only *new* events:
    - "Irin is thinking";
    - "Irin replied: <first 200 characters>";
    - "Added task #5", and the other tool summaries.
    - The history loaded on page open is not announced. The message list itself is `role="log"` with `aria-relevant="additions"`. Do not let it re-announce on load: attach the region only after the initial render.
  - Chat errors and form-level errors: `role="alert"`.
  - Toasts: `role="status"`, polite.
  - The pending brief: polite, announced once.
  - Calendar test results: polite.
- **Labels:**
  - every input has a visible `<label>`;
  - icon-only buttons have an `aria-label` that includes the object ("Delete task #5");
  - icons next to text are `aria-hidden="true"`.
- **Headings:** one `<h1>` per page, and `<h2>` for sections (Settings sections, Status list title).
- **Zoom and reflow:** layouts work at 200% zoom and at 320px wide. Never disable pinch-zoom.
- **Status and tags:** a word is always present (section 3.3).
- **Links:** they are underlined in body text (1px, offset 3px). Nav and buttons are exempt.

## 11. Copy tone

Irin talks like a good assistant: short, friendly, plain. It uses first person for Irin ("I couldn't reply"), second person for the user, and sentence case everywhere. There is no jargon, no exclamation marks, no blame, no "Oops", and no raw codes or stack traces.

| Situation | Copy |
|---|---|
| Page titles | Today · Chat · Tasks · Status · Settings |
| Brief empty | "No brief yet for today." / "Write today's brief" |
| Brief fallback | "This is the plain version. The model wasn't reachable when it was written." |
| Brief pending | "Writing a fresh brief. This can take up to a minute." |
| Chat placeholder | "Message Irin" |
| Chat pending, after 15s | "Still working. Replies that change tasks can take a minute." |
| Chat error | "I couldn't reply. Ollama may not be running." |
| Add task title placeholder | "What needs doing?" |
| Task error (from `TaskError`) | Show the server message as is, with the first letter capitalized and a full stop added |
| Setup banner | "Finish setting up Irin" / "Still needed: …" |
| Status down | "Down", plus one sentence on what to do |
| Unsaved | "Unsaved changes" |
| Validation | Name the field and the fix: "Enter a time like 07:30." "Pick a model from the list." |

Buttons are verbs that say what happens: "Write today's brief", "Delete task", "Clear conversation". Do not use "OK" or "Yes".

**Dates:**
- Today's dateline: "Saturday, 5 December".
- Due dates: "Today", "Tomorrow", "Fri 11 Dec", or "11 Dec 2027" when the year differs.
- Times use the browser's locale (`Intl.DateTimeFormat`), but are shown in the configured time zone.

## 12. Icons

Use Lucide (`lucide-react`, installed from npm, no CDN).
- Stroke width 1.75.
- 20px in nav and buttons, 16px in tags and inline text, 22px in the phone tab bar.
- Icons use `currentColor`.
- No emoji anywhere in the UI.

The wordmark is the word "Irin" in Newsreader 600. There is no logo image.

## 13. Edge cases the build must handle

These come from the data shapes in `REQUIREMENTS.md` and `irin/`. The frontend dev checks them during the break-ui step.
- **Long text:**
  - Long task titles and notes wrap and are never cut off; only the notes preview line uses an ellipsis.
  - Long calendar labels and place names wrap.
  - Long model names (`hf.co/someone/some-model-GGUF:Q4_K_M`) wrap with `overflow-wrap: anywhere` in mono.
- **Large numbers:** task ids can have 4 or more digits, and the mono `#1234` must not push the tags off the row.
- **Tool data:** tool arguments and results can be large JSON. The chip panel scrolls (9.11).
- **Empty brief text:** if `text` is empty, treat it as the error state, not as a blank letter.
- **Many calendars** (10 or more): the list grows. Nothing is hidden.
- **Non-Latin text:** brief language, user name and task titles can be in any script. The font stacks fall back to system fonts (section 2), and no layout depends on Latin glyph widths.
- **Huge chat history:** load the history in pages ("Show earlier messages") and keep the DOM reasonable.

## 14. Open question for the team

- **Reset everything and calendars.** A calendar link cannot be recovered after removal, because it is write-only. Design recommends that "Reset everything" resets every field *except* calendar links, and that the confirm dialog says so: "Your calendar links are kept. Remove them one by one under Calendars." The PM and the backend dev decide; the dialog copy must match whatever the API does.

## 15. Skills used and what they contributed

- **`ui`** (the /ui flow, "Using /ui inside /dev-team", designer role): set the scope. The designer runs Step 1 only (direction brief, style, palette, fonts) and writes this file and `tokens.css`. The build (taste), the identity and audit (impeccable, break-ui) and motion polish (Emil Kowalski) are left to the frontend dev in Phase 3, and to the designer's later design review. Those skills were **not** run in this phase.
- **`ui-ux-pro-max`** (v2.15.0, local search data):
  - **`--design-system`** search for "personal assistant productivity calm warm journal", with low variance, low motion and standard density.
    - Kept: the "warm journal brown" direction, Minimalism/Swiss restraint (functional, clear hierarchy, subtle 150–250ms hovers), and the pre-delivery checklist (no emoji icons, visible focus, reduced motion, 375/768/1024/1440 checks).
    - Rejected: the indigo accent `#6366F1`, because it is the default-purple look the brief bans. Also rejected: the Caveat/Quicksand handwritten pairing (too casual and hard to read for a daily brief), and the "scroll-triggered storytelling" landing pattern (Irin is an app, not a landing page).
  - **`--domain style`** search ("soft calm warm paper organic"): E-Ink/Paper (paper background, reading-first, calm, serif for reading) and Nature Distilled (terracotta and clay warmth). The clay accent and paper surfaces come from these two. Their "no dark mode" and "texture overlay" notes were not followed: Irin needs a dark mode, and grain adds noise to a text app.
  - **`--domain typography`** search ("editorial serif warm readable"): the "News Editorial" pairing put forward Newsreader for long-form reading. Newsreader was kept. Roboto was swapped for Figtree, which is a warmer sans for the UI, and JetBrains Mono was added for data. All three were confirmed on npm as `@fontsource-variable/*` 5.3.0.
  - **`--domain color`** search ("calm warm notebook productivity"): the results (teal, cyan, lavender) were reviewed and rejected as generic productivity palettes. The final palette was hand-tuned and checked with a WCAG contrast script (section 3.3). The danger color was moved to crimson, so it never reads as the clay accent.
  - **`--domain ux`** search ("chat bubble message assistant"): IME-safe Enter to send, errors that stay until fixed (never toast-only), clearing an error as soon as it is fixed, and actionable error copy. These are written into sections 10, 9.14, 8.5 and 11.
- The `setup` session skill from the user's global CLAUDE.md was not run in this sub-task. It turns on compressed output, which conflicts with the instruction to write plain, complete English.

## 16. Design review (2026-12-06)

The designer reviewed the running app at http://127.0.0.1:8080 (project `irin`, the user's real data). It was read-only: no settings were saved, no chat was sent, the brief was not regenerated, and no task was changed. A Delete dialog was opened and cancelled with Escape.

**Coverage:**
- All 5 pages at 1280px and 375px, in the light and dark themes.
- Tasks also at 820px (tablet).
- Keyboard focus on Settings.
- The task menu and the Delete dialog (phone bottom sheet).

**Skills run:**
- `ui`, designer review role (Steps 3 and 4).
- `impeccable` audit, including its detector on all 5 URLs.
- `emil-design-eng`, a review of press, hover, focus and transition details in `app.css`.
- `break-ui` was done by reading the code and `FRONTEND.md` only. No data was entered.

**Fixed (material):**
- **Tasks on phone: the selected filter tab could be off-screen.** The tab row scrolls sideways and has no visible scrollbar. After a deep link such as `/tasks?filter=all`, or after choosing Done, the selected tab was clipped or hidden at the right edge. `frontend/src/pages/Tasks.jsx` now scrolls the selected tab into view on every filter change (`scrollIntoView` with `block: "nearest"` and `inline: "nearest"`). This was checked at 375px and deployed with `docker compose up --build -d frontend`.

**Checked and found sound:**
- Every text and control pair uses tokens. There are no hard-coded colors in `app.css`, and dark mode works on all pages.
- Focus rings are visible in both themes. The focus order runs: skip link, then nav, then content.
- Touch targets are 44px.
- Nothing scrolls sideways at 375px.
- The phone dialog is a bottom sheet with Cancel focused first, and Escape restores focus to the More button.
- `aria-live` and `role="alert"` regions are where section 10 asks for them.
- Hover styles are behind `@media (hover: hover)`.
- Only `transform` and `opacity` animate. `ease-in` is used only on exits, and no `transition: all` is used.
- The "no brief yet" empty state on Today is correct for the time of day.

**Left as is, with reasons:**
- **Detector flag `cream-palette`** (paper background `#F6F1E8`) is a false positive. The warm paper is the approved direction (section 1), not a default.
- **Detector flag `kicker-above-heading`** (the "TODAY" eyebrow above the dateline): this is a polish item, not material, and it follows section 8.1. It could be removed later, because the nav already says "Today".
- **Disabled Save buttons** (clay at 50% opacity) have low contrast. WCAG exempts disabled controls, and the "Unsaved changes" note explains the state, so no change was made.
- **Chat with real messages and tool chips** could not be seen, because the saved conversation is empty and sending a message was not allowed. The CSS was reviewed instead: messages wrap with `overflow-wrap: anywhere` and use `pre-wrap`, the chip panel scrolls, and only new messages animate.
- **The faded first screenshots** were a capture-timing artifact of the hidden browser pane during the 280ms route fade. They were not a bug: the computed opacity was 1, and no animations were still running.
