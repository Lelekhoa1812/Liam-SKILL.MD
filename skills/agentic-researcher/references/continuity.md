# Continuity: running a programme for days

## Contents

- [The resume protocol](#the-resume-protocol)
- [Context hygiene](#context-hygiene)
- [Host recipes](#host-recipes)
- [Git and the workspace](#git-and-the-workspace)
- [Long experiments](#long-experiments)
- [What is verified](#what-is-verified)

No single agent session lasts ten days. A programme lasts because every session, wake-up and subagent starts from the same files. Design for interruption: assume any session can end after any tool call.

## The resume protocol

Every session, scheduled wake-up, and resumption after compaction starts the same way:

1. `lab.py brief` (from the project root, or with `--root`). Read the decision.
2. If `decision` is `stopped`, end immediately.
3. Read the latest digest and the notes of the last cycle (`lab.py digest` without `--write` shows what changed since).
4. Check `frozen_drift` is empty and `lab.py audit` has no errors. Fix errors before new work.
5. Check experiments awaiting results: a run may have finished while no session was alive. Record their results before starting new ones.
6. Continue at `next_stage`.

Put this protocol, in one line, in the prompt that wakes the agent: "Read the agentic-researcher skill, run `lab.py brief`, and continue the programme from where the ledger says."

## Context hygiene

- Keep bulk output (logs, papers, data) in files; bring summaries and paths into the conversation.
- Delegate wide reading to subagents that return short summaries (see `fanout.md`).
- Write the reason for each decision into the ledger (`note`, stage summaries) as you go; the next session has no memory of it otherwise.
- After compaction, run the resume protocol again. Where the host can run a command at session start or after compaction (for example a session-start hook), it can inject `lab.py brief` automatically; suggest this to the human rather than editing their settings.

## Host recipes

Use whichever mechanism the host has. The research loop and the ledger are the same everywhere.

### Hosts with a goal or loop command

Some hosts can keep a session working toward a condition or re-run a prompt on an interval (for example `/goal` and `/loop` in Claude Code). Notes from the host documentation:

- A goal evaluator judges the transcript, not the files, so the condition must be provable from output in the conversation. Use a condition such as "`lab.py decide` printed decision milestone or stopped", and print `decide` at the end of every cycle.
- Loops and goals are session-scoped: they stop when the session closes. They suit a working day, not ten days.
- A self-paced loop ends when the agent stops scheduling wake-ups; schedule the next wake-up at the end of every cycle unless `decide` says `stopped`.

### Scheduled and cloud tasks

For runs longer than one session, use a scheduled task that starts a fresh session on a cadence with the resume prompt above. Documented constraints on one host: session-scoped scheduled tasks expire after a set number of days and fire only when the agent is idle; cloud tasks run without the machine on but from a fresh clone with no local files and with a minimum interval of an hour; desktop tasks run on the machine with local files. Consequences:

- Commit the workspace (charter, ledger, plans, digests, `run.json` files) at the end of every cycle so a fresh clone can resume.
- Data and long-running experiments that live only on one machine need a desktop or self-hosted runner, not a cloud task.
- Note the expiry date in the charter and re-create the task before it lapses.

### CI schedules

A CI scheduled workflow (for example a cron trigger) can run the agent's non-interactive mode with the resume prompt on a self-hosted runner that has the data and hardware. Give it the narrowest credentials that work, and never store secrets in the workspace.

### A plain shell loop

Any agent with a non-interactive mode can be driven by a loop that re-runs it with the same prompt, each run starting fresh and reading the files:

```bash
while :; do
  python3 "<skill-dir>/scripts/lab.py" decide | grep -q '"decision": "stopped"' && break
  <agent-cli> <non-interactive-flag> "Read the agentic-researcher skill, run lab.py brief, and complete one research cycle."
  sleep 60
done
```

This pattern has no built-in stop other than the ledger's `stopped` state and the human's Ctrl-C; that is intended, since the programme has no budget. Run it in a terminal multiplexer or a service so it survives logout, on a machine the human controls.

### Subagent hosts

Hosts differ in how subagents run (foreground or background, nesting depth, concurrency). Background subagents report back when they finish; do not poll them. If a session ends while subagents run, their results may be lost: have subagents write outputs to files in the workspace so the next session can pick them up.

## Git and the workspace

- Work on a research branch. Commit at the end of every cycle with a message naming the cycle and the decision ("cycle 12: E-14 refuted H-6; pivot to simulation").
- Commit `.research/` except raw stdout and stderr (the generated `.gitignore` excludes them) and large artefacts; store large artefacts outside git and record their hashes.
- Never rewrite history on the research branch; the ledger and the git log together are the audit trail.
- Push only where the charter allows. Never push to a shared default branch without approval.

## Long experiments

Start experiments that take more than a few minutes in the background, record that they are running (`lab.py note --text "E-9 running, started <time>, expected 6h"`), and do other work that does not depend on them: scouting, red-teaming earlier results, preparing the next plan. Do not poll; the host notifies when a background command ends, or the next wake-up finds the finished `run.json` files.

## What is verified

The host limits above come from documentation read when this skill was written (see `sources.md`). Hosts change often. Before relying on a limit (expiry, minimum interval, concurrency), check the host's current documentation; if you cannot, say the limit is unverified in the charter.
