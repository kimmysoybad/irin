import { forwardRef, useEffect, useId, useState } from "react";
import { Link } from "react-router";
import { AlertCircle, Compass, Loader2, XCircle } from "lucide-react";

export const ICON = { size: 20, strokeWidth: 1.75, "aria-hidden": true };
export const ICON_SM = { size: 16, strokeWidth: 1.75, "aria-hidden": true };

/** Button: variant = primary | secondary | ghost | danger | danger-outline. */
export const Button = forwardRef(function Button(
  { variant = "secondary", icon: Icon, loading = false, loadingText, children, className = "", disabled, type = "button", block, small, ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      className={`btn btn-${variant}${block ? " btn-block" : ""}${small ? " btn-small" : ""} ${className}`}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...rest}
    >
      {loading ? <Spinner /> : Icon ? <Icon {...ICON} /> : null}
      <span>{loading && loadingText ? loadingText : children}</span>
    </button>
  );
});

/** Icon-only button with an accessible name and a visible tooltip on hover and focus. */
export const IconButton = forwardRef(function IconButton({ icon: Icon, label, className = "", tooltip = true, ...rest }, ref) {
  return (
    <button ref={ref} type="button" className={`icon-btn ${className}`} aria-label={label} data-tip={tooltip ? label : undefined} {...rest}>
      <Icon {...ICON} />
    </button>
  );
});

export function Spinner({ size = 16 }) {
  return <Loader2 className="spinner" size={size} strokeWidth={1.75} aria-hidden="true" />;
}

/** Shows children only after `delay` ms, then keeps them at least `min` ms (DESIGN.md 9.18). */
export function useDelayedFlag(active, delay = 300, min = 300) {
  const [shown, setShown] = useState(false);
  const [since, setSince] = useState(0);
  useEffect(() => {
    if (active && !shown) {
      const t = setTimeout(() => {
        setShown(true);
        setSince(Date.now());
      }, delay);
      return () => clearTimeout(t);
    }
    if (!active && shown) {
      const left = Math.max(0, min - (Date.now() - since));
      const t = setTimeout(() => setShown(false), left);
      return () => clearTimeout(t);
    }
    return undefined;
  }, [active, shown, since, delay, min]);
  return shown;
}

export function SkeletonLines({ lines = 5, label = "Loading" }) {
  return (
    <div className="skeleton-block" aria-busy="true">
      <span className="visually-hidden" role="status">
        {label}
      </span>
      {Array.from({ length: lines }, (_, i) => (
        <span key={i} className="skeleton-line" style={i === lines - 1 ? { width: "60%" } : undefined} />
      ))}
    </div>
  );
}

/** Loading wrapper: nothing for the first 300 ms, then a skeleton. */
export function Loading({ active, children, fallback }) {
  const shown = useDelayedFlag(active);
  if (!active && !shown) return children;
  return shown ? fallback : null;
}

export function Tag({ tone = "plain", icon: Icon, children, className = "" }) {
  return (
    <span className={`tag tag-${tone} ${className}`}>
      {Icon ? <Icon size={14} strokeWidth={1.75} aria-hidden="true" /> : null}
      <span>{children}</span>
    </span>
  );
}

/** Status word with a dot or icon. kind = up | down | notset | checking | ready | notpulled. */
export function StatusWord({ kind, children }) {
  const word =
    children ??
    { up: "Up", down: "Down", notset: "Not set", checking: "Checking…", ready: "Ready", notpulled: "Not pulled", unknown: "Unknown" }[kind];
  return (
    <span className={`status-word status-${kind}`}>
      {kind === "down" ? <XCircle size={16} strokeWidth={1.75} aria-hidden="true" /> : <span className="status-dot" aria-hidden="true" />}
      <span>{word}</span>
    </span>
  );
}

/** Inline notice line. tone = info | warning | danger | success. */
export function Notice({ tone = "info", icon: Icon, children, role, className = "", live }) {
  return (
    <div className={`notice notice-${tone} ${className}`} role={role} aria-live={live}>
      {Icon ? <Icon size={16} strokeWidth={1.75} aria-hidden="true" className="notice-icon" /> : null}
      <div className="notice-body">{children}</div>
    </div>
  );
}

export function ErrorLine({ id, children }) {
  if (!children) return null;
  return (
    <p className="field-error" id={id}>
      <AlertCircle size={16} strokeWidth={1.75} aria-hidden="true" />
      <span>{children}</span>
    </p>
  );
}

/** Label, helper, control, error: the order from DESIGN.md 9.3. `children` is a render function. */
export function Field({ label, helper, error, children, action, className = "", labelFor }) {
  const autoId = useId();
  const id = labelFor || `f${autoId}`;
  const helpId = helper ? `${id}-help` : undefined;
  const errId = error ? `${id}-err` : undefined;
  const describedBy = [helpId, errId].filter(Boolean).join(" ") || undefined;
  return (
    <div className={`field ${className}`}>
      <div className="field-head">
        <label htmlFor={id} className="field-label">
          {label}
        </label>
        {action}
      </div>
      {helper ? (
        <p className="field-help" id={helpId}>
          {helper}
        </p>
      ) : null}
      {children({ id, "aria-describedby": describedBy, "aria-invalid": error ? "true" : undefined })}
      <ErrorLine id={errId}>{error}</ErrorLine>
    </div>
  );
}

const MISSING_TEXT = { model: "a model", timezone: "your time zone", location: "a location for the weather" };
const MISSING_ANCHOR = { model: "#model", timezone: "#time", location: "#location" };

function joinList(items) {
  if (items.length <= 1) return items.join("");
  return `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`;
}

/** "Finish setting up Irin" (DESIGN.md 9.19). Hidden until known, and when setup is done. */
export function SetupBanner({ missing }) {
  const headingId = useId();
  if (!missing || missing.length === 0) return null;
  const order = ["timezone", "location", "model"];
  const first = order.find((m) => missing.includes(m)) || missing[0];
  const items = missing.map((m) => MISSING_TEXT[m] || m);
  return (
    <section className="setup-banner" aria-labelledby={headingId}>
      <Compass size={20} strokeWidth={1.75} aria-hidden="true" className="setup-icon" />
      <div className="setup-text">
        <h2 id={headingId} className="setup-title">
          Finish setting up Irin
        </h2>
        <p>Still needed: {joinList(items)}.</p>
      </div>
      <Link className="btn btn-primary setup-action" to={`/settings${MISSING_ANCHOR[first] || ""}`}>
        <span>Open Settings</span>
      </Link>
    </section>
  );
}

export function PageHeader({ title, children, titleRef, sub }) {
  return (
    <header className="page-header">
      <div className="page-header-text">
        <h1 className="page-title" tabIndex={-1} ref={titleRef} data-page-title>
          {title}
        </h1>
        {sub}
      </div>
      {children ? <div className="page-actions">{children}</div> : null}
    </header>
  );
}
