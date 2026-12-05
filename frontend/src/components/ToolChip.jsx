import { useId, useState } from "react";
import { AlertCircle, Check, ChevronDown, List, Pencil, Plus, Wrench } from "lucide-react";
import { pretty, toolSummary } from "../lib/chat.js";

const TOOL_ICON = { add_task: Plus, list_tasks: List, complete_task: Check, update_task: Pencil };

/** One tool action Irin took, as a chip that expands to show name, arguments and result (DESIGN.md 9.11). */
export default function ToolChip({ tool }) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const { text, error } = toolSummary(tool);
  const Icon = error ? AlertCircle : TOOL_ICON[tool.name] || Wrench;
  return (
    <div className="tool">
      <button
        type="button"
        className={`tool-chip${error ? " is-error" : ""}`}
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((o) => !o)}
      >
        <Icon size={16} strokeWidth={1.75} aria-hidden="true" />
        <span>{text}</span>
        <ChevronDown size={16} strokeWidth={1.75} aria-hidden="true" className="tool-chevron" />
      </button>
      {open ? (
        <div className="tool-panel" id={panelId} tabIndex={0} role="group" aria-label={`Details: ${text}`}>
          <p className="tool-label">Tool</p>
          <pre className="tool-code">{tool.name}</pre>
          <p className="tool-label">Arguments</p>
          <pre className="tool-code">{pretty(tool.arguments)}</pre>
          <p className="tool-label">Result</p>
          <pre className="tool-code">{pretty(tool.result)}</pre>
        </div>
      ) : null}
    </div>
  );
}
