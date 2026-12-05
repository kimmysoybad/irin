// Turns the saved chat messages (user / assistant / tool) into display turns.
//
// Every run of assistant and tool messages between two user messages becomes one Irin turn:
// the tool calls (each paired with its result) followed by the reply text.

function parseResult(content) {
  if (content === null || content === undefined) return null;
  if (typeof content !== "string") return content;
  try {
    return JSON.parse(content);
  } catch {
    return content;
  }
}

export function groupMessages(messages) {
  const turns = [];
  let irin = null;
  let waiting = []; // tool calls not yet answered, in order

  const closeIrin = () => {
    irin = null;
    waiting = [];
  };

  for (const m of messages) {
    if (m.role === "user") {
      closeIrin();
      turns.push({ key: `u${m.seq ?? m.localId}`, side: "user", text: m.content, at: m.created_at, seq: m.seq, failed: m.failed, localId: m.localId });
      continue;
    }
    if (!irin) {
      irin = { key: `i${m.seq}`, side: "irin", tools: [], text: "", at: m.created_at, seq: m.seq };
      turns.push(irin);
    }
    if (m.role === "assistant") {
      for (const call of m.tool_calls || []) {
        const tool = { name: call.name, arguments: call.arguments ?? {}, result: undefined };
        irin.tools.push(tool);
        waiting.push(tool);
      }
      if (m.content && m.content.trim()) {
        irin.text = irin.text ? `${irin.text}\n\n${m.content}` : m.content;
        irin.at = m.created_at;
      }
    } else if (m.role === "tool") {
      const idx = waiting.findIndex((t) => t.name === m.tool_name);
      const result = parseResult(m.content);
      if (idx >= 0) {
        waiting[idx].result = result;
        waiting.splice(idx, 1);
      } else {
        irin.tools.push({ name: m.tool_name || "tool", arguments: {}, result });
      }
    }
  }
  return turns;
}

const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

/** {text, error} summary of one tool call for its chip (DESIGN.md 9.11). */
export function toolSummary(tool) {
  const r = tool.result;
  const id = (obj) => (obj && obj.task_id !== undefined ? `#${obj.task_id}` : "");
  if (r && typeof r === "object" && !Array.isArray(r) && r.error) {
    const argId = tool.arguments?.task_id !== undefined ? ` #${tool.arguments.task_id}` : "";
    const verb = {
      add_task: "Couldn't add the task",
      list_tasks: "Couldn't list tasks",
      complete_task: `Couldn't complete task${argId}`,
      update_task: `Couldn't update task${argId}`,
    }[tool.name];
    return { text: verb || `${tool.name} failed`, error: true };
  }
  try {
    if (tool.name === "add_task" && r?.added) return { text: `Added task ${id(r.added)}`.trim(), error: false };
    if (tool.name === "list_tasks" && Array.isArray(r?.tasks)) {
      return { text: r.tasks.length ? `Listed ${plural(r.tasks.length, "task", "tasks")}` : "No tasks found", error: false };
    }
    if (tool.name === "complete_task" && r?.completed) return { text: `Completed task ${id(r.completed)}`.trim(), error: false };
    if (tool.name === "update_task" && r?.updated) return { text: `Updated task ${id(r.updated)}`.trim(), error: false };
  } catch {
    /* fall through */
  }
  return { text: `Ran ${tool.name}`, error: false };
}

export function pretty(value) {
  if (value === undefined) return "(no result)";
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
}
