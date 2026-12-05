import { useEffect, useId, useRef, useState } from "react";
import { AlertCircle, X } from "lucide-react";
import { addDays, sentence } from "../lib/format.js";
import { Button, ErrorLine } from "./ui.jsx";

const PRIORITIES = [
  { value: "low", label: "Low" },
  { value: "normal", label: "Normal" },
  { value: "high", label: "High" },
];

/** Segmented radio group, arrow keys move the choice (DESIGN.md 9.22). */
function PriorityGroup({ value, onChange, disabled, labelId }) {
  const refs = useRef([]);
  const idx = PRIORITIES.findIndex((p) => p.value === value);
  const move = (delta) => {
    const next = (idx + delta + PRIORITIES.length) % PRIORITIES.length;
    onChange(PRIORITIES[next].value);
    refs.current[next]?.focus();
  };
  return (
    <div className="segmented" role="radiogroup" aria-labelledby={labelId}>
      {PRIORITIES.map((p, i) => (
        <button
          key={p.value}
          ref={(el) => (refs.current[i] = el)}
          type="button"
          role="radio"
          aria-checked={value === p.value}
          tabIndex={value === p.value ? 0 : -1}
          className="segment"
          disabled={disabled}
          onClick={() => onChange(p.value)}
          onKeyDown={(e) => {
            if (e.key === "ArrowRight" || e.key === "ArrowDown") {
              e.preventDefault();
              move(1);
            } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
              e.preventDefault();
              move(-1);
            }
          }}
        >
          {p.label}
        </button>
      ))}
    </div>
  );
}

/**
 * Add and Edit form for a task. `onSubmit(values)` returns a promise; a rejected ApiError's
 * detail (the TaskError message) is shown above the actions and the values are kept.
 */
export default function TaskForm({ mode = "add", task, today, onSubmit, onCancel, titleRef: outerTitleRef }) {
  const [title, setTitle] = useState(task?.title || "");
  const [due, setDue] = useState(task?.due || "");
  const [priority, setPriority] = useState(task?.priority || "normal");
  const [notes, setNotes] = useState(task?.notes || "");
  const [showNotes, setShowNotes] = useState(!!task?.notes);
  const [focusNotes, setFocusNotes] = useState(false);
  const [titleError, setTitleError] = useState(null);
  const [serverError, setServerError] = useState(null);
  const [saving, setSaving] = useState(false);
  const innerTitleRef = useRef(null);
  const titleRef = outerTitleRef || innerTitleRef;
  const notesRef = useRef(null);
  const uid = useId();

  useEffect(() => {
    titleRef.current?.focus();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // "Add notes" reveals the textarea; focus it once it exists.
  useEffect(() => {
    if (focusNotes && showNotes) {
      notesRef.current?.focus();
      setFocusNotes(false);
    }
  }, [focusNotes, showNotes]);

  const submit = async (e) => {
    e?.preventDefault();
    if (saving) return;
    if (!title.trim()) {
      setTitleError("Give the task a title.");
      titleRef.current?.focus();
      return;
    }
    setSaving(true);
    setServerError(null);
    try {
      await onSubmit({ title: title.trim(), due: due || null, priority, notes: notes.trim() ? notes : null });
      if (mode === "add") {
        setTitle("");
        setDue("");
        setPriority("normal");
        setNotes("");
        setShowNotes(false);
        titleRef.current?.focus();
      }
    } catch (err) {
      setServerError(sentence(err?.detail || err?.message || "That didn't work."));
    } finally {
      setSaving(false);
    }
  };

  const ids = { title: `${uid}-title`, due: `${uid}-due`, prio: `${uid}-prio`, notes: `${uid}-notes`, titleErr: `${uid}-title-err` };

  return (
    <form
      className="task-form"
      onSubmit={submit}
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          e.preventDefault();
          e.stopPropagation();
          onCancel();
        }
      }}
      aria-label={mode === "add" ? "Add a task" : `Edit task #${task?.task_id}`}
      noValidate
    >
      <div className="field">
        <label className="field-label" htmlFor={ids.title}>
          Title
        </label>
        <input
          id={ids.title}
          ref={titleRef}
          className="input"
          value={title}
          placeholder="What needs doing?"
          readOnly={saving}
          autoComplete="off"
          aria-invalid={titleError ? "true" : undefined}
          aria-describedby={titleError ? ids.titleErr : undefined}
          onChange={(e) => {
            setTitle(e.target.value);
            if (e.target.value.trim()) setTitleError(null);
          }}
        />
        <ErrorLine id={ids.titleErr}>{titleError}</ErrorLine>
      </div>

      <div className="field">
        <label className="field-label" htmlFor={ids.due}>
          Due date <span className="optional">(optional)</span>
        </label>
        <div className="due-row">
          <div className="input-with-clear">
            <input id={ids.due} type="date" className="input" value={due} readOnly={saving} onChange={(e) => setDue(e.target.value)} />
            {due ? (
              <button type="button" className="clear-btn" aria-label="Clear due date" onClick={() => setDue("")} disabled={saving}>
                <X size={16} strokeWidth={1.75} aria-hidden="true" />
                <span>Clear</span>
              </button>
            ) : null}
          </div>
          {today ? (
            <div className="quick-dates">
              <Button small onClick={() => setDue(today)} disabled={saving} aria-pressed={due === today}>
                Today
              </Button>
              <Button small onClick={() => setDue(addDays(today, 1))} disabled={saving} aria-pressed={due === addDays(today, 1)}>
                Tomorrow
              </Button>
            </div>
          ) : null}
        </div>
      </div>

      <div className="field">
        <span className="field-label" id={ids.prio}>
          Priority
        </span>
        <PriorityGroup value={priority} onChange={setPriority} disabled={saving} labelId={ids.prio} />
      </div>

      {showNotes ? (
        <div className="field">
          <label className="field-label" htmlFor={ids.notes}>
            Notes <span className="optional">(optional)</span>
          </label>
          <textarea id={ids.notes} ref={notesRef} className="input textarea" rows={3} value={notes} readOnly={saving} onChange={(e) => setNotes(e.target.value)} />
        </div>
      ) : (
        <div>
          <Button
            variant="ghost"
            small
            onClick={() => {
              setShowNotes(true);
              setFocusNotes(true);
            }}
          >
            Add notes
          </Button>
        </div>
      )}

      {serverError ? (
        <p className="field-error form-error" role="alert">
          <AlertCircle size={16} strokeWidth={1.75} aria-hidden="true" />
          <span>{serverError}</span>
        </p>
      ) : null}

      <div className="form-actions">
        <Button variant="ghost" onClick={onCancel} disabled={saving}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" loading={saving} loadingText={mode === "add" ? "Adding…" : "Saving…"}>
          {mode === "add" ? "Add task" : "Save"}
        </Button>
      </div>
    </form>
  );
}
