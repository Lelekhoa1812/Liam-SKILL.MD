"use client";

import { useEffect, useId, useRef, useState, type FormEvent } from "react";

// The planner's chat marker. The model writes it on its own line, followed by the request text to send.
const READY_MARKER = "[[READY]]";
const MAX_CHARS = 2000;
const POLL_MS = 4000;
const MAX_POLLS = 450;
const DONE = new Set(["TASK_STATE_COMPLETED", "TASK_STATE_FAILED", "TASK_STATE_CANCELED"]);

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
  "Describe the task you want an agent to do. I will ask what the planner needs. When the request is complete, you can send it to the planner, and the plan will appear here.";
const LABELS: Record<Entry["role"], string> = { user: "You", assistant: "Planner chat", planner: "Planner" };

export default function PlannerChat() {
  const [open, setOpen] = useState(false);
  const [entries, setEntries] = useState<Entry[]>([{ id: 0, role: "assistant", text: GREETING }]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const nextId = useRef(1);
  const panelId = useId();
  const launcher = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        launcher.current?.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    panel.current?.querySelector<HTMLTextAreaElement>("textarea")?.focus();
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  function add(entry: Omit<Entry, "id">): number {
    const id = nextId.current++;
    setEntries((list) => [...list, { ...entry, id }]);
    return id;
  }

  function patch(id: number, change: Partial<Entry>) {
    setEntries((list) => list.map((entry) => (entry.id === id ? { ...entry, ...change } : entry)));
  }

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = draft.trim();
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
        className="planner-fab btn primary"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((value) => !value)}
      >
        {open ? "Close planner" : "Ask the planner"}
      </button>
      <div
        ref={panel}
        id={panelId}
        role="dialog"
        aria-modal="false"
        aria-label="Ask the Agent Skill Planner"
        className="planner-panel"
        hidden={!open}
      >
        <header className="planner-panel-head">
          <span className="data">Agent Skill Planner</span>
          <button type="button" className="btn" onClick={() => { setOpen(false); launcher.current?.focus(); }}>
            Close
          </button>
        </header>
        <div className="planner-log" aria-live="polite">
          {entries.map((entry) => (
            <article key={entry.id} className={`planner-msg planner-msg-${entry.role}${entry.error ? " planner-msg-error" : ""}`}>
              <div className="data planner-role">{LABELS[entry.role]}</div>
              {entry.text ? <p>{entry.text}</p> : busy && entry.role === "assistant" ? <p>…</p> : null}
              {entry.ready && !entry.sent ? (
                <div className="planner-ready">
                  <div className="data">Request ready for the planner</div>
                  <pre>{entry.ready}</pre>
                  <button type="button" className="btn primary" disabled={busy} onClick={() => sendToPlanner(entry.id, entry.ready as string)}>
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
        <form className="planner-form" onSubmit={send}>
          <label htmlFor={`${panelId}-draft`} className="data">Your message</label>
          <textarea
            id={`${panelId}-draft`}
            rows={3}
            maxLength={MAX_CHARS}
            value={draft}
            disabled={busy}
            placeholder="Describe the task: goal, constraints, repository, files, what done looks like"
            onChange={(event) => setDraft(event.target.value)}
          />
          <button type="submit" className="btn primary" disabled={busy || !draft.trim()}>
            {busy ? "Replying…" : "Send"}
          </button>
        </form>
      </div>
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
