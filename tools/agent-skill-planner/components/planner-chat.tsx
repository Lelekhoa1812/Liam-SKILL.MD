"use client";

import { useRef, useState, type FormEvent } from "react";
import { readyTask } from "../lib/chat/prompt";
import type { PlanView } from "../lib/chat/plan";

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
const POLL_MS = 4000;
const MAX_POLLS = 450;
const DONE = new Set(["TASK_STATE_COMPLETED", "TASK_STATE_FAILED", "TASK_STATE_CANCELED"]);
const LABELS: Record<Entry["role"], string> = { user: "You", assistant: "Planner chat", planner: "Planner" };

export function PlannerChat() {
  const [entries, setEntries] = useState<Entry[]>([{ id: 0, role: "assistant", text: GREETING }]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const nextId = useRef(1);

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
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ messages: history }),
      });
      if (!response.ok || !response.body) {
        const data = (await response.json().catch(() => ({}))) as { error?: string };
        throw new Error(data.error ?? "The chat could not reply.");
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
      let view = await request<PlanView>("/api/chat/plan", { method: "POST", body: { task } });
      patch(planId, { text: statusLine(view), plan: view });
      for (let poll = 0; poll < MAX_POLLS && !DONE.has(view.state); poll += 1) {
        await new Promise((resolve) => setTimeout(resolve, POLL_MS));
        view = await request<PlanView>(`/api/chat/plan?id=${encodeURIComponent(view.taskId)}`);
        patch(planId, { text: statusLine(view), plan: view });
      }
      if (!DONE.has(view.state)) patch(planId, { text: "The plan is still running after 30 minutes. Reload this page later to check it." });
    } catch (error) {
      patch(sourceId, { sent: false });
      patch(planId, { text: messageOf(error), error: true });
    }
  }

  return (
    <div className="chat">
      <div className="chat-log" aria-live="polite">
        {entries.map((entry) => {
          const ready = entry.ready;
          return (
            <article key={entry.id} className={`msg msg-${entry.role}${entry.error ? " msg-error" : ""}`}>
              <div className="msg-role data">{LABELS[entry.role]}</div>
              {entry.text ? <p className="msg-text">{entry.text}</p> : busy && entry.role === "assistant" ? <p className="msg-text">…</p> : null}
              {ready && !entry.sent ? (
                <div className="ready">
                  <div className="data">Request ready for the planner</div>
                  <pre>{ready}</pre>
                  <button type="button" disabled={busy} onClick={() => sendToPlanner(entry.id, ready)}>
                    Send to the planner
                  </button>
                </div>
              ) : null}
              {entry.plan?.plan ? <pre className="plan">{entry.plan.plan}</pre> : null}
              {entry.plan?.openQuestions.length ? (
                <ul className="open-questions">
                  {entry.plan.openQuestions.map((question) => (
                    <li key={question}>{question}</li>
                  ))}
                </ul>
              ) : null}
            </article>
          );
        })}
      </div>
      <form className="chat-form" onSubmit={send}>
        <label htmlFor="planner-draft" className="data">Your message</label>
        <textarea
          id="planner-draft"
          rows={3}
          maxLength={2000}
          value={draft}
          disabled={busy}
          placeholder="Describe the task: goal, constraints, repository, files, what done looks like"
          onChange={(event) => setDraft(event.target.value)}
        />
        <button type="submit" disabled={busy || !draft.trim()}>
          {busy ? "Replying…" : "Send"}
        </button>
      </form>
    </div>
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
