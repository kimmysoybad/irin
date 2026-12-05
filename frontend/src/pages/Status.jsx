import { useEffect, useId } from "react";
import { Link } from "react-router";
import { AlertCircle, RefreshCw } from "lucide-react";
import { useApp } from "../state/AppState.jsx";
import { formatTime, plural } from "../lib/format.js";
import { Button, Notice, PageHeader, SetupBanner, StatusWord } from "../components/ui.jsx";

function Row({ name, kind, word, detail, children }) {
  return (
    <li className="status-row">
      <div className="status-main">
        <span className="status-name">{name}</span>
        <StatusWord kind={kind}>{word}</StatusWord>
      </div>
      {detail || children ? <div className="status-detail">{detail}{children}</div> : null}
    </li>
  );
}

export default function Status() {
  const { status, refreshStatus } = useApp();
  const listTitle = useId();
  const d = status.data;
  const checking = !d && status.loading;
  const unreachable = !d && status.error;

  useEffect(() => {
    refreshStatus();
  }, [refreshStatus]);

  const mongoUp = d?.mongodb?.up;
  const ollama = d?.ollama || {};
  const cal = d?.calendar || {};
  const weather = d?.weather || {};
  const brief = d?.brief || {};
  const known = d && mongoUp; // settings are known only when MongoDB is up

  const rows = [];
  if (checking || unreachable) {
    for (const name of ["MongoDB", "Ollama", "Model", "Calendar", "Weather", "Morning brief"]) {
      rows.push(<Row key={name} name={name} kind={checking ? "checking" : "unknown"} />);
    }
  } else {
    rows.push(
      <Row key="mongo" name="MongoDB" kind={mongoUp ? "up" : "down"} detail={mongoUp ? null : "Irin can't save or load anything until it's back."} />,
      <Row key="ollama" name="Ollama" kind={ollama.up ? "up" : "down"} detail={ollama.up ? null : "Start Ollama on this PC."} />,
    );
    if (!known) {
      rows.push(<Row key="model" name="Model" kind="unknown" detail="Unknown while MongoDB is down." />);
    } else if (!ollama.model) {
      rows.push(
        <Row key="model" name="Model" kind="notset">
          <Link to="/settings#model" className="text-link">
            Choose a model in Settings
          </Link>
        </Row>,
      );
    } else {
      const pulled = ollama.model_pulled;
      rows.push(
        <Row
          key="model"
          name="Model"
          kind={pulled === true ? "ready" : pulled === false ? "notpulled" : "unknown"}
          detail={
            <>
              <span className="mono wrap-anywhere">{ollama.model}</span>
              {pulled === false ? " is not pulled in Ollama. Pull it, or pick another model in Settings." : ""}
              {pulled === null ? " (can't check while Ollama is down)" : ""}
            </>
          }
        />,
      );
    }
    if (!known) {
      rows.push(<Row key="cal" name="Calendar" kind="unknown" />, <Row key="weather" name="Weather" kind="unknown" />);
    } else {
      rows.push(
        <Row key="cal" name="Calendar" kind={cal.configured ? "up" : "notset"} word={cal.configured ? `Set: ${plural(cal.count, "calendar", "calendars")}` : "Not set"}>
          {!cal.configured ? (
            <Link to="/settings#calendars" className="text-link">
              Add a calendar in Settings
            </Link>
          ) : null}
        </Row>,
        <Row key="weather" name="Weather" kind={weather.configured ? "up" : "notset"} word={weather.configured ? `Set: ${[weather.place, weather.country].map((s) => (s || "").trim()).filter(Boolean).join(", ") || "a place"}` : "Not set"}>
          {!weather.configured ? (
            <Link to="/settings#location" className="text-link">
              Choose a location in Settings
            </Link>
          ) : null}
        </Row>,
      );
    }
    rows.push(
      <Row
        key="brief"
        name="Morning brief"
        kind={known ? (brief.today_exists ? "up" : "notset") : "unknown"}
        word={known ? (brief.today_exists ? "Written today" : "Not written yet today") : undefined}
        detail={known ? `Every day at ${brief.time}, ${brief.timezone}` : null}
      />,
    );
  }

  return (
    <div className="page page-narrow status">
      <PageHeader
        title="Status"
        sub={status.checkedAt ? <p className="page-sub">Checked at {formatTime(status.checkedAt.toISOString(), d?.brief?.timezone)}</p> : null}
      >
        <Button icon={RefreshCw} onClick={refreshStatus} loading={status.loading} loadingText="Checking…">
          Check again
        </Button>
      </PageHeader>

      <SetupBanner missing={d?.setup_missing} />

      {unreachable ? (
        <Notice tone="danger" icon={AlertCircle} role="alert">
          <p>Irin's server didn't answer. {status.error.detail}</p>
        </Notice>
      ) : null}

      <h2 id={listTitle} className="visually-hidden">
        Services
      </h2>
      <ul className="sheet status-list" aria-labelledby={listTitle} aria-busy={checking || undefined}>
        {rows}
      </ul>
    </div>
  );
}
