import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { AlertCircle, Plus } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../state/AppState.jsx";
import TaskForm from "../components/TaskForm.jsx";
import TaskRow from "../components/TaskRow.jsx";
import ConfirmDialog from "../components/ConfirmDialog.jsx";
import { Button, IconButton, Loading, Notice, PageHeader } from "../components/ui.jsx";

const FILTERS = [
  { id: "open", label: "Open", empty: "Nothing open. Enjoy the quiet." },
  { id: "today", label: "Due today", empty: "Nothing due today." },
  { id: "overdue", label: "Overdue", empty: "Nothing overdue. Nice." },
  { id: "done", label: "Done", empty: "No finished tasks yet." },
  { id: "all", label: "All", empty: "No tasks yet. Add one here, or ask Irin in Chat." },
];
const LIMIT = 200;

/** Does a task belong in the list for this filter? Used to fade out rows after a change. */
function fits(task, filter, today) {
  if (filter === "all") return true;
  if (filter === "done") return task.status === "done";
  if (task.status !== "open") return false;
  if (filter === "overdue") return !!task.overdue;
  if (filter === "today") return task.due === today;
  return true;
}

function TaskSkeleton() {
  return (
    <ul className="task-list" aria-busy="true">
      <li className="visually-hidden" role="status">
        Loading tasks
      </li>
      {[0, 1, 2].map((i) => (
        <li key={i} className="task-row skeleton-row" aria-hidden="true">
          <span className="skeleton-circle" />
          <span className="skeleton-stack">
            <span className="skeleton-line" style={{ width: `${70 - i * 12}%` }} />
            <span className="skeleton-line" style={{ width: "40%" }} />
          </span>
        </li>
      ))}
    </ul>
  );
}

export default function Tasks() {
  const { tasksVersion, bumpTasks, toast } = useApp();
  const [params, setParams] = useSearchParams();
  const filter = FILTERS.some((f) => f.id === params.get("filter")) ? params.get("filter") : "open";
  const [list, setList] = useState({ tasks: null, today: null, filter: null, counts: null, loading: true, error: null });
  const [rows, setRows] = useState({}); // task_id -> {pending, error, editing, leaving}
  const [adding, setAdding] = useState(false);
  const [toDelete, setToDelete] = useState(null);
  const addBtnRef = useRef(null);
  const addBtnPhoneRef = useRef(null);
  const tabRefs = useRef([]);
  const checkRefs = useRef({});
  const moreRefs = useRef({});
  const req = useRef(0);

  const load = useCallback(async (f) => {
    const id = ++req.current;
    setList((l) => ({ ...l, loading: true, error: null }));
    try {
      const data = await api.tasks(f, LIMIT);
      if (id !== req.current) return;
      setList({ tasks: data.tasks, today: data.today, filter: f, counts: data.counts || null, loading: false, error: null });
    } catch (error) {
      if (id === req.current) setList((l) => ({ ...l, loading: false, error }));
    }
  }, []);

  // Tab counts always come from the API (never from the rows on screen). They are the same
  // for every filter, so after a change made on this page a one-row request refreshes them.
  const refreshCounts = useCallback(async () => {
    try {
      const data = await api.tasks("open", 1);
      setList((l) => ({ ...l, counts: data.counts || null }));
    } catch {
      /* keep the old counts; the next load corrects them */
    }
  }, []);

  // Refetch on filter change and after any task change, including those made in Chat.
  // The old rows stay until the new ones arrive, so there is no flash.
  useEffect(() => {
    load(filter);
  }, [filter, tasksVersion, load]);

  // On a phone the tab row scrolls sideways. Keep the selected tab in view,
  // for example after a deep link to ?filter=all.
  useEffect(() => {
    tabRefs.current[FILTERS.findIndex((f) => f.id === filter)]?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [filter]);

  const setRow = (id, patch) => setRows((r) => ({ ...r, [id]: { ...(r[id] || {}), ...patch } }));
  const replaceTask = (task) => setList((l) => ({ ...l, tasks: (l.tasks || []).map((t) => (t.task_id === task.task_id ? task : t)) }));
  const dropTask = (id) => setList((l) => ({ ...l, tasks: (l.tasks || []).filter((t) => t.task_id !== id) }));

  const fadeOut = (id) => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    setTimeout(() => {
      setRow(id, { leaving: true });
      setTimeout(() => {
        dropTask(id);
        setRows((r) => {
          const next = { ...r };
          delete next[id];
          return next;
        });
      }, reduce ? 0 : 200);
    }, 600);
  };

  const toggle = async (task, { silent = false } = {}) => {
    const id = task.task_id;
    const reopening = task.status === "done";
    setRow(id, { pending: true, error: null });
    try {
      const updated = reopening ? await api.reopenTask(id) : await api.completeTask(id);
      replaceTask(updated);
      setRow(id, { pending: false });
      refreshCounts();
      if (!fits(updated, list.filter, list.today)) fadeOut(id);
      if (!silent) {
        if (reopening) toast(`Task #${id} reopened.`);
        else toast(`Task #${id} done.`, { label: "Undo", onClick: () => undo(updated) });
      }
    } catch (error) {
      setRow(id, { pending: false, error, retry: () => toggle(task, { silent }) });
    }
  };

  const undo = async (task) => {
    try {
      await api.reopenTask(task.task_id);
      bumpTasks();
    } catch (error) {
      setRow(task.task_id, { error });
    }
  };

  const save = async (task, values) => {
    const patch = {};
    if (values.title !== task.title) patch.title = values.title;
    if ((values.due || null) !== (task.due || null)) patch.due = values.due || "";
    if (values.priority !== task.priority) patch.priority = values.priority;
    if ((values.notes || null) !== (task.notes || null)) patch.notes = values.notes || "";
    if (Object.keys(patch).length === 0) {
      setRow(task.task_id, { editing: false });
      setTimeout(() => moreRefs.current[task.task_id]?.focus(), 0);
      return;
    }
    const updated = await api.updateTask(task.task_id, patch);
    replaceTask(updated);
    setRow(task.task_id, { editing: false, error: null });
    refreshCounts();
    toast(`Task #${task.task_id} saved.`);
    if (!fits(updated, list.filter, list.today)) fadeOut(task.task_id);
    setTimeout(() => moreRefs.current[task.task_id]?.focus(), 0);
  };

  const add = async (values) => {
    const created = await api.addTask(values);
    toast(`Added task #${created.task_id}`);
    if (fits(created, list.filter, list.today)) bumpTasks();
    else refreshCounts();
  };

  const confirmDelete = async () => {
    const task = toDelete;
    await api.deleteTask(task.task_id);
    const tasks = list.tasks || [];
    const idx = tasks.findIndex((t) => t.task_id === task.task_id);
    const next = tasks[idx + 1] || tasks[idx - 1];
    dropTask(task.task_id);
    refreshCounts();
    toast(`Task #${task.task_id} deleted.`);
    // Focus the next row's check button, or the filter tabs if the list is now empty.
    setTimeout(() => {
      const target = next ? checkRefs.current[next.task_id] : tabRefs.current[FILTERS.findIndex((f) => f.id === filter)];
      target?.focus();
    }, 150);
  };

  const selectFilter = (id, focus = false) => {
    setParams(id === "open" ? {} : { filter: id }, { replace: true });
    setRows({});
    if (focus) tabRefs.current[FILTERS.findIndex((f) => f.id === id)]?.focus();
  };

  const onTabKey = (e, i) => {
    let next = null;
    if (e.key === "ArrowRight") next = (i + 1) % FILTERS.length;
    else if (e.key === "ArrowLeft") next = (i - 1 + FILTERS.length) % FILTERS.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = FILTERS.length - 1;
    if (next !== null) {
      e.preventDefault();
      selectFilter(FILTERS[next].id, true);
    }
  };

  const closeAdd = () => {
    setAdding(false);
    setTimeout(() => {
      const btn = addBtnRef.current?.offsetParent ? addBtnRef.current : addBtnPhoneRef.current;
      btn?.focus();
    }, 0);
  };

  const tabCount = (id) => (id === "overdue" ? list.counts?.overdue : id === "today" ? list.counts?.today : 0) || 0;

  const current = FILTERS.find((f) => f.id === filter);
  const showList = list.tasks && list.filter === filter;
  const tasks = showList ? list.tasks : null;

  return (
    <div className="page page-wide tasks">
      <PageHeader title="Tasks">
        <Button ref={addBtnRef} variant="primary" icon={Plus} onClick={() => setAdding(true)} className="hide-phone" aria-expanded={adding}>
          Add task
        </Button>
        <IconButton ref={addBtnPhoneRef} icon={Plus} label="Add task" className="show-phone" onClick={() => setAdding(true)} aria-expanded={adding} />
      </PageHeader>

      {adding ? (
        <div className="add-panel">
          <TaskForm mode="add" today={list.today} onSubmit={add} onCancel={closeAdd} />
        </div>
      ) : null}

      <div className="filter-tabs" role="tablist" aria-label="Filter tasks">
        {FILTERS.map((f, i) => (
          <button
            key={f.id}
            ref={(el) => (tabRefs.current[i] = el)}
            type="button"
            role="tab"
            id={`tab-${f.id}`}
            aria-selected={filter === f.id}
            aria-controls="task-panel"
            tabIndex={filter === f.id ? 0 : -1}
            className="filter-tab"
            onClick={() => selectFilter(f.id)}
            onKeyDown={(e) => onTabKey(e, i)}
          >
            {f.label}
            {tabCount(f.id) > 0 ? <span className="tab-count"> · {tabCount(f.id)}</span> : null}
          </button>
        ))}
      </div>

      <div role="tabpanel" id="task-panel" aria-labelledby={`tab-${filter}`} className="task-panel">
        {list.error ? (
          <Notice tone="danger" icon={AlertCircle} role="alert">
            <p>I couldn't load your tasks. {list.error.status === 503 ? "MongoDB is not reachable." : list.error.detail}</p>
            <p className="notice-actions">
              <Button variant="secondary" small onClick={() => load(filter)}>
                Try again
              </Button>
              <Link to="/status" className="text-link">
                Check Status
              </Link>
            </p>
          </Notice>
        ) : null}

        <Loading active={!tasks && !list.error} fallback={<TaskSkeleton />}>
          {tasks && tasks.length === 0 ? (
            <p className="empty-line">{current.empty}</p>
          ) : tasks ? (
            <>
              <ul className="task-list">
                {tasks.map((task) => (
                  <TaskRow
                    key={task.task_id}
                    ref={(el) => (checkRefs.current[task.task_id] = el)}
                    moreRef={(el) => (moreRefs.current[task.task_id] = el)}
                    task={task}
                    today={list.today}
                    state={rows[task.task_id]}
                    onToggle={() => toggle(task)}
                    onEdit={() => setRow(task.task_id, { editing: true, error: null })}
                    onCancelEdit={() => {
                      setRow(task.task_id, { editing: false });
                      setTimeout(() => moreRefs.current[task.task_id]?.focus(), 0);
                    }}
                    onSave={(values) => save(task, values)}
                    onDelete={() => setToDelete(task)}
                    onRetry={rows[task.task_id]?.retry}
                  />
                ))}
              </ul>
              {tasks.length >= LIMIT ? <p className="list-note">Showing the first {LIMIT}.</p> : null}
            </>
          ) : null}
        </Loading>
      </div>

      <ConfirmDialog
        open={!!toDelete}
        title={toDelete ? `Delete task #${toDelete.task_id}?` : ""}
        body={
          toDelete ? (
            <p>
              <span className="dialog-quote">{toDelete.title}</span> will be removed for good. This can't be undone.
            </p>
          ) : null
        }
        confirmLabel="Delete task"
        onConfirm={confirmDelete}
        onClose={() => setToDelete(null)}
      />
    </div>
  );
}
