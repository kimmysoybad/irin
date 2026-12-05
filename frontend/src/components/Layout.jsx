import { useEffect, useRef } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import { Activity, ListChecks, MessageCircle, SlidersHorizontal, Sun } from "lucide-react";
import { useApp } from "../state/AppState.jsx";
import Toasts from "./Toasts.jsx";

const NAV = [
  { to: "/", label: "Today", icon: Sun, end: true },
  { to: "/chat", label: "Chat", icon: MessageCircle },
  { to: "/tasks", label: "Tasks", icon: ListChecks },
  { to: "/status", label: "Status", icon: Activity },
  { to: "/settings", label: "Settings", icon: SlidersHorizontal },
];

/** The quiet health line at the foot of the rail. Hidden while health is loading. */
function HealthLine() {
  const { status } = useApp();
  const d = status.data;
  if (!d && status.loading) return null;
  let text = "All good";
  let ok = true;
  let tone = "is-ok";
  if (!d) {
    text = "Can't reach Irin";
    ok = false;
  } else if (!d.mongodb?.up) {
    text = "MongoDB is down";
    ok = false;
  } else if (!d.ollama?.up) {
    text = "Ollama is down";
    ok = false;
  } else if (d.ollama?.model && d.ollama?.model_pulled === false) {
    text = "Model not pulled";
    ok = false;
  } else if (d.setup_complete === false) {
    text = "Setup not finished";
    tone = "is-warn";
  }
  if (!ok) tone = "is-bad";
  return (
    <Link to="/status" className={`health-line ${tone}`}>
      <span className="status-dot" aria-hidden="true" />
      <span>{text}</span>
    </Link>
  );
}

/** Hide the phone tab bar while the on-screen keyboard is open (DESIGN.md 8.2). */
function useKeyboardFlag() {
  useEffect(() => {
    const vv = window.visualViewport;
    if (!vv) return undefined;
    const update = () => {
      const open = window.innerHeight - vv.height > 150;
      document.documentElement.classList.toggle("keyboard-open", open);
    };
    vv.addEventListener("resize", update);
    return () => vv.removeEventListener("resize", update);
  }, []);
}

export default function Layout() {
  const location = useLocation();
  const first = useRef(true);
  useKeyboardFlag();

  // On route change, move focus to the page <h1> (DESIGN.md section 10).
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    if (location.hash) return; // anchor links scroll to their section instead
    const h1 = document.querySelector("[data-page-title]");
    if (h1) h1.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }, [location.pathname]); // eslint-disable-line react-hooks/exhaustive-deps

  const page = location.pathname.split("/")[1] || "today";

  return (
    <div className={`app page-${page}`}>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <nav className="nav" aria-label="Main">
        <Link to="/" className="wordmark">
          Irin
        </Link>
        <ul className="nav-list">
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <li key={to}>
              <NavLink to={to} end={end} className="nav-item">
                <span className="nav-icon">
                  <Icon size={20} strokeWidth={1.75} aria-hidden="true" />
                </span>
                <span className="nav-label">{label}</span>
              </NavLink>
            </li>
          ))}
        </ul>
        <div className="nav-foot">
          <HealthLine />
        </div>
      </nav>
      <main id="main" className="main" tabIndex={-1}>
        <div className="route" key={location.pathname}>
          <Outlet />
        </div>
      </main>
      <Toasts />
    </div>
  );
}
