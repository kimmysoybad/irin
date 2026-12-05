import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router";
import { AlertCircle, ArrowDown, RotateCcw, SendHorizontal } from "lucide-react";
import { useApp } from "../state/AppState.jsx";
import { groupMessages } from "../lib/chat.js";
import { formatStamp } from "../lib/format.js";
import ToolChip from "../components/ToolChip.jsx";
import ConfirmDialog from "../components/ConfirmDialog.jsx";
import { Button, IconButton, Loading, Notice, PageHeader, SkeletonLines } from "../components/ui.jsx";

const SUGGESTIONS = ["What's due today?", "Add a task for tomorrow", "What's overdue?"];
const MAX_LEN = 4000;

function reduceMotion() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function Thinking() {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setSlow(true), 15000);
    return () => clearTimeout(t);
  }, []);
  return (
    <div className="msg msg-irin msg-enter">
      <p className="msg-meta">
        <span className="irin-label">Irin</span>
      </p>
      <p className="thinking">
        <span className="dots" aria-hidden="true">
          <span />
          <span />
          <span />
        </span>
        <span>Irin is thinking…</span>
      </p>
      {slow ? <p className="thinking-slow">Still working. Replies that change tasks can take a minute.</p> : null}
    </div>
  );
}

function ChatError({ error, onRetry, onDismiss }) {
  let text = "I couldn't reply. Ollama may not be running.";
  let extra = null;
  if (error.partial) {
    text = "Irin stopped partway: the model stopped answering. What was done is saved above.";
  } else if (error.status === 0 || error.unreachable) {
    text = "I couldn't reply. Irin's server is not reachable.";
  } else if (error.status === 409) {
    text = "I can't reply yet: no model is chosen.";
    extra = (
      <Link to="/settings#model" className="text-link">
        Choose a model in Settings
      </Link>
    );
  } else if (error.status === 503) {
    text = "I couldn't reply. MongoDB is not reachable.";
  } else if (error.status === 422) {
    text = "That message can't be sent. Keep it under 4000 characters.";
  }
  return (
    <div className="msg msg-irin">
      <Notice tone="danger" icon={AlertCircle} role="alert" className="chat-error">
        <p>{text}</p>
        <p className="notice-actions">
          {error.status !== 409 && error.status !== 422 && !error.partial ? (
            <Button variant="secondary" small onClick={onRetry}>
              Try again
            </Button>
          ) : null}
          {extra || (
            <Link to="/status" className="text-link">
              Check Status
            </Link>
          )}
          <button type="button" className="text-link inline-btn" onClick={onDismiss}>
            Dismiss
          </button>
        </p>
      </Notice>
    </div>
  );
}

export default function Chat() {
  const { chat, loadChat, loadEarlier, sendChat, resetChat, dismissChatError, timezone, today, toast } = useApp();
  const [draft, setDraft] = useState("");
  const [confirmReset, setConfirmReset] = useState(false);
  const [newReply, setNewReply] = useState(false);
  const [earlier, setEarlier] = useState({ loading: false, error: null });
  const [live, setLive] = useState("");
  const listRef = useRef(null);
  const inputRef = useRef(null);
  const atBottom = useRef(true);
  const prevCount = useRef(0);
  const keepOffset = useRef(null);
  const initialScrolled = useRef(false);
  const lastAnnouncement = useRef(chat.announcement);
  // Messages already on screen when the page opened do not animate in; only new ones do.
  const seenKeys = useRef(null);

  useEffect(() => {
    if (!chat.loaded) loadChat();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // Live region: only new events after this page opened (history is never announced).
  useEffect(() => {
    if (chat.announcement && chat.announcement !== lastAnnouncement.current) setLive(chat.announcement);
    lastAnnouncement.current = chat.announcement;
  }, [chat.announcement]);

  const turns = useMemo(() => groupMessages(chat.messages), [chat.messages]);
  if (seenKeys.current === null && chat.loaded) seenKeys.current = new Set(turns.map((t) => t.key));
  const enter = (key) => (seenKeys.current && !seenKeys.current.has(key) ? " msg-enter" : "");
  const itemCount = turns.length + (chat.pending ? 1 : 0) + (chat.error ? 1 : 0);

  // Scrolling: start at the newest message; follow new ones only when already at the bottom.
  useLayoutEffect(() => {
    const el = listRef.current;
    if (!el) return;
    if (keepOffset.current !== null) {
      el.scrollTop = el.scrollHeight - keepOffset.current;
      keepOffset.current = null;
    } else if (!initialScrolled.current && chat.loaded) {
      el.scrollTop = el.scrollHeight;
      initialScrolled.current = true;
    } else if (itemCount > prevCount.current) {
      if (atBottom.current) {
        el.scrollTo({ top: el.scrollHeight, behavior: reduceMotion() ? "auto" : "smooth" });
      } else {
        setNewReply(true);
      }
    }
    prevCount.current = itemCount;
  }, [itemCount, chat.loaded]);

  const onScroll = () => {
    const el = listRef.current;
    atBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
    if (atBottom.current) setNewReply(false);
  };

  const jumpDown = () => {
    const el = listRef.current;
    el.scrollTo({ top: el.scrollHeight, behavior: reduceMotion() ? "auto" : "smooth" });
    setNewReply(false);
  };

  const showEarlier = async () => {
    const el = listRef.current;
    setEarlier({ loading: true, error: null });
    keepOffset.current = el.scrollHeight - el.scrollTop;
    try {
      await loadEarlier();
      setEarlier({ loading: false, error: null });
    } catch (error) {
      keepOffset.current = null;
      setEarlier({ loading: false, error });
    }
  };

  const text = draft.trim();
  const canSend = !!text && !chat.pending && draft.length <= MAX_LEN;

  const send = async (value = text) => {
    if (!value || chat.pending) return;
    atBottom.current = true;
    setDraft("");
    await sendChat(value);
  };

  const onKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229) {
      e.preventDefault();
      if (canSend) send();
    }
  };

  // Grow the textarea with its content, up to the CSS max-height.
  useLayoutEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight + 2}px`;
  }, [draft]);

  const retry = () => {
    const t = chat.error?.text;
    if (t) send(t);
  };

  const empty = chat.loaded && turns.length === 0 && !chat.pending;

  return (
    <div className="page chat">
      <PageHeader title="Chat">
        <Button variant="ghost" icon={RotateCcw} onClick={() => setConfirmReset(true)} className="hide-phone" disabled={chat.pending || turns.length === 0}>
          Reset chat
        </Button>
        <IconButton icon={RotateCcw} label="Reset chat" className="show-phone" onClick={() => setConfirmReset(true)} disabled={chat.pending || turns.length === 0} />
      </PageHeader>

      <div className="chat-scroll" ref={listRef} onScroll={onScroll}>
        <div className="chat-inner">
          {chat.hasMore ? (
            <div className="earlier">
              <Button variant="ghost" small onClick={showEarlier} loading={earlier.loading} loadingText="Loading…">
                Show earlier messages
              </Button>
              {earlier.error ? <p className="field-error">Couldn't load earlier messages.</p> : null}
            </div>
          ) : null}

          {chat.loadError && !chat.loaded ? (
            <Notice tone="danger" icon={AlertCircle} role="alert">
              <p>
                I couldn't load the conversation.{" "}
                {chat.loadError.status === 503 ? "MongoDB is not reachable." : chat.loadError.detail}
              </p>
              <p className="notice-actions">
                <Button variant="secondary" small onClick={loadChat}>
                  Try again
                </Button>
                <Link to="/status" className="text-link">
                  Check Status
                </Link>
              </p>
            </Notice>
          ) : null}

          <Loading active={!chat.loaded && !chat.loadError} fallback={<SkeletonLines lines={4} label="Loading the conversation" />}>
            {empty ? (
              <div className="chat-empty">
                <p className="chat-empty-line">Ask me to add a task, plan your day, or check what's due.</p>
                <div className="suggestions">
                  {SUGGESTIONS.map((s) => (
                    <button
                      key={s}
                      type="button"
                      className="suggestion"
                      onClick={() => {
                        setDraft(s);
                        inputRef.current?.focus();
                      }}
                    >
                      {s}
                    </button>
                  ))}
                </div>
              </div>
            ) : null}

            <div className="msg-list" role="log" aria-label="Conversation">
              {turns.map((t, i) => {
                const prev = turns[i - 1];
                const sameSide = prev && prev.side === t.side && Math.abs(new Date(t.at) - new Date(prev.at)) < 120000;
                const stamp = formatStamp(t.at, timezone, today);
                if (t.side === "user") {
                  return (
                    <div key={t.key} className={`msg msg-user${enter(t.key)}`}>
                      <div className="bubble">{t.text}</div>
                      {t.failed ? (
                        <p className="msg-failed">
                          <AlertCircle size={16} strokeWidth={1.75} aria-hidden="true" />
                          <span>Not sent ·</span>
                          <button type="button" className="text-link inline-btn" onClick={() => send(t.text)} disabled={chat.pending}>
                            Try again
                          </button>
                        </p>
                      ) : (
                        <p className="msg-time">{stamp}</p>
                      )}
                    </div>
                  );
                }
                return (
                  <div key={t.key} className={`msg msg-irin${enter(t.key)}`}>
                    {!sameSide ? (
                      <p className="msg-meta">
                        <span className="irin-label">Irin</span>
                        <span className="msg-time">{stamp}</span>
                      </p>
                    ) : null}
                    {t.tools.length ? (
                      <div className="tools">
                        {t.tools.map((tool, j) => (
                          <ToolChip key={j} tool={tool} />
                        ))}
                      </div>
                    ) : null}
                    {t.text ? <div className="reply">{t.text}</div> : null}
                  </div>
                );
              })}
              {chat.pending ? <Thinking /> : null}
              {chat.error && !chat.pending ? <ChatError error={chat.error} onRetry={retry} onDismiss={dismissChatError} /> : null}
            </div>
          </Loading>
        </div>
      </div>

      <div className="composer-wrap">
        {newReply ? (
          <button type="button" className="new-reply" onClick={jumpDown}>
            <span>New reply</span>
            <ArrowDown size={16} strokeWidth={1.75} aria-hidden="true" />
          </button>
        ) : null}
        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault();
            if (canSend) send();
          }}
        >
          <label htmlFor="chat-input" className="visually-hidden">
            Message Irin
          </label>
          <textarea
            id="chat-input"
            ref={inputRef}
            rows={1}
            value={draft}
            placeholder="Message Irin"
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={onKeyDown}
            maxLength={MAX_LEN + 200}
            aria-describedby={draft.length > MAX_LEN ? "chat-too-long" : undefined}
          />
          <Button type="submit" variant="primary" icon={SendHorizontal} disabled={!canSend} aria-label={chat.pending ? "Send (waiting for Irin's reply)" : "Send"} className="send-btn">
            <span className="hide-phone">Send</span>
          </Button>
        </form>
        {draft.length > MAX_LEN ? (
          <p className="field-error composer-error" id="chat-too-long">
            Keep the message under {MAX_LEN} characters ({draft.length} now).
          </p>
        ) : null}
      </div>

      <div className="visually-hidden" aria-live="polite">
        {live}
      </div>

      <ConfirmDialog
        open={confirmReset}
        title="Clear the conversation?"
        body={<p>This deletes every saved message. Your tasks stay as they are.</p>}
        confirmLabel="Clear conversation"
        confirmingLabel="Clearing…"
        onConfirm={async () => {
          await resetChat();
          toast("Conversation cleared.");
        }}
        onClose={() => setConfirmReset(false)}
      />
    </div>
  );
}
