"use client";

import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

// The planner's chat marker. The model writes it on its own line, followed by the request text to send.
const READY_MARKER = "[[READY]]";
const MAX_CHARS = 2000;
const POLL_MS = 4000;
const MAX_POLLS = 450;
const DONE = new Set(["TASK_STATE_COMPLETED", "TASK_STATE_FAILED", "TASK_STATE_CANCELED"]);

const STARTERS = [
  "Which skills should an agent load to add a login page with tests?",
  "Plan a production data export that streams 50k rows, with a rollback step.",
  "Turn my meeting notes into a buildable plan with acceptance checks.",
  "Plan a dashboard redesign that keeps accessibility checks in every step.",
];

type PlanView = {
  taskId: string;
  state: string;
  phase: string | null;
  plan: string | null;
  confidence: string | null;
  openQuestions: string[];
  error: string | null;
};

type Entry = {
  id: number;
  role: "user" | "assistant" | "planner";
  text: string;
  ready?: string | null;
  sent?: boolean;
  error?: boolean;
  plan?: PlanView;
};

const GREETING =
  "The planner reads the skill library and writes a checked plan: which skills to load, when to load each one, and a gate for every step. Describe the goal first. I will ask what it needs.";
const LABELS: Record<Entry["role"], string> = { user: "You", assistant: "Planner chat", planner: "Planner" };

export default function PlannerChat() {
  const [open, setOpen] = useState(false);
  const [entries, setEntries] = useState<Entry[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const nextId = useRef(1);
  const panelId = useId();
  const launcher = useRef<HTMLButtonElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const log = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    input.current?.focus();
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      launcher.current?.focus();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  useEffect(() => {
    const element = log.current;
    if (element) element.scrollTop = element.scrollHeight;
  }, [entries, open]);

  function add(entry: Omit<Entry, "id">): number {
    const id = nextId.current++;
    setEntries((list) => [...list, { ...entry, id }]);
    return id;
  }

  function patch(id: number, change: Partial<Entry>) {
    setEntries((list) => list.map((entry) => (entry.id === id ? { ...entry, ...change } : entry)));
  }

  async function ask(question: string) {
    const text = question.trim();
    if (!text || busy) return;
    const history = entries
      .filter((entry) => entry.role !== "planner" && !entry.error && entry.text)
      .map((entry) => ({ role: entry.role as "user" | "assistant", text: entry.text }));
    history.push({ role: "user", text });
    add({ role: "user", text });
    const replyId = add({ role: "assistant", text: "" });
    setDraft("");
    setBusy(true);
    try {
      const response = await fetch("/api/planner/chat", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ messages: history.slice(-10) }),
      });
      if (!response.ok || !response.body) {
        const data = (await response.json().catch(() => ({}))) as { error?: string };
        throw new Error(data.error ?? `The chat could not reply (HTTP ${response.status}).`);
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let reply = "";
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        reply += decoder.decode(value, { stream: true });
        patch(replyId, { text: reply, ready: readyTask(reply) });
      }
      reply += decoder.decode();
      patch(replyId, { text: reply.trim(), ready: readyTask(reply) });
    } catch (error) {
      patch(replyId, { text: messageOf(error), error: true });
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void ask(draft);
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    // Enter sends; Shift+Enter starts a new line, as the planner's requests are often several lines.
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      void ask(draft);
    }
  }

  async function sendToPlanner(sourceId: number, task: string) {
    patch(sourceId, { sent: true });
    const planId = add({ role: "planner", text: "Sending the request to the planner." });
    try {
      let view = await request<PlanView>("/api/planner/plan", { method: "POST", body: { task } });
      patch(planId, { text: statusLine(view), plan: view });
      for (let poll = 0; poll < MAX_POLLS && !DONE.has(view.state); poll += 1) {
        await new Promise((resolve) => setTimeout(resolve, POLL_MS));
        view = await request<PlanView>(`/api/planner/plan?id=${encodeURIComponent(view.taskId)}`);
        patch(planId, { text: statusLine(view), plan: view });
      }
      if (!DONE.has(view.state)) patch(planId, { text: "The plan is still running after 30 minutes. Reopen this chat later to check it." });
    } catch (error) {
      patch(sourceId, { sent: false });
      patch(planId, { text: messageOf(error), error: true });
    }
  }

  return (
    <>
      <button
        ref={launcher}
        type="button"
        className={`planner-launcher${open ? " is-open" : ""}`}
        aria-label={open ? "Close the planner chat" : "Ask the planner"}
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((value) => !value)}
      >
        {open ? <IconClose /> : <IconMessage />}
        {busy && !open ? <span aria-hidden className="planner-dot" /> : null}
      </button>
      <section
        id={panelId}
        role="dialog"
        aria-label="Ask the Agent Skill Planner"
        className="planner-panel"
        hidden={!open}
      >
        <header className="planner-head">
          <h2>Ask the planner</h2>
          <button
            type="button"
            className="planner-icon"
            aria-label="Close the panel"
            onClick={() => {
              setOpen(false);
              launcher.current?.focus();
            }}
          >
            <IconClose />
          </button>
        </header>
        <div ref={log} className="planner-log" aria-live="polite">
          {entries.length === 0 ? (
            <div className="planner-intro">
              <p>{GREETING}</p>
              <ul className="planner-starters">
                {STARTERS.map((question) => (
                  <li key={question}>
                    <button type="button" disabled={busy} onClick={() => void ask(question)}>
                      {question}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          {entries.map((entry) => (
            <article key={entry.id} className={`planner-turn planner-turn-${entry.role}${entry.error ? " is-error" : ""}`}>
              <div className="planner-role">{LABELS[entry.role]}</div>
              {entry.text ? <p>{entry.text}</p> : busy && entry.role === "assistant" ? <p className="planner-typing">…</p> : null}
              {entry.ready && !entry.sent ? (
                <div className="planner-ready">
                  <div className="planner-role">Request ready for the planner</div>
                  <pre>{entry.ready}</pre>
                  <button type="button" className="planner-action" disabled={busy} onClick={() => void sendToPlanner(entry.id, entry.ready as string)}>
                    Send to the planner
                  </button>
                </div>
              ) : null}
              {entry.plan?.plan ? <pre className="planner-plan">{entry.plan.plan}</pre> : null}
              {entry.plan?.openQuestions.length ? (
                <ul className="planner-questions">
                  {entry.plan.openQuestions.map((question) => (
                    <li key={question}>{question}</li>
                  ))}
                </ul>
              ) : null}
            </article>
          ))}
        </div>
        <form className="planner-form" onSubmit={onSubmit}>
          <label htmlFor={`${panelId}-draft`} className="sr-only">
            Your message
          </label>
          <textarea
            id={`${panelId}-draft`}
            ref={input}
            rows={1}
            maxLength={MAX_CHARS}
            value={draft}
            disabled={busy}
            enterKeyHint="send"
            placeholder="Describe the task: goal, constraints, repository, files"
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={onKeyDown}
          />
          <button type="submit" className="planner-icon planner-send" aria-label="Send the message" disabled={busy || draft.trim().length === 0}>
            <IconReturn />
          </button>
        </form>
      </section>
    </>
  );
}

/** The request text after the marker, or null when the assistant has not declared the request ready. */
export function readyTask(reply: string): string | null {
  const index = reply.indexOf(READY_MARKER);
  if (index === -1) return null;
  const task = reply.slice(index + READY_MARKER.length).trim();
  return task.length > 0 ? task : null;
}

function IconMessage() {
  return (
    <svg aria-hidden viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
    </svg>
  );
}

function IconClose() {
  return (
    <svg aria-hidden viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
      <path d="M18 6 6 18M6 6l12 12" />
    </svg>
  );
}

function IconReturn() {
  return (
    <svg aria-hidden viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="9 10 4 15 9 20" />
      <path d="M20 4v7a4 4 0 0 1-4 4H4" />
    </svg>
  );
}

async function request<T>(url: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  const response = await fetch(url, {
    method: init.method ?? "GET",
    headers: init.body === undefined ? undefined : { "content-type": "application/json" },
    body: init.body === undefined ? undefined : JSON.stringify(init.body),
  });
  const data = (await response.json().catch(() => ({}))) as T & { error?: string };
  if (!response.ok) throw new Error(data.error ?? `The planner returned HTTP ${response.status}.`);
  return data;
}

function statusLine(view: PlanView): string {
  if (view.state === "TASK_STATE_COMPLETED") return `Plan ready. Confidence: ${view.confidence ?? "not stated"}.`;
  if (view.state === "TASK_STATE_FAILED") return view.error ?? "The planner could not finish this request.";
  if (view.state === "TASK_STATE_CANCELED") return "The planning task was canceled.";
  return `Planning: ${phaseLabel(view.phase)}.`;
}

function phaseLabel(phase: string | null): string {
  if (!phase) return "queued";
  if (phase === "intake") return "reading the request";
  if (phase === "scout") return "shortlisting skills";
  const round = /^round-(\d+)-(architect|skeptic)$/.exec(phase);
  if (round) return `${round[2] === "architect" ? "drafting the plan" : "reviewing the plan"}, round ${round[1]}`;
  return phase.replace(/-/g, " ");
}

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong. Try again.";
}
