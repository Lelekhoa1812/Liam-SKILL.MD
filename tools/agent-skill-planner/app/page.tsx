import { agentCard } from "@/lib/a2a";
import { knowledge } from "@/lib/knowledge";
import { MAX_REQUEST_TOKENS } from "@/lib/tokens";
import { PlannerChat } from "@/components/planner-chat";

const SEND = `curl -s -X POST https://<deployment>/a2a \\
  -H "Authorization: Bearer $PLANNER_TOKEN" \\
  -H "Content-Type: application/json" \\
  -H "A2A-Version: 1.0" \\
  -d '{
    "jsonrpc": "2.0",
    "id": "1",
    "method": "SendMessage",
    "params": {
      "message": {
        "role": "ROLE_USER",
        "parts": [{ "text": "Describe the task in full: goal, constraints, repo, files, what done looks like." }]
      },
      "configuration": { "returnImmediately": true }
    }
  }'`;

const POLL = `curl -s -X POST https://<deployment>/a2a \\
  -H "Authorization: Bearer $PLANNER_TOKEN" -H "Content-Type: application/json" \\
  -d '{"jsonrpc":"2.0","id":"2","method":"GetTask","params":{"id":"<task id>"}}'`;

export default function Home() {
  const card = agentCard("https://<deployment>") as { skills: unknown[] };
  return (
    <>
      <header>
        <div className="wrap">
          <span className="data">A2A 1.0 · JSON-RPC · Agent Skill Planner</span>
          <span className="data">{knowledge.skillCount} skills · knowledge {knowledge.version}</span>
        </div>
      </header>
      <main className="wrap">
        <section>
          <h1>A plan for how an agent should use the skills.</h1>
          <p>
            Send a task of up to {MAX_REQUEST_TOKENS.toLocaleString()} tokens. A team of NVIDIA NIM agents (a scout, an architect and a skeptic, with repair) reads the
            skill library and returns a step-by-step plan: which skills to load, exactly when to load each one, how they combine, and an objective gate for every step.
          </p>
          <p>
            It is a durable session, not a single model call. Each agent turn is checkpointed, so an interrupted run resumes without repeating finished work, and an
            identical request within 48 hours is served from the cache.
          </p>
        </section>

        <section>
          <h2>Call it</h2>
          <p>
            Discover the service at <code>/.well-known/agent-card.json</code>, then send a JSON-RPC <code>SendMessage</code> to <code>/a2a</code> with a bearer token.
            Poll with <code>GetTask</code>, or use <code>SendStreamingMessage</code> to receive status and artifacts as they happen.
          </p>
          <pre>{SEND}</pre>
          <pre>{POLL}</pre>
        </section>

        <section>
          <h2>What comes back</h2>
          <table>
            <thead>
              <tr><th>Artifact</th><th>Contents</th></tr>
            </thead>
            <tbody>
              <tr><td><code>agent-skill-plan.md</code></td><td>The plan in the A2A plan format: mission, preserve and prohibit, the ordered skill loadout with when to load, the step DAG by wave, combination rules, verification, rejected skills, and risks.</td></tr>
              <tr><td><code>agent-skill-plan.json</code></td><td>The same plan as structured data, checked against the skill catalogue. Every skill and reference is real.</td></tr>
              <tr><td><code>trace.json</code></td><td>Which role ran, on which model, how long each call took, the review decision, and any repairs.</td></tr>
            </tbody>
          </table>
        </section>

        <section>
          <h2>Limits and guarantees</h2>
          <ul>
            <li>Requests above {MAX_REQUEST_TOKENS.toLocaleString()} estimated tokens are refused before any model call.</li>
            <li>Only text and data parts are accepted. Files and URLs are refused.</li>
            <li>Every skill and reference in a plan is checked against the catalogue. A plan that names anything else is repaired, or the task fails with <code>INVALID_PLAN</code>.</li>
            <li>A plan the skeptic has not approved is still returned, with confidence lowered and the open issues listed. It is never presented as approved.</li>
            <li>Tasks belong to the caller who created them. Another caller gets the same answer as for a missing task.</li>
          </ul>
        </section>

        <section>
          <h2>Agent card</h2>
          <p>Declares {card.skills.length} {card.skills.length === 1 ? "skill" : "skills"}, JSON-RPC over HTTP, streaming, and bearer authentication. The full card is served at <code>/.well-known/agent-card.json</code>.</p>
        </section>

        <section id="chat">
          <h2>Ask the planner</h2>
          <p>
            Describe the task here. The chat asks what the planner needs. When the request is complete, send it to the planner and the plan appears in this conversation.
            The browser holds no planner token: the server gives each browser its own tasks. The chat allows 30 messages an hour, and 5 plans a day, per network address.
          </p>
          <PlannerChat />
        </section>
      </main>
      <footer>
        <div className="wrap">
          Built and owned by <a href="https://my-profile-lelekhoa1812s-projects.vercel.app">Liam Le</a> · <a href="https://github.com/Lelekhoa1812/Liam-SKILL.MD">the skill library</a>
        </div>
      </footer>
    </>
  );
}
