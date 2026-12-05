// Thin client for the Irin API (same origin, under /api).
//
// Rules from team/API.md:
// - Every request sends `Content-Type: application/json`; state-changing requests with no
//   body send `{}` (otherwise the API answers 415).
// - No client-side timeout: chat and regenerate can take minutes (nginx allows 900 s).
// - Errors are thrown as ApiError with the server's `detail` and, for settings, `field`.
// - Never log request bodies: they can hold a secret calendar link.

export class ApiError extends Error {
  constructor(status, detail, field = null, unreachable = false) {
    super(detail);
    this.status = status;
    this.detail = detail;
    this.field = field;
    // True when nginx answered 502/503/504 itself (no JSON from the API): the backend is down.
    this.unreachable = unreachable;
  }
}

function detailText(detail, status) {
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail) && detail.length) {
    // 422 shape: [{loc: [...], msg: "..."}]. The input is never echoed.
    return detail
      .map((d) => {
        const where = (d.loc || []).filter((p) => p !== "body" && p !== "query").join(".");
        return where ? `${where}: ${d.msg}` : d.msg;
      })
      .join("; ");
  }
  if (status === 502 || status === 504) return "The server could not be reached.";
  return `Request failed (HTTP ${status}).`;
}

async function request(method, path, body) {
  const init = {
    method,
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    credentials: "same-origin",
  };
  if (method !== "GET") init.body = JSON.stringify(body ?? {});
  let res;
  try {
    res = await fetch(`/api${path}`, init);
  } catch {
    throw new ApiError(0, "Irin's server is not reachable. Is Docker running?");
  }
  let data = null;
  const text = await res.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }
  if (!res.ok) {
    const unreachable = [502, 503, 504].includes(res.status) && data?.detail === undefined;
    throw new ApiError(res.status, detailText(data?.detail, res.status), data?.field ?? null, unreachable);
  }
  return data;
}

const q = (params) => {
  const s = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null) s.set(k, String(v));
  const str = s.toString();
  return str ? `?${str}` : "";
};

export const api = {
  status: () => request("GET", "/status"),

  brief: () => request("GET", "/brief"),
  regenerateBrief: () => request("POST", "/brief/regenerate"),

  chatHistory: (beforeSeq, limit = 200) => request("GET", `/chat${q({ limit, before_seq: beforeSeq })}`),
  chatSend: (message) => request("POST", "/chat", { message }),
  chatReset: () => request("POST", "/chat/reset"),

  tasks: (filter = "open", limit = 200) => request("GET", `/tasks${q({ filter, limit })}`),
  addTask: (task) => request("POST", "/tasks", task),
  updateTask: (id, patch) => request("PATCH", `/tasks/${id}`, patch),
  completeTask: (id) => request("POST", `/tasks/${id}/complete`),
  reopenTask: (id) => request("POST", `/tasks/${id}/reopen`),
  deleteTask: (id) => request("DELETE", `/tasks/${id}`),

  settings: () => request("GET", "/settings"),
  saveSettings: (patch) => request("PATCH", "/settings", patch),
  resetSettings: (fields) => request("POST", "/settings/reset", fields === "all" ? { all: true } : { fields }),
  addCalendar: (url, label) => request("POST", "/settings/calendars", { url, label }),
  updateCalendar: (id, patch) => request("PATCH", `/settings/calendars/${encodeURIComponent(id)}`, patch),
  removeCalendar: (id) => request("DELETE", `/settings/calendars/${encodeURIComponent(id)}`),
  testCalendar: (payload) => request("POST", "/settings/calendars/test", payload),
  places: (name) => request("GET", `/settings/places${q({ q: name })}`),
  models: () => request("GET", "/settings/models"),
  timezones: () => request("GET", "/settings/timezones"),
};

// Tools whose results change tasks: after a chat turn that ran one, task lists refetch.
export const TASK_CHANGING_TOOLS = new Set(["add_task", "complete_task", "update_task"]);
