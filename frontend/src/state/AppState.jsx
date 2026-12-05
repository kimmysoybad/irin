import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api, TASK_CHANGING_TOOLS } from "../api.js";
import { toolSummary } from "../lib/chat.js";

// App-wide state that must outlive a page:
// - status (health line, setup banner, configured time zone),
// - the chat conversation and its pending reply (so leaving Chat mid-reply keeps Send disabled),
// - a task-list version that bumps after any change (chat tools included), so Tasks refetches,
// - toasts.

const AppContext = createContext(null);

export function useApp() {
  return useContext(AppContext);
}

let localIds = 0;

export function AppProvider({ children }) {
  /* ---------- status ---------- */
  const [status, setStatus] = useState({ data: null, error: null, loading: true, checkedAt: null });
  const statusReq = useRef(0);
  const refreshStatus = useCallback(async () => {
    const id = ++statusReq.current;
    setStatus((s) => ({ ...s, loading: true }));
    try {
      const data = await api.status();
      if (id === statusReq.current) setStatus({ data, error: null, loading: false, checkedAt: new Date() });
    } catch (error) {
      if (id === statusReq.current) setStatus((s) => ({ data: s.data, error, loading: false, checkedAt: new Date() }));
    }
  }, []);
  useEffect(() => {
    refreshStatus();
    const t = setInterval(refreshStatus, 60000);
    return () => clearInterval(t);
  }, [refreshStatus]);

  const timezone = status.data?.brief?.timezone || null;
  const today = status.data?.brief?.today || null;

  /* ---------- tasks version ---------- */
  const [tasksVersion, setTasksVersion] = useState(0);
  const bumpTasks = useCallback(() => setTasksVersion((v) => v + 1), []);

  /* ---------- toasts ---------- */
  const [toasts, setToasts] = useState([]);
  const toast = useCallback((text, action) => {
    const id = ++localIds;
    setToasts((list) => [...list, { id, text, action }].slice(-2));
    return id;
  }, []);
  const dismissToast = useCallback((id) => setToasts((list) => list.filter((t) => t.id !== id)), []);

  /* ---------- chat ---------- */
  const [chat, setChat] = useState({
    messages: [],
    hasMore: false,
    loaded: false,
    loading: false,
    loadError: null,
    pending: false,
    error: null, // {status, detail, text}
    announcement: "",
  });
  const chatRef = useRef(chat);
  chatRef.current = chat;

  const announce = (text) => setChat((c) => ({ ...c, announcement: text }));

  const loadChat = useCallback(async () => {
    setChat((c) => ({ ...c, loading: true, loadError: null }));
    try {
      const data = await api.chatHistory();
      setChat((c) => {
        // Keep a failed (unsaved) bubble at the end, if any.
        const failed = c.messages.filter((m) => m.failed);
        return { ...c, messages: [...data.messages, ...failed], hasMore: data.has_more, loaded: true, loading: false };
      });
    } catch (error) {
      setChat((c) => ({ ...c, loading: false, loadError: error }));
    }
  }, []);

  const loadEarlier = useCallback(async () => {
    const first = chatRef.current.messages.find((m) => m.seq);
    if (!first) return;
    const data = await api.chatHistory(first.seq);
    setChat((c) => ({ ...c, messages: [...data.messages, ...c.messages], hasMore: data.has_more }));
  }, []);

  const sendChat = useCallback(
    async (text) => {
      if (chatRef.current.pending) return false;
      const localId = `l${++localIds}`;
      const optimistic = { localId, role: "user", content: text, created_at: new Date().toISOString() };
      setChat((c) => ({
        ...c,
        messages: [...c.messages.filter((m) => !m.failed), optimistic],
        pending: true,
        error: null,
        announcement: "Irin is thinking",
      }));
      try {
        const res = await api.chatSend(text);
        const changed = (res.tool_calls || []).some((t) => TASK_CHANGING_TOOLS.has(t.name));
        if (changed) bumpTasks();
        const summaries = (res.tool_calls || []).map((t) => toolSummary(t).text);
        const reply = (res.reply || "").slice(0, 200);
        setChat((c) => ({
          ...c,
          messages: [...c.messages.filter((m) => m.localId !== localId), ...(res.messages || [])],
          pending: false,
          announcement: [...summaries, `Irin replied: ${reply}`].join(". "),
        }));
        return true;
      } catch (error) {
        setChat((c) => ({
          ...c,
          messages: c.messages.map((m) => (m.localId === localId ? { ...m, failed: true } : m)),
          pending: false,
          error: { status: error.status, detail: error.detail, unreachable: !!error.unreachable, text },
          announcement: "",
        }));
        if (error.status === 502 && !error.unreachable) {
          // If tools already ran, the server kept the messages: reload so they show.
          bumpTasks();
          try {
            const data = await api.chatHistory();
            const lastUser = [...data.messages].reverse().find((m) => m.role === "user");
            const kept = lastUser && lastUser.content === text && !chatRef.current.messages.some((m) => m.seq === lastUser.seq);
            setChat((c) => ({
              ...c,
              messages: kept ? data.messages : [...data.messages, ...c.messages.filter((m) => m.failed)],
              hasMore: data.has_more,
              // The message is already saved: offer no resend, or it would be saved twice.
              error: kept && c.error ? { ...c.error, partial: true } : c.error,
            }));
          } catch {
            /* keep what we have */
          }
        }
        return false;
      }
    },
    [bumpTasks],
  );

  const dismissChatError = useCallback(() => {
    setChat((c) => ({ ...c, error: null }));
  }, []);

  const resetChat = useCallback(async () => {
    await api.chatReset();
    setChat((c) => ({ ...c, messages: [], hasMore: false, error: null, announcement: "" }));
  }, []);

  const value = useMemo(
    () => ({
      status,
      refreshStatus,
      timezone,
      today,
      tasksVersion,
      bumpTasks,
      toasts,
      toast,
      dismissToast,
      chat,
      loadChat,
      loadEarlier,
      sendChat,
      resetChat,
      dismissChatError,
      announce,
    }),
    [status, refreshStatus, timezone, today, tasksVersion, bumpTasks, toasts, toast, dismissToast, chat, loadChat, loadEarlier, sendChat, resetChat, dismissChatError],
  );

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}
