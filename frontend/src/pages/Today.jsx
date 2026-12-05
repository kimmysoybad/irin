import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { AlertCircle, ArrowRight, Info, RefreshCw } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../state/AppState.jsx";
import { formatDateline, formatTime } from "../lib/format.js";
import { Button, Loading, Notice, SetupBanner, SkeletonLines } from "../components/ui.jsx";

export default function Today() {
  const { timezone, refreshStatus } = useApp();
  const [state, setState] = useState({ loading: true, error: null, data: null });
  const [regen, setRegen] = useState({ pending: false, error: null, fresh: 0 });
  const mounted = useRef(true);
  useEffect(() => () => {
    mounted.current = false;
  }, []);

  const load = useCallback(async () => {
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      const data = await api.brief();
      if (mounted.current) setState({ loading: false, error: null, data });
    } catch (error) {
      if (mounted.current) setState((s) => ({ ...s, loading: false, error }));
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const regenerate = async () => {
    setRegen((r) => ({ ...r, pending: true, error: null }));
    try {
      const res = await api.regenerateBrief();
      if (!mounted.current) return;
      setState((s) => ({ ...s, data: { ...(s.data || {}), date: res.date, brief: res.brief } }));
      setRegen((r) => ({ pending: false, error: null, fresh: r.fresh + 1 }));
      refreshStatus();
    } catch (error) {
      if (mounted.current) setRegen((r) => ({ ...r, pending: false, error }));
    }
  };

  const data = state.data;
  const brief = data?.brief;
  const date = brief?.date || data?.date;
  const emptyText = brief && !(brief.text || "").trim();
  const isFallback = brief?.source === "fallback";
  const madeAt = brief ? formatTime(brief.created_at, timezone) : "";

  let body;
  if (state.error && !data) {
    body = (
      <div className="letter-state">
        <Notice tone="danger" icon={AlertCircle} role="alert">
          <p>I couldn't load today's brief. {state.error.status === 503 ? "MongoDB is not reachable." : state.error.detail}</p>
          <p className="notice-actions">
            <Button variant="secondary" small onClick={load}>
              Try again
            </Button>
            <Link to="/status" className="text-link">
              Check Status
            </Link>
          </p>
        </Notice>
      </div>
    );
  } else if (data && !brief) {
    body = (
      <div className="letter-empty">
        <p className="letter-empty-title">No brief yet for today.</p>
        <p className="letter-empty-sub">I can write it now. It takes up to a minute.</p>
        {regen.pending ? (
          <Notice tone="info" icon={Info} live="polite">
            Writing a fresh brief. This can take up to a minute.
          </Notice>
        ) : null}
        {regen.error ? <RegenError error={regen.error} onRetry={regenerate} /> : null}
        <Button variant="primary" onClick={regenerate} loading={regen.pending} loadingText="Writing…">
          Write today's brief
        </Button>
      </div>
    );
  } else if (brief) {
    body = (
      <>
        <div className="letter-notes" aria-live="polite">
          {regen.pending ? (
            <Notice tone="info" icon={Info}>
              Writing a fresh brief. This can take up to a minute.
            </Notice>
          ) : null}
        </div>
        {regen.error ? <RegenError error={regen.error} onRetry={regenerate} keep /> : null}
        {isFallback && !emptyText ? (
          <Notice tone="warning" icon={Info} className="fallback-note">
            <p className="aside">
              This is the plain version. The model wasn't reachable when it was written.{" "}
              <button type="button" className="text-link inline-btn" onClick={regenerate} disabled={regen.pending}>
                Regenerate
              </button>
            </p>
          </Notice>
        ) : null}
        {emptyText ? (
          <Notice tone="danger" icon={AlertCircle}>
            <p>Today's brief came back empty. Try writing it again.</p>
          </Notice>
        ) : (
          <div className={`brief-text${regen.pending ? " is-pending" : ""}${regen.fresh ? " is-fresh" : ""}`} aria-busy={regen.pending || undefined} key={regen.fresh}>
            {brief.text}
          </div>
        )}
        <footer className="letter-foot">
          <p className="letter-meta">
            {madeAt ? `Written at ${madeAt}` : "Written today"}
            {isFallback ? " (plain version)" : brief.model ? (
              <>
                {" "}
                with <span className="mono">{brief.model}</span>
              </>
            ) : null}
          </p>
          <Button variant="secondary" icon={RefreshCw} onClick={regenerate} loading={regen.pending} loadingText="Writing…" className="regen-btn">
            Regenerate
          </Button>
        </footer>
      </>
    );
  }

  const missing = data?.setup_missing;

  return (
    <div className="page page-narrow today">
      <SetupBanner missing={missing} />
      <p className="eyebrow">Today</p>
      <h1 className="dateline" tabIndex={-1} data-page-title>
        {date ? formatDateline(date) : <span className="visually-hidden">Today</span>}
        {!date && state.loading ? <span className="skeleton-line dateline-skeleton" aria-hidden="true" /> : null}
      </h1>
      <article className="letter" aria-label="Today's brief">
        <Loading active={state.loading && !data} fallback={<SkeletonLines lines={5} label="Loading today's brief" />}>
          {body}
        </Loading>
      </article>
      <p className="today-links">
        <Link to="/chat" className="text-link">
          Ask Irin <ArrowRight size={16} strokeWidth={1.75} aria-hidden="true" />
        </Link>
        <Link to="/tasks" className="text-link">
          See your tasks <ArrowRight size={16} strokeWidth={1.75} aria-hidden="true" />
        </Link>
      </p>
    </div>
  );
}

function RegenError({ error, onRetry, keep }) {
  return (
    <Notice tone="danger" icon={AlertCircle} role="alert">
      <p>
        {keep ? "Couldn't write a new brief. Your previous one is still here." : "Couldn't write the brief."}
        {error?.status === 503 ? " MongoDB is not reachable." : ""}
      </p>
      <p className="notice-actions">
        <Button variant="secondary" small onClick={onRetry}>
          Try again
        </Button>
        <Link to="/status" className="text-link">
          Check Status
        </Link>
      </p>
    </Notice>
  );
}

