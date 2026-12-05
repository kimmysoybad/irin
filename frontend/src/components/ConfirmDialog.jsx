import { useEffect, useId, useRef, useState } from "react";
import { AlertCircle } from "lucide-react";
import { Button } from "./ui.jsx";

/**
 * Confirm dialog (DESIGN.md 9.13): native <dialog> with showModal(), focus starts on Cancel,
 * Escape and a scrim click cancel, focus returns to the opener. The confirm action is async;
 * while it runs both buttons are disabled; an error keeps the dialog open.
 */
export default function ConfirmDialog({ open, title, body, confirmLabel, confirmingLabel = "Deleting…", tone = "danger", onConfirm, onClose }) {
  const ref = useRef(null);
  const cancelRef = useRef(null);
  const opener = useRef(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [closing, setClosing] = useState(false);
  const titleId = useId();
  const bodyId = useId();

  useEffect(() => {
    const dlg = ref.current;
    if (!dlg) return;
    if (open && !dlg.open) {
      opener.current = document.activeElement;
      setError(null);
      setBusy(false);
      setClosing(false);
      dlg.showModal();
      cancelRef.current?.focus();
    }
  }, [open]);

  const finish = () => {
    const dlg = ref.current;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const done = () => {
      setClosing(false);
      if (dlg?.open) dlg.close();
      const back = opener.current;
      onClose?.();
      if (back && document.contains(back)) back.focus();
    };
    if (reduce) return done();
    setClosing(true);
    setTimeout(done, 120);
  };

  const cancel = () => {
    if (!busy) finish();
  };

  const confirm = async () => {
    setBusy(true);
    setError(null);
    try {
      await onConfirm();
      setBusy(false);
      finish();
    } catch (e) {
      setBusy(false);
      setError(e?.detail || e?.message || "That didn't work. Try again.");
    }
  };

  return (
    <dialog
      ref={ref}
      className={`dialog${closing ? " is-closing" : ""}`}
      aria-labelledby={titleId}
      aria-describedby={bodyId}
      onCancel={(e) => {
        e.preventDefault();
        cancel();
      }}
      onClick={(e) => {
        if (e.target === ref.current) cancel();
      }}
    >
      <div className="dialog-panel">
        <h2 id={titleId} className="dialog-title">
          {title}
        </h2>
        <div id={bodyId} className="dialog-body">
          {body}
        </div>
        {error ? (
          <p className="field-error dialog-error" role="alert">
            <AlertCircle size={16} strokeWidth={1.75} aria-hidden="true" />
            <span>{error}</span>
          </p>
        ) : null}
        <div className="dialog-actions">
          <Button ref={cancelRef} variant="secondary" onClick={cancel} disabled={busy}>
            Cancel
          </Button>
          <Button variant={tone === "danger" ? "danger" : "primary"} onClick={confirm} loading={busy} loadingText={confirmingLabel}>
            {confirmLabel}
          </Button>
        </div>
      </div>
    </dialog>
  );
}
