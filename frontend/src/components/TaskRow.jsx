import { forwardRef } from "react";
import { AlertCircle, ArrowDown, ArrowUp, Calendar, Check, Clock, Minus, MoreHorizontal, Pencil, RotateCcw, StickyNote, Trash2 } from "lucide-react";
import { formatDoneDate, formatDue, formatShortDate, sentence } from "../lib/format.js";
import { useApp } from "../state/AppState.jsx";
import Menu from "./Menu.jsx";
import TaskForm from "./TaskForm.jsx";
import { Spinner, Tag } from "./ui.jsx";

function DueTag({ task, today }) {
  if (!task.due) return null;
  if (task.status === "open" && task.overdue) {
    return (
      <Tag tone="danger" icon={AlertCircle}>
        Overdue · {formatShortDate(task.due)}
      </Tag>
    );
  }
  if (task.status === "open" && task.due === today) {
    return (
      <Tag tone="warning" icon={Clock}>
        Today
      </Tag>
    );
  }
  return (
    <Tag tone="plain" icon={Calendar}>
      {formatDue(task.due, today)}
    </Tag>
  );
}

const PRIORITY_TAG = {
  high: { tone: "accent", icon: ArrowUp, text: "High" },
  normal: { tone: "quiet", icon: Minus, text: "Normal" },
  low: { tone: "quiet", icon: ArrowDown, text: "Low" },
};

/**
 * One task row (DESIGN.md 9.8): round check button, title and meta line, More menu.
 * In edit mode the row expands in place into the task form.
 */
const TaskRow = forwardRef(function TaskRow(
  { task, today, state = {}, onToggle, onEdit, onSave, onCancelEdit, onDelete, onRetry, moreRef },
  checkRef,
) {
  const { timezone } = useApp();
  const done = task.status === "done";
  const doneOn = done && task.completed_at ? formatDoneDate(task.completed_at, timezone, today) : "";
  const p = PRIORITY_TAG[task.priority] || PRIORITY_TAG.normal;
  const pending = !!state.pending;

  if (state.editing) {
    return (
      <li className="task-row is-editing">
        <TaskForm mode="edit" task={task} today={today} onSubmit={onSave} onCancel={onCancelEdit} />
      </li>
    );
  }

  return (
    <li className={`task-row${done ? " is-done" : ""}${state.leaving ? " is-leaving" : ""}`} aria-busy={pending || undefined}>
      <button
        ref={checkRef}
        type="button"
        className="check"
        aria-label={done ? `Reopen task #${task.task_id}` : `Complete task #${task.task_id}: ${task.title}`}
        aria-pressed={done}
        onClick={onToggle}
        disabled={pending}
      >
        <span className="check-circle">{pending ? <Spinner size={14} /> : done ? <Check size={14} strokeWidth={2.25} aria-hidden="true" /> : null}</span>
      </button>
      <div className="task-body">
        <p className="task-title">{task.title}</p>
        <div className="task-meta">
          <span className="task-id mono">#{task.task_id}</span>
          {done ? <Tag tone="success" icon={Check}>{doneOn ? `Done ${doneOn}` : "Done"}</Tag> : <DueTag task={task} today={today} />}
          {done && task.due ? <Tag tone="plain" icon={Calendar}>{formatDue(task.due, today)}</Tag> : null}
          <Tag tone={p.tone} icon={p.icon}>
            {p.text}
          </Tag>
        </div>
        {task.notes ? (
          <p className="task-notes" title={task.notes}>
            <StickyNote size={14} strokeWidth={1.75} aria-hidden="true" />
            <span className="visually-hidden">Notes: </span>
            <span className="task-notes-text">{task.notes}</span>
          </p>
        ) : null}
        {state.error ? (
          <p className="field-error row-error" role="alert">
            <AlertCircle size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>{sentence(state.error.detail || state.error.message)}</span>
            {onRetry ? (
              <button type="button" className="text-link inline-btn" onClick={onRetry}>
                Try again
              </button>
            ) : null}
          </p>
        ) : null}
      </div>
      <Menu
        icon={MoreHorizontal}
        label={`More actions for task #${task.task_id}`}
        onButtonRef={moreRef}
        items={[
          { label: "Edit", icon: Pencil, onSelect: onEdit, keepFocusAway: true },
          done ? { label: "Reopen", icon: RotateCcw, onSelect: onToggle } : { label: "Complete", icon: Check, onSelect: onToggle },
          { label: "Delete", icon: Trash2, onSelect: onDelete, danger: true, divider: true },
        ]}
      />
    </li>
  );
});

export default TaskRow;
