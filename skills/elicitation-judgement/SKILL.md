---
name: elicitation-judgement
description: "Pressure-tests a design decision with isolated sub-agents, each owning one hat or point of view (facts, feelings, risks, benefits, ideas, process, or a frontline, cost, adversary, maintainer or precedent view). Round one gives independent verdicts, one bounded round lets hats challenge the ones they disagree with, and a ledger keeps every disagreement visible under a recommendation that never claims consensus. Includes a menu of elicitation passes for challenging a draft one named method at a time, and a checker that halts on invented consensus, votes, scores and uncited verdicts. Also builds two or three throwaway sketches of competing designs and measures them when argument alone cannot settle a choice. Use when comparing design options, reviewing a proposal from several angles, running a six thinking hats review, asking for challenge, pressure-testing or a devil's advocate pass, or saying 'prototype both and compare'. For choosing a technology or vendor use technology-selection."
---

# Elicitation judgement

This skill turns one design decision into a record that shows each option tested from several angles, keeps every disagreement visible, and labels the recommendation as the orchestrator's own. Sub-agents each own one hat or point of view and work in isolation. A bounded second round lets them challenge the hats they disagree with, and a checker refuses output that hides dissent behind a vote, a score or an invented consensus. Averaging or voting would bury the one hat that found the real defect, so this skill does neither.

## When to use

- Choosing between two to five design options where the trade-offs need testing from several angles.
- Asking for a six-hats review, a pre-mortem, a devil's advocate or pressure-testing of a proposal.
- Not for a single factual question (answer it directly), a code diff review, or a decision already taken.

## Rules that do not bend

1. Each hat owns one angle. A hat with nothing to add is skipped with a reason, not padded.
2. Round one is isolated. No sub-agent sees another's output, so the first findings are independent.
3. Verdicts are `issue`, `needs_evidence` or `no_issue`. No scores, ratings, rankings, votes or weights appear anywhere, including the ledger.
4. `issue` and `no_issue` cite a source: an evidence id, a URL or file:line. `UNSUPPORTED` is allowed only with `needs_evidence`.
5. A verdict changes only when a source the hat had not used before supports the change. Being argued with is not evidence.
6. Consolidation shows dissent. It never averages, counts, takes a majority, or says the panel agreed.
7. The recommendation is the orchestrator's and is labelled as such. Only a human sets `Accepted`.
8. A general rule drawn from a panel needs one recent concrete example from the human first. Until then it is a hypothesis.

## Workflow

1. **Frame.** Copy `assets/frame.json`. Fill in the question, the owner, the reversibility of each option, the criteria, two to five options (`O1`, `O2`, ...) and the evidence list (`E1`, `E2`, ...). Cite only what is in the evidence list.
2. **Choose the panel.** Pick three to six hats from [references/hats.md](references/hats.md), favouring the angles where the decision is weakest.
3. **Round one.** Start every sub-agent in one batch with the brief in [references/protocol.md](references/protocol.md). Save each returned JSON object unchanged as `round1/<hat>.json`. Do not edit a verdict.
4. **Check.** Run `python3 <skill-dir>/scripts/panel.py check <panel>`. On a halt, ask that one sub-agent again and quote the halt message back to it. Do not correct its verdict yourself. A hat that fails twice is recorded as skipped, with the halt code as its reason. A disagreement halts with `ROUND2_REASON_MISSING` until step 5 runs or a reason is recorded. That halt is not a fault in any hat, so do not ask a sub-agent to redo its round one for it.
5. **Round two, when there is a disagreement.** Spawn only the hats in the disagreement. Give each its own round-one output and the claims, not the reasoning, of the hats it disagrees with. Each writes `round2/<hat>.json` with one or two challenges, and holds its verdict unless new evidence arrives. If you will not run round two, add `"round2_skip_reason"` to `frame.json` with a specific reason. The checker refuses a disagreement that has neither.
6. **Ledger.** Run `python3 <skill-dir>/scripts/panel.py ledger <panel>`. It writes `ledger.md` and refuses to write while halts remain.
7. **Decision.** Copy `assets/decision.md` to `<panel>/decision.md`. Copy every disagreement into *Open disagreements* with what would settle it. Recommend one option, stating the criteria it meets, and label it as the orchestrator's. Leave `Accepted: pending`, then run `check` again.
8. **Elicitation passes (optional).** Offer the five-method menu in [references/methods.md](references/methods.md). Run one method per pick on the current draft, show what it changed, and apply the change only on a yes. Re-offer the menu after each pass.
9. **Sketch when argument stalls (optional).** If hats disagree over a fact that only running code can show, offer time-boxed competing sketches as in [references/competing-sketches.md](references/competing-sketches.md), with the measurement fixed before anything is built.
10. **Report.** Say what was checked, which halts occurred and how each was resolved, what remains unverified, and which decision waits for a human.

## Sequential fallback

If sub-agents are unavailable, run the hats one after another, each in a fresh context. Write each file before reading the next, and do not reread earlier hats' files. Set `"mode": "sequential"` in `frame.json`. The checker warns that isolation is weaker, and the decision must say so.

## Files

- [references/hats.md](references/hats.md): the six hats and the points-of-view roster. Read when choosing the panel.
- [references/protocol.md](references/protocol.md): rounds, budgets, the sub-agent brief and the halt codes. Read before spawning anything.
- [references/consolidation.md](references/consolidation.md): the ledger, the disagreement block, and what consolidation may not do. Read before writing the decision.
- [references/methods.md](references/methods.md): the elicitation-pass menu. Read when challenging a draft.
- [references/competing-sketches.md](references/competing-sketches.md): time-boxed throwaway sketches with the measurement fixed in advance. Read when hats disagree over a fact only running code can show.
- [references/sources.md](references/sources.md): where each part of the design comes from and what was rejected. Read when asked why the rules are what they are.
- `scripts/panel.py`: `check` and `ledger`, standard library only. Every halt code is listed in [protocol.md](references/protocol.md#halt-codes-and-what-to-do).
- `assets/frame.json` and `assets/decision.md`: starting templates.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
