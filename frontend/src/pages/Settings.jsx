import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { Link, useBlocker, useLocation } from "react-router";
import { AlertCircle, Check, ChevronDown, MapPin, RotateCcw } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../state/AppState.jsx";
import { sentence, tzLabel, tzOffset } from "../lib/format.js";
import Calendars from "../components/Calendars.jsx";
import Combobox from "../components/Combobox.jsx";
import ConfirmDialog from "../components/ConfirmDialog.jsx";
import { Button, ErrorLine, Field, Notice, PageHeader, SkeletonLines, Spinner, Tag, useDelayedFlag } from "../components/ui.jsx";

const LANGUAGES = ["English", "German", "French", "Spanish", "Italian", "Dutch", "Portuguese", "Polish", "Czech", "Ukrainian", "Russian", "Japanese", "Chinese", "Korean"];

const LABELS = {
  user_name: "name",
  language: "language",
  timezone: "time zone",
  brief_time: "brief time",
  location: "weather location",
  model: "model",
  temperature: "temperature",
  num_ctx: "context size",
  history_messages: "history length",
};

const SECTIONS = {
  about: { title: "About you", fields: ["user_name", "language"], toast: "Your details saved." },
  time: { title: "Time", fields: ["timezone", "brief_time"], toast: "Time settings saved." },
  location: { title: "Weather location", fields: ["location"], toast: "Location saved." },
  model: { title: "Model", fields: ["model"], toast: "Model saved." },
  advanced: { title: "Advanced", fields: ["temperature", "num_ctx", "history_messages"], toast: "Advanced settings saved." },
};

const INDEX = [
  ["about", "About you"],
  ["time", "Time"],
  ["location", "Weather location"],
  ["calendars", "Calendars"],
  ["model", "Model"],
  ["advanced", "Advanced"],
  ["reset", "Reset everything"],
];

// Number inputs give strings ("8192"); the API gives numbers. Compare them as numbers.
const asNumber = (v) => (typeof v === "string" && v.trim() !== "" && !Number.isNaN(Number(v)) ? Number(v) : v);
const same = (a, b) =>
  typeof a === "number" || typeof b === "number" ? asNumber(a ?? null) === asNumber(b ?? null) : JSON.stringify(a ?? null) === JSON.stringify(b ?? null);

function showValue(field, v) {
  if (v === null || v === undefined || v === "") return field === "location" ? "no location" : "empty";
  if (field === "location") return v.place;
  return String(v);
}

/** A field takes whole numbers when its step from the API is a whole number. */
function wholeNumbers(b) {
  return Number.isInteger(Number(b?.step ?? 1));
}

/** Client-side checks that mirror the API rules, so errors show before Save. */
function validate(field, value, bounds) {
  switch (field) {
    case "user_name":
      return (value || "").length > 60 ? "Keep your name under 60 characters." : null;
    case "language": {
      const v = (value || "").trim();
      if (!v) return "Enter a language, for example English.";
      return v.length > 40 ? "Keep the language under 40 characters." : null;
    }
    case "brief_time":
      return /^([01]\d|2[0-3]):[0-5]\d$/.test(value || "") ? null : "Enter a time like 07:30.";
    case "timezone":
      return value ? null : "Pick a time zone from the list.";
    case "model":
      return value ? null : "Pick a model from the list.";
    case "temperature":
    case "num_ctx":
    case "history_messages": {
      // Bounds come from GET /api/settings (`bounds`). Without them, the server still checks.
      const b = bounds?.[field];
      const n = Number(value);
      if (!b) return value === "" || value === null || Number.isNaN(n) ? "Enter a number." : null;
      const range = `between ${b.min} and ${b.max}`;
      if (value === "" || value === null || Number.isNaN(n)) return `Use a number ${range}.`;
      if (wholeNumbers(b) && !Number.isInteger(n)) return `Use a whole number ${range}.`;
      if (n < b.min || n > b.max) return `Use a number ${range}.`;
      return null;
    }
    default:
      return null;
  }
}

function toPayload(field, value) {
  if (field === "temperature") return Number(value);
  if (field === "num_ctx" || field === "history_messages") return Number(value);
  if (field === "language") return (value || "").trim();
  return value;
}

/* ------------------------------------------------------------------ */

function ResetFieldButton({ field, def, show, onClick }) {
  if (!show) return null;
  const shown = field === "location" ? "none" : showValue(field, def);
  return (
    <button type="button" className="reset-field" onClick={onClick} aria-label={`Reset ${LABELS[field]} to default (${shown})`}>
      Reset to default
    </button>
  );
}

function Section({ id, title, description, notSet, dirty, saving, savedFlash, error, onSave, children, footer = true }) {
  const headingId = useId();
  return (
    <section id={id} className="settings-section" aria-labelledby={headingId}>
      <header className="section-head">
        <h2 id={headingId} className="section-title">
          {title}
        </h2>
        {notSet ? <Tag tone="warning">Not set</Tag> : null}
      </header>
      {description ? <p className="section-desc">{description}</p> : null}
      {error ? (
        <Notice tone="danger" icon={AlertCircle} role="alert" className="section-alert">
          <p>{error}</p>
        </Notice>
      ) : null}
      <div className="section-fields">{children}</div>
      {footer ? (
        <div className="section-foot">
          <span className="unsaved" aria-live="polite">
            {dirty && !saving ? (
              <>
                <span className="unsaved-dot" aria-hidden="true" />
                Unsaved changes
              </>
            ) : null}
          </span>
          <Button variant="primary" onClick={onSave} disabled={!dirty && !savedFlash} loading={saving} loadingText="Saving…" icon={savedFlash ? Check : undefined} aria-disabled={!dirty || undefined}>
            {savedFlash ? "Saved" : "Save"}
          </Button>
        </div>
      ) : null}
    </section>
  );
}

/* ------------------------------------------------------------------ */

function TimezoneField({ value, onChange, zones, error, readOnly, action }) {
  const [text, setText] = useState(value || "");
  const [typing, setTyping] = useState(false);
  useEffect(() => {
    if (!typing) setText(value || "");
  }, [value, typing]);

  const labelled = useMemo(() => {
    const list = zones || [];
    const withUtc = list.includes("UTC") ? list : ["UTC", ...list];
    return withUtc.map((z) => ({ zone: z, offset: tzOffset(z), search: z.toLowerCase().replace(/_/g, " ") }));
  }, [zones]);

  const query = typing ? text.trim().toLowerCase().replace(/_/g, " ") : "";
  const matches = query ? labelled.filter((z) => z.search.includes(query)) : labelled;
  const shown = matches.slice(0, 60);
  const options = shown.map((z) => ({ key: z.zone, label: z.zone.replace(/_/g, " "), meta: z.offset, zone: z.zone }));

  return (
    <Field label="Time zone" helper="Used for every “today”, overdue task and brief date." labelFor="field-timezone" error={error} action={action}>
      {(p) => (
        <Combobox
          id={p.id}
          value={text}
          onInput={(v) => {
            setText(v);
            setTyping(true);
          }}
          options={options}
          onPick={(opt) => {
            setTyping(false);
            setText(opt.zone);
            onChange(opt.zone);
          }}
          statusRow={zones === null ? "Loading time zones…" : matches.length === 0 ? "No matching time zone." : null}
          footer={matches.length > shown.length ? `Keep typing to narrow ${matches.length} time zones.` : null}
          inputProps={{
            "aria-describedby": p["aria-describedby"],
            "aria-invalid": p["aria-invalid"],
            readOnly,
            placeholder: "Type a city or region",
            onBlur: () => {
              setTyping(false);
              setText(value || "");
            },
          }}
        />
      )}
    </Field>
  );
}

function CitySearch({ draft, saved, onPick, onClear, useTz, setUseTz, pickedTz, error, readOnly, action }) {
  const [text, setText] = useState("");
  const [search, setSearch] = useState({ state: "idle", results: [], error: null });
  const [changing, setChanging] = useState(!draft);
  const reqId = useRef(0);
  const switchId = useId();

  useEffect(() => {
    if (!draft) setChanging(true);
  }, [draft]);

  const runSearch = useCallback(async (q) => {
    const id = ++reqId.current;
    setSearch({ state: "loading", results: [], error: null });
    try {
      const data = await api.places(q);
      if (id === reqId.current) setSearch({ state: "done", results: data.results || [], error: null });
    } catch (error) {
      if (id === reqId.current) setSearch({ state: "error", results: [], error });
    }
  }, []);

  useEffect(() => {
    const q = text.trim();
    if (q.length < 2) {
      reqId.current++;
      setSearch({ state: "idle", results: [], error: null });
      return undefined;
    }
    const t = setTimeout(() => runSearch(q), 300);
    return () => clearTimeout(t);
  }, [text, runSearch]);

  const options = search.results.map((r, i) => ({
    key: `${r.name}-${r.lat}-${r.lon}-${i}`,
    label: r.name,
    sub: [r.admin, r.country].filter(Boolean).join(", "),
    meta: r.timezone,
    result: r,
  }));

  let statusRow = null;
  if (search.state === "loading") statusRow = <span className="combo-inline"><Spinner /> Searching…</span>;
  else if (search.state === "error")
    statusRow = (
      <span className="combo-inline is-error">
        <AlertCircle size={16} strokeWidth={1.75} aria-hidden="true" />
        City search isn't working right now. Check your internet connection and try again.
        <button type="button" className="text-link inline-btn" onPointerDown={(e) => e.preventDefault()} onClick={() => runSearch(text.trim())}>
          Retry
        </button>
      </span>
    );
  else if (search.state === "done" && options.length === 0) statusRow = `No places found for “${text.trim()}”. Check the spelling.`;

  if (draft && !changing) {
    const region = [draft.admin, draft.country].filter(Boolean).join(", ");
    return (
      <div className="field">
        <div className="field-head">
          <span className="field-label">City</span>
          {action}
        </div>
        <div className="place-summary">
          <MapPin size={20} strokeWidth={1.75} aria-hidden="true" className="place-icon" />
          <div className="place-text">
            <p className="place-name">
              {draft.place}
              {region ? <span className="place-region">, {region}</span> : null}
            </p>
            <p className="mono place-coords">
              {Number(draft.lat).toFixed(2)}, {Number(draft.lon).toFixed(2)}
            </p>
          </div>
          <Button variant="ghost" small onClick={() => setChanging(true)} disabled={readOnly}>
            Change
          </Button>
        </div>
        {pickedTz ? (
          <div className="switch-row">
            <label htmlFor={switchId} className="switch-label">
              Use the time zone of this place ({pickedTz})
            </label>
            <button id={switchId} type="button" role="switch" aria-checked={useTz} className="switch" onClick={() => setUseTz(!useTz)} disabled={readOnly}>
              <span className="switch-knob" />
            </button>
          </div>
        ) : null}
        <ErrorLine>{error}</ErrorLine>
      </div>
    );
  }

  return (
    <Field label="City" helper="Only the name you type is sent to Open-Meteo to find the place." error={error} action={action}>
      {(p) => (
        <>
          <Combobox
            id={p.id}
            value={text}
            minChars={2}
            onInput={setText}
            options={options}
            statusRow={statusRow}
            onPick={(opt) => {
              const r = opt.result;
              onPick({ place: r.name, country: r.country || "", lat: r.lat, lon: r.lon, admin: r.admin }, r.timezone || null);
              setText("");
              setChanging(false);
            }}
            inputProps={{ "aria-describedby": p["aria-describedby"], "aria-invalid": p["aria-invalid"], readOnly, placeholder: "Search for your city" }}
          />
          {saved && changing ? (
            <div>
              <Button
                variant="ghost"
                small
                onClick={() => {
                  setText("");
                  onClear();
                  setChanging(false);
                }}
              >
                Keep {saved.place}
              </Button>
            </div>
          ) : null}
        </>
      )}
    </Field>
  );
}

/* ------------------------------------------------------------------ */

export default function Settings() {
  const { toast, refreshStatus } = useApp();
  const location = useLocation();
  const [server, setServer] = useState(null); // GET /api/settings body
  const [loadError, setLoadError] = useState(null);
  const [draft, setDraft] = useState(null);
  const [resetMarks, setResetMarks] = useState({}); // field -> true when "Reset to default" was pressed
  const [errors, setErrors] = useState({}); // field -> message
  const [sectionError, setSectionError] = useState({});
  const [saving, setSaving] = useState(null);
  const [savedFlash, setSavedFlash] = useState(null);
  const [zones, setZones] = useState(null);
  const [models, setModels] = useState({ state: "loading", list: [], reachable: true });
  const [place, setPlace] = useState({ tz: null, useTz: false });
  const [confirmAll, setConfirmAll] = useState(false);
  const [advancedOpen, setAdvancedOpen] = useState(null);
  const scrolledToHash = useRef(false);

  const values = server?.values;
  const defaults = server?.defaults;

  const load = useCallback(async () => {
    setLoadError(null);
    try {
      const data = await api.settings();
      setServer(data);
      setDraft((d) => d || { ...data.values });
    } catch (e) {
      setLoadError(e);
    }
  }, []);

  const loadModels = useCallback(async () => {
    setModels((m) => ({ ...m, state: "loading" }));
    try {
      const data = await api.models();
      setModels({ state: "done", list: data.models || [], reachable: data.reachable });
    } catch {
      setModels({ state: "done", list: [], reachable: false });
    }
  }, []);

  useEffect(() => {
    load();
    loadModels();
    api
      .timezones()
      .then((d) => setZones(d.timezones || []))
      .catch(() => {
        // Fall back to the browser's list. The API still validates the choice.
        try {
          setZones(Intl.supportedValuesOf("timeZone"));
        } catch {
          setZones([]);
        }
      });
  }, [load, loadModels]);

  // Advanced starts collapsed unless a value differs from its default.
  useEffect(() => {
    if (server && advancedOpen === null) {
      setAdvancedOpen(SECTIONS.advanced.fields.some((f) => !server.is_default[f]));
    }
  }, [server, advancedOpen]);

  // Deep links such as /settings#calendars scroll once the page has loaded.
  useEffect(() => {
    if (!server || scrolledToHash.current || !location.hash) return;
    scrolledToHash.current = true;
    const el = document.getElementById(location.hash.slice(1));
    if (el) {
      if (location.hash === "#advanced") setAdvancedOpen(true);
      setTimeout(() => {
        el.scrollIntoView({ block: "start" });
        el.querySelector("h2")?.setAttribute("tabindex", "-1");
        el.querySelector("h2")?.focus({ preventScroll: true });
      }, 50);
    }
  }, [server, location.hash]);

  const dirtyOf = useCallback(
    (key) => {
      if (!draft || !values) return false;
      return SECTIONS[key].fields.some((f) => !same(draft[f], values[f]) || resetMarks[f]);
    },
    [draft, values, resetMarks],
  );
  const anyDirty = draft && values ? Object.keys(SECTIONS).some(dirtyOf) : false;

  // Leaving with unsaved changes: the router's blocker and the native prompt.
  const blocker = useBlocker(({ currentLocation, nextLocation }) => anyDirty && currentLocation.pathname !== nextLocation.pathname);
  useEffect(() => {
    if (!anyDirty) return undefined;
    const onBefore = (e) => {
      e.preventDefault();
      e.returnValue = "";
    };
    window.addEventListener("beforeunload", onBefore);
    return () => window.removeEventListener("beforeunload", onBefore);
  }, [anyDirty]);

  const setField = (field, value) => {
    setDraft((d) => ({ ...d, [field]: value }));
    setResetMarks((m) => ({ ...m, [field]: false }));
    setErrors((e) => {
      if (!e[field]) return e;
      return { ...e, [field]: validate(field, value, server?.bounds) };
    });
  };

  const resetField = (field) => {
    setDraft((d) => ({ ...d, [field]: defaults[field] }));
    setResetMarks((m) => ({ ...m, [field]: true }));
    setErrors((e) => ({ ...e, [field]: null }));
    if (field === "location") setPlace({ tz: null, useTz: false });
  };

  const applyServer = (data, savedKey) => {
    setServer(data);
    setDraft((d) => {
      const next = { ...d };
      for (const [key, sec] of Object.entries(SECTIONS)) {
        const wasClean = sec.fields.every((f) => same(d[f], values[f]) && !resetMarks[f]);
        if (key === savedKey || wasClean) for (const f of sec.fields) next[f] = data.values[f];
      }
      next.calendars = data.values.calendars;
      return next;
    });
    setResetMarks((m) => {
      const next = { ...m };
      for (const f of SECTIONS[savedKey]?.fields || []) next[f] = false;
      return next;
    });
  };

  const save = async (key) => {
    const fields = SECTIONS[key].fields;
    const found = {};
    for (const f of fields) {
      if (f === "location" || resetMarks[f]) continue;
      const msg = validate(f, draft[f], server?.bounds);
      if (msg) found[f] = msg;
    }
    setErrors((e) => ({ ...e, ...Object.fromEntries(fields.map((f) => [f, found[f] || null])) }));
    if (Object.keys(found).length) {
      setSectionError((s) => ({ ...s, [key]: null }));
      document.getElementById(`field-${Object.keys(found)[0]}`)?.focus();
      return;
    }
    setSaving(key);
    setSectionError((s) => ({ ...s, [key]: null }));
    try {
      const toReset = fields.filter((f) => resetMarks[f]);
      const patch = {};
      for (const f of fields) {
        if (resetMarks[f]) continue;
        if (!same(draft[f], values[f])) {
          if (f === "location") {
            const { place: p, country, lat, lon } = draft.location;
            patch.location = { place: p, country: country || "", lat, lon };
          } else {
            patch[f] = toPayload(f, draft[f]);
          }
        }
      }
      if (key === "location" && patch.location && place.useTz && place.tz) patch.timezone = place.tz;
      let data = null;
      if (Object.keys(patch).length) data = await api.saveSettings(patch);
      if (toReset.length) data = await api.resetSettings(toReset);
      if (data) applyServer(data, key);
      if (key === "location") setPlace({ tz: null, useTz: false });
      setSavedFlash(key);
      setTimeout(() => setSavedFlash((k) => (k === key ? null : k)), 2000);
      toast(SECTIONS[key].toast);
      refreshStatus();
    } catch (err) {
      const field = err.field && (fields.includes(err.field) || err.field === "timezone") ? err.field : null;
      setSectionError((s) => ({ ...s, [key]: sentence(err.detail) }));
      if (field) {
        setErrors((e) => ({ ...e, [field]: sentence(err.detail) }));
        setTimeout(() => document.getElementById(`field-${field}`)?.focus(), 0);
      }
    } finally {
      setSaving(null);
    }
  };

  const resetAll = async () => {
    const data = await api.resetSettings("all");
    setServer(data);
    setDraft({ ...data.values });
    setResetMarks({});
    setErrors({});
    setSectionError({});
    setPlace({ tz: null, useTz: false });
    toast("Settings reset to their defaults.");
    refreshStatus();
  };

  const reloadCalendars = async () => {
    try {
      const data = await api.settings();
      setServer(data);
      setDraft((d) => ({ ...d, calendars: data.values.calendars }));
      refreshStatus();
    } catch {
      /* the list stays as it was */
    }
  };

  const showSkeleton = useDelayedFlag(!server && !loadError);

  if (!server) {
    return (
      <div className="page page-narrow settings">
        <PageHeader title="Settings" />
        {loadError ? (
          <Notice tone="danger" icon={AlertCircle} role="alert">
            <p>I couldn't load your settings. {loadError.status === 503 ? "MongoDB is not reachable." : loadError.detail}</p>
            <p className="notice-actions">
              <Button variant="secondary" small onClick={load}>
                Try again
              </Button>
              <Link to="/status" className="text-link">
                Check Status
              </Link>
            </p>
          </Notice>
        ) : showSkeleton ? (
          <div className="settings-skeleton">
            {[0, 1, 2].map((i) => (
              <div key={i} className="skeleton-field">
                <span className="skeleton-line" style={{ width: "30%" }} />
                <span className="skeleton-box" />
              </div>
            ))}
            <SkeletonLines lines={2} label="Loading settings" />
          </div>
        ) : null}
      </div>
    );
  }

  const canReset = (f) => !same(draft[f], defaults[f]);
  const fieldProps = (f) => ({ id: `field-${f}` });
  const ro = (key) => saving === key;

  const modelNames = models.list.map((m) => m.name);
  const savedModelMissing = values.model && models.state === "done" && models.reachable && !modelNames.includes(values.model);
  const draftModelMissing = draft.model && models.state === "done" && !modelNames.includes(draft.model);
  const changedFields = Object.keys(LABELS).filter((f) => !server.is_default[f]);

  return (
    <div className="settings-layout">
      <nav className="settings-index" aria-label="Settings sections">
        <ul>
          {INDEX.map(([id, label]) => (
            <li key={id}>
              <a href={`#${id}`} onClick={() => id === "advanced" && setAdvancedOpen(true)}>
                {label}
              </a>
            </li>
          ))}
        </ul>
      </nav>

      <div className="page page-narrow settings">
        <PageHeader title="Settings" sub={<p className="page-sub">Changes apply at once, without a restart.</p>} />

        {/* 1. About you */}
        <Section id="about" title="About you" dirty={dirtyOf("about")} saving={ro("about")} savedFlash={savedFlash === "about"} error={sectionError.about} onSave={() => save("about")}>
          <Field label="Your name" helper="Irin uses it in the brief. Leave it empty to skip." labelFor="field-user_name" error={errors.user_name} action={<ResetFieldButton field="user_name" def={defaults.user_name} show={canReset("user_name")} onClick={() => resetField("user_name")} />}>
            {(p) => <input {...p} {...fieldProps("user_name")} className="input" value={draft.user_name || ""} maxLength={80} readOnly={ro("about")} autoComplete="given-name" onChange={(e) => setField("user_name", e.target.value)} />}
          </Field>
          <Field label="Language" helper="Irin writes the brief and replies in this language." labelFor="field-language" error={errors.language} action={<ResetFieldButton field="language" def={defaults.language} show={canReset("language")} onClick={() => resetField("language")} />}>
            {(p) => (
              <>
                <input {...p} {...fieldProps("language")} className="input" list="language-list" value={draft.language || ""} readOnly={ro("about")} autoComplete="off" onChange={(e) => setField("language", e.target.value)} onBlur={(e) => setErrors((x) => ({ ...x, language: validate("language", e.target.value) }))} />
                <datalist id="language-list">
                  {LANGUAGES.map((l) => (
                    <option key={l} value={l} />
                  ))}
                </datalist>
              </>
            )}
          </Field>
        </Section>

        {/* 2. Time */}
        <Section
          id="time"
          title="Time"
          notSet={server.setup_missing.includes("timezone")}
          dirty={dirtyOf("time")}
          saving={ro("time")}
          savedFlash={savedFlash === "time"}
          error={sectionError.time}
          onSave={() => save("time")}
        >
          <TimezoneField
            value={draft.timezone}
            zones={zones}
            error={errors.timezone}
            readOnly={ro("time")}
            onChange={(z) => setField("timezone", z)}
            action={<ResetFieldButton field="timezone" def={defaults.timezone} show={canReset("timezone")} onClick={() => resetField("timezone")} />}
          />
          {draft.timezone ? <p className="field-note">Now: {tzLabel(draft.timezone)}</p> : null}
          <Field label="Brief time" helper="When Irin writes the morning brief, in your time zone." labelFor="field-brief_time" error={errors.brief_time} action={<ResetFieldButton field="brief_time" def={defaults.brief_time} show={canReset("brief_time")} onClick={() => resetField("brief_time")} />}>
            {(p) => <input {...p} {...fieldProps("brief_time")} type="time" step={60} className="input input-time" value={draft.brief_time || ""} readOnly={ro("time")} onChange={(e) => setField("brief_time", e.target.value)} />}
          </Field>
        </Section>

        {/* 3. Weather location */}
        <Section
          id="location"
          title="Weather location"
          description="Irin reads the weather for this place in your brief."
          notSet={!values.location}
          dirty={dirtyOf("location")}
          saving={ro("location")}
          savedFlash={savedFlash === "location"}
          error={sectionError.location}
          onSave={() => save("location")}
        >
          <CitySearch
            draft={draft.location}
            saved={values.location}
            pickedTz={place.tz}
            useTz={place.useTz}
            setUseTz={(v) => setPlace((x) => ({ ...x, useTz: v }))}
            error={errors.location}
            readOnly={ro("location")}
            onPick={(loc, tz) => {
              setField("location", loc);
              setPlace({ tz, useTz: !!tz && server.setup_missing.includes("timezone") });
            }}
            onClear={() => {
              setField("location", values.location);
              setPlace({ tz: null, useTz: false });
            }}
            action={<ResetFieldButton field="location" def={null} show={canReset("location")} onClick={() => resetField("location")} />}
          />
        </Section>

        {/* 4. Calendars */}
        <section id="calendars" className="settings-section" aria-labelledby="calendars-title">
          <header className="section-head">
            <h2 id="calendars-title" className="section-title">
              Calendars
            </h2>
          </header>
          <p className="section-desc">Irin reads today's events from these links. Each change is saved at once.</p>
          <Calendars calendars={values.calendars || []} onChanged={reloadCalendars} toast={toast} />
        </section>

        {/* 5. Model */}
        <Section id="model" title="Model" notSet={!values.model} dirty={dirtyOf("model")} saving={ro("model")} savedFlash={savedFlash === "model"} error={sectionError.model} onSave={() => save("model")}>
          <Field
            label="Model"
            helper="The model must support tool calling."
            labelFor="field-model"
            error={errors.model}
            action={<ResetFieldButton field="model" def={defaults.model} show={canReset("model")} onClick={() => resetField("model")} />}
          >
            {(p) => (
              <div className="select-wrap">
                <select
                  {...p}
                  {...fieldProps("model")}
                  className="input select"
                  value={draft.model || ""}
                  disabled={models.state === "loading" || ro("model") || (models.list.length === 0 && !draft.model)}
                  onChange={(e) => setField("model", e.target.value)}
                >
                  {models.state === "loading" ? <option value="">Loading models…</option> : null}
                  {models.state !== "loading" && !draft.model ? <option value="">Choose a model</option> : null}
                  {models.state !== "loading" && draftModelMissing ? <option value={draft.model}>{draft.model} (not pulled)</option> : null}
                  {models.list.map((m) => (
                    <option key={m.name} value={m.name}>
                      {m.name}
                      {m.size ? ` · ${(m.size / 1e9).toFixed(1)} GB` : ""}
                    </option>
                  ))}
                </select>
                <ChevronDown size={16} strokeWidth={1.75} aria-hidden="true" className="select-chevron" />
              </div>
            )}
          </Field>
          {models.state === "done" && models.list.length === 0 ? (
            <p className="field-help">
              No models found. Ollama may not be running, or no model is pulled yet. <Link to="/status" className="text-link">Check Status</Link>
            </p>
          ) : null}
          {savedModelMissing ? (
            <Notice tone="warning" icon={AlertCircle}>
              <p>
                <span className="mono wrap-anywhere">{values.model}</span> isn't pulled in Ollama. Pick another or pull it.
              </p>
            </Notice>
          ) : null}
          <div>
            <Button variant="ghost" small icon={RotateCcw} onClick={loadModels} loading={models.state === "loading"} loadingText="Loading…">
              Reload models
            </Button>
          </div>
        </Section>

        {/* 6. Advanced */}
        <Section id="advanced" title="Advanced" dirty={dirtyOf("advanced")} saving={ro("advanced")} savedFlash={savedFlash === "advanced"} error={sectionError.advanced} onSave={() => save("advanced")} footer={!!advancedOpen}>
          <details className="advanced" open={!!advancedOpen} onToggle={(e) => setAdvancedOpen(e.currentTarget.open)}>
            <summary className="advanced-summary">
              <ChevronDown size={16} strokeWidth={1.75} aria-hidden="true" className="advanced-chevron" />
              {advancedOpen ? "Hide advanced settings" : "Show advanced settings"}
            </summary>
            <div className="section-fields">
              {[
                ["temperature", "Temperature", "Lower is more focused, higher is more varied."],
                ["num_ctx", "Context size", "How many tokens the model reads at once."],
                ["history_messages", "History length", "How many recent chat messages go to the model."],
              ].map(([f, label, help]) => {
                const b = server.bounds?.[f];
                return (
                  <Field
                    key={f}
                    label={label}
                    helper={b ? `${help} Between ${b.min} and ${b.max}. Default ${defaults[f]}.` : `${help} Default ${defaults[f]}.`}
                    labelFor={`field-${f}`}
                    error={errors[f]}
                    action={<ResetFieldButton field={f} def={defaults[f]} show={canReset(f)} onClick={() => resetField(f)} />}
                  >
                    {(p) => (
                      <input
                        {...p}
                        {...fieldProps(f)}
                        type="number"
                        inputMode={b && wholeNumbers(b) ? "numeric" : "decimal"}
                        min={b?.min}
                        max={b?.max}
                        step={b?.step ?? "any"}
                        className="input input-number"
                        value={draft[f] ?? ""}
                        readOnly={ro("advanced")}
                        onChange={(e) => setField(f, e.target.value === "" ? "" : e.target.value)}
                        onBlur={(e) => setErrors((x) => ({ ...x, [f]: validate(f, e.target.value, server?.bounds) }))}
                      />
                    )}
                  </Field>
                );
              })}
            </div>
          </details>
        </Section>

        {/* 7. Reset everything */}
        <section id="reset" className="settings-section" aria-labelledby="reset-title">
          <header className="section-head">
            <h2 id="reset-title" className="section-title">
              Reset everything
            </h2>
          </header>
          <p className="section-desc">Puts every setting back to its default. Your calendar links are kept.</p>
          <div>
            <Button variant="danger-outline" icon={RotateCcw} onClick={() => setConfirmAll(true)}>
              Reset all settings
            </Button>
          </div>
        </section>
      </div>

      <ConfirmDialog
        open={confirmAll}
        title="Reset all settings?"
        body={
          <>
            {changedFields.length ? (
              <>
                <p>These go back to their defaults:</p>
                <ul className="dialog-list">
                  {changedFields.map((f) => (
                    <li key={f}>
                      {LABELS[f].charAt(0).toUpperCase() + LABELS[f].slice(1)}
                      {f === "location" ? " (removed)" : `: ${showValue(f, defaults[f])}`}
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <p>Every setting already uses its default.</p>
            )}
            <p>Your calendar links are kept. Remove them one by one under Calendars.</p>
          </>
        }
        confirmLabel="Reset everything"
        confirmingLabel="Resetting…"
        onConfirm={resetAll}
        onClose={() => setConfirmAll(false)}
      />

      <ConfirmDialog
        open={blocker.state === "blocked"}
        title="Leave without saving?"
        body={<p>Your unsaved changes on this page will be lost.</p>}
        confirmLabel="Leave without saving"
        confirmingLabel="Leaving…"
        onConfirm={async () => blocker.proceed?.()}
        onClose={() => {
          if (blocker.state === "blocked") blocker.reset?.();
        }}
      />
    </div>
  );
}
