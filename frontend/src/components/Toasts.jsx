import { useEffect, useRef, useState } from "react";
import { CheckCircle2, X } from "lucide-react";
import { useApp } from "../state/AppState.jsx";

/** One toast: 5 s, or 8 s with an action. The timer pauses on hover and focus (DESIGN.md 9.14). */
function Toast({ toast, onDismiss }) {
  const [paused, setPaused] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const left = useRef(toast.action ? 8000 : 5000);
  const started = useRef(Date.now());

  useEffect(() => {
    if (paused || leaving) return undefined;
    started.current = Date.now();
    const t = setTimeout(() => setLeaving(true), left.current);
    return () => {
      clearTimeout(t);
      left.current -= Date.now() - started.current;
    };
  }, [paused, leaving]);

  useEffect(() => {
    if (!leaving) return undefined;
    const t = setTimeout(() => onDismiss(toast.id), 120);
    return () => clearTimeout(t);
  }, [leaving, onDismiss, toast.id]);

  return (
    <div
      className={`toast${leaving ? " is-leaving" : ""}`}
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
    >
      <CheckCircle2 size={20} strokeWidth={1.75} aria-hidden="true" className="toast-icon" />
      <span className="toast-text">{toast.text}</span>
      {toast.action ? (
        <button
          type="button"
          className="toast-action"
          onClick={() => {
            toast.action.onClick();
            setLeaving(true);
          }}
        >
          {toast.action.label}
        </button>
      ) : null}
      <button type="button" className="icon-btn toast-close" aria-label="Dismiss" onClick={() => setLeaving(true)}>
        <X size={16} strokeWidth={1.75} aria-hidden="true" />
      </button>
    </div>
  );
}

export default function Toasts() {
  const { toasts, dismissToast } = useApp();
  return (
    <div className="toasts" role="status" aria-live="polite">
      {toasts.map((t) => (
        <Toast key={t.id} toast={t} onDismiss={dismissToast} />
      ))}
    </div>
  );
}
