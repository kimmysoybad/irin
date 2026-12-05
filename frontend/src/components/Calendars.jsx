import { useId, useRef, useState } from "react";
import { AlertCircle, CalendarDays, Check, CheckCircle2, Plus } from "lucide-react";
import { api } from "../api.js";
import { plural, sentence } from "../lib/format.js";
import ConfirmDialog from "./ConfirmDialog.jsx";
import { Button, ErrorLine, Spinner, Tag } from "./ui.jsx";

// Calendar links are write-only: the URL is held in React state only while the user types it,
// is cleared on save or cancel, and is never shown, logged, or put back into an input.

function TestResult({ result }) {
  if (!result) return <div className="test-result" aria-live="polite" />;
  return (
    <div className="test-result" aria-live="polite">
      {result.state === "testing" ? (
        <span className="test-line is-testing">
          <Spinner /> Testing…
        </span>
      ) : result.state === "ok" ? (
        <span className="test-line is-ok">
          <CheckCircle2 size={16} strokeWidth={1.75} aria-hidden="true" />
          Works. {plural(result.count ?? 0, "event", "events")} today.
        </span>
      ) : (
        <span className="test-line is-error">
          <AlertCircle size={16} strokeWidth={1.75} aria-hidden="true" />
          Couldn't read this calendar.{result.error ? ` ${sentence(result.error)}` : ""}
        </span>
      )}
    </div>
  );
}

async function runTest(payload, setResult) {
  setResult({ state: "testing" });
  try {
    const r = await api.testCalendar(payload);
    setResult(r.ok ? { state: "ok", count: r.events_today } : { state: "error", error: r.error });
  } catch (e) {
    setResult({ state: "error", error: e.detail });
  }
}

/** Add or Replace form. `calendar` is set for Replace. */
function LinkForm({ calendar, onDone, onCancel, toast }) {
  const [label, setLabel] = useState(calendar?.label || "");
  const [url, setUrl] = useState("");
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [result, setResult] = useState(null);
  const uid = useId();
  const urlRef = useRef(null);
  const ids = { label: `${uid}-label`, url: `${uid}-url`, help: `${uid}-help`, urlErr: `${uid}-urlerr`, labelErr: `${uid}-labelerr` };

  const check = () => {
    if (!url.trim()) {
      setErrors({ url: "Paste the secret iCal link first." });
      urlRef.current?.focus();
      return false;
    }
    return true;
  };

  const test = () => {
    if (!check()) return;
    setErrors({});
    runTest({ url: url.trim() }, setResult);
  };

  const save = async (e) => {
    e.preventDefault();
    if (!calendar && !check()) return;
    if (calendar && !url.trim() && label === (calendar.label || "")) {
      setErrors({ url: "Paste a new link, or change the label." });
      urlRef.current?.focus();
      return;
    }
    setSaving(true);
    setErrors({});
    try {
      if (calendar) {
        const patch = {};
        if (url.trim()) patch.url = url.trim();
        if (label !== (calendar.label || "")) patch.label = label;
        await api.updateCalendar(calendar.id, patch);
      } else {
        await api.addCalendar(url.trim(), label);
      }
      setUrl("");
      toast("Calendar saved.");
      onDone();
    } catch (err) {
      const field = err.field === "label" ? "label" : "url";
      setErrors({ [field]: sentence(err.detail) });
      setSaving(false);
    }
  };

  return (
    <form className="link-form" onSubmit={save} noValidate aria-label={calendar ? "Replace calendar link" : "Add a calendar"}>
      <div className="field">
        <label className="field-label" htmlFor={ids.label}>
          Label <span className="optional">(optional)</span>
        </label>
        <input
          id={ids.label}
          // eslint-disable-next-line jsx-a11y/no-autofocus
          autoFocus
          className="input"
          value={label}
          maxLength={60}
          readOnly={saving}
          autoComplete="off"
          onChange={(e) => setLabel(e.target.value)}
          aria-invalid={errors.label ? "true" : undefined}
          aria-describedby={errors.label ? ids.labelErr : undefined}
        />
        <ErrorLine id={ids.labelErr}>{errors.label}</ErrorLine>
      </div>
      <div className="field">
        <label className="field-label" htmlFor={ids.url}>
          {calendar ? "New secret iCal link" : "Secret iCal link"}
        </label>
        <p className="field-help" id={ids.help}>
          Paste the secret address in iCal format. After saving, it is hidden for good.
        </p>
        <input
          id={ids.url}
          ref={urlRef}
          className="input"
          type="url"
          inputMode="url"
          autoComplete="off"
          spellCheck={false}
          autoCapitalize="off"
          autoCorrect="off"
          data-1p-ignore=""
          data-lpignore="true"
          value={url}
          readOnly={saving}
          onChange={(e) => {
            setUrl(e.target.value);
            setResult(null);
            if (errors.url) setErrors((x) => ({ ...x, url: null }));
          }}
          aria-invalid={errors.url ? "true" : undefined}
          aria-describedby={[ids.help, errors.url ? ids.urlErr : null].filter(Boolean).join(" ")}
        />
        <ErrorLine id={ids.urlErr}>{errors.url}</ErrorLine>
      </div>
      <TestResult result={result} />
      <div className="form-actions">
        <Button
          variant="ghost"
          onClick={() => {
            setUrl("");
            onCancel();
          }}
          disabled={saving}
        >
          Cancel
        </Button>
        <Button onClick={test} loading={result?.state === "testing"} loadingText="Testing…" disabled={saving}>
          Test link
        </Button>
        <Button type="submit" variant="primary" loading={saving} loadingText="Saving…">
          Save
        </Button>
      </div>
    </form>
  );
}

export default function Calendars({ calendars, onChanged, toast }) {
  const [editing, setEditing] = useState(null); // calendar id, or "new"
  const [tests, setTests] = useState({});
  const [removing, setRemoving] = useState(null);
  const addRef = useRef(null);

  const name = (cal, i) => cal.label || `Calendar ${i + 1}`;
  const closeForm = () => {
    setEditing(null);
    setTimeout(() => addRef.current?.focus(), 0);
  };

  return (
    <div className="calendars">
      {calendars.length === 0 && editing !== "new" ? (
        <p className="empty-line">No calendars yet. Add the secret iCal link of any calendar you want in your brief.</p>
      ) : null}
      {calendars.length ? (
        <ul className="sheet cal-list">
          {calendars.map((cal, i) => (
            <li key={cal.id} className="cal-row">
              <div className="cal-main">
                <CalendarDays size={20} strokeWidth={1.75} aria-hidden="true" className="cal-icon" />
                <div className="cal-text">
                  <p className="cal-name">{name(cal, i)}</p>
                  <p className="cal-kind">{cal.kind || "iCal link"}</p>
                </div>
                {cal.set ? (
                  <Tag tone="success" icon={Check}>
                    Set
                  </Tag>
                ) : (
                  <Tag tone="warning">Not set</Tag>
                )}
              </div>
              <div className="cal-actions">
                <Button
                  small
                  onClick={() => runTest({ id: cal.id }, (r) => setTests((t) => ({ ...t, [cal.id]: r })))}
                  loading={tests[cal.id]?.state === "testing"}
                  loadingText="Testing…"
                  aria-label={`Test ${name(cal, i)}`}
                >
                  Test
                </Button>
                <Button small onClick={() => setEditing(cal.id)} aria-expanded={editing === cal.id} aria-label={`Replace ${name(cal, i)} link`}>
                  Replace
                </Button>
                <Button small variant="danger-outline" onClick={() => setRemoving({ cal, label: name(cal, i) })} aria-label={`Remove ${name(cal, i)}`}>
                  Remove
                </Button>
              </div>
              <TestResult result={tests[cal.id]} />
              {editing === cal.id ? (
                <LinkForm
                  calendar={cal}
                  toast={toast}
                  onCancel={() => setEditing(null)}
                  onDone={() => {
                    setEditing(null);
                    setTests((t) => ({ ...t, [cal.id]: null }));
                    onChanged();
                  }}
                />
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
      {editing === "new" ? (
        <LinkForm
          toast={toast}
          onCancel={closeForm}
          onDone={() => {
            closeForm();
            onChanged();
          }}
        />
      ) : calendars.length < 10 ? (
        <Button ref={addRef} icon={Plus} onClick={() => setEditing("new")}>
          Add calendar
        </Button>
      ) : (
        <p className="field-help">You have the most calendars Irin can read (10).</p>
      )}

      <ConfirmDialog
        open={!!removing}
        title={removing ? `Remove ${removing.label} calendar?` : ""}
        body={<p>Irin will stop reading it. You'd need the secret link to add it again.</p>}
        confirmLabel="Remove"
        confirmingLabel="Removing…"
        onConfirm={async () => {
          await api.removeCalendar(removing.cal.id);
          toast("Calendar removed.");
          onChanged();
        }}
        onClose={() => {
          setRemoving(null);
          // After a removal the opener is gone: move focus to "Add calendar".
          setTimeout(() => {
            if (document.activeElement === document.body) addRef.current?.focus();
          }, 50);
        }}
      />
    </div>
  );
}
