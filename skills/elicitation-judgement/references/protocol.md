# Protocol

Read this before spawning sub-agents. The checker in `scripts/panel.py` enforces the schema, budgets and halt codes described here.

## Budgets

| Limit | Value | Enforced as |
|---|---|---|
| options per frame | 2 to 5 | `FRAME_INVALID` |
| hats per panel | 3 to 6 | `HAT_LIMIT` above 6; `FEW_HATS` warning below 3 |
| rounds | 2 | `ROUND_LIMIT` for a third round |
| findings per hat per round | at most 3 | `FINDING_LIMIT` |
| challenges per hat in round two | at most 2 | `CHALLENGE_LIMIT` |

## Frame

`frame.json` holds everything a sub-agent may use: the question, the owner, reversibility, criteria, options and evidence. Sub-agents receive this file verbatim and nothing else from the workspace. Evidence ids are the only citations they may use, besides URLs, `file:line` references and `UNSUPPORTED`.

## Round one: isolated verdicts

Start every hat in one batch. Each sub-agent receives its angle (one question from [hats.md](hats.md)), the frame, and the brief below. It receives no other hat's output, no earlier conversation, and no tools. Save each reply unchanged as `round1/<hat>.json`.

### Brief for each sub-agent

Replace `{hat}`, `{angle}` and `{frame}` before sending.

```
You are the {hat} hat on a design panel. Work only on your angle. Other hats are
judging the same frame right now and you cannot see their output.

Your angle: {angle}

Decision frame (JSON, verbatim):
{frame}

Rules:
- Give one verdict for every option in the frame.
  - "issue": you can point to a specific defect, cited to an evidence id from the
    frame, a URL, or file:line.
  - "needs_evidence": plausible but not proven. Say what evidence would settle it in
    "missing". If you have no source, use ["UNSUPPORTED"].
  - "no_issue": you looked for the defect named in "falsifier" and did not find it.
    Cite what you checked.
- Cite only the evidence ids in the frame, or UNSUPPORTED. Do not invent facts or numbers.
- At most three findings. Each finding points to one option whose verdict is issue or
  needs_evidence.
- Do not give scores, ratings, rankings, votes or a recommendation. Do not speak for
  other hats.
- Do not use any tools. Reply with one JSON object and nothing else.

Output schema (strings only, valid JSON, no comments):
{
  "hat": "{hat}",
  "round": 1,
  "skipped": false,
  "options": {
    "O1": {"verdict": "issue | needs_evidence | no_issue", "claim": "...",
           "falsifier": "...", "missing": "...", "sources": ["E1"]}
  },
  "findings": [{"option": "O1", "text": "...", "sources": ["..."]}]
}
If your angle has nothing to add, reply with "skipped": true, "skip_reason": "...",
"options": {} and "findings": [].
```

## Round two: pressure, only where hats disagree

Run round two only when the checker reports a disagreement on at least one option. If you decide not to run it, record why in `frame.json` as `round2_skip_reason`. Without that, the checker halts with `ROUND2_REASON_MISSING`. The reason must be specific, for example "the two hats cite the same load test and no new source exists", not "no time". Spawn only the hats involved in a disagreement. Each receives:

1. its own round-one JSON;
2. for each option where it disagrees with another hat: that hat's name, its verdict and its claim, but not its reasoning;
3. the rule below.

Rules for round two:

- Hold a verdict unless a source the hat has not used in round one supports a change. A changed verdict with no new source is a halt.
- Challenge one or two of the hats it disagrees with. Name the hat, the option, the reason, and the sources.
- Write the complete file again: `round2/<hat>.json` must stand alone, with every option and every finding that still applies.

### Brief for round two

Replace `{hat}`, `{angle}`, `{frame}`, `{round1_json}` and `{disagreements}` before sending. `{disagreements}` lists, for each option in dispute, the other hat's name, verdict and claim.

```
You are the {hat} hat on a design panel, in round two. Stay on your angle.

Your angle: {angle}

Decision frame (JSON, verbatim):
{frame}

Your round-one output (verbatim, it is yours):
{round1_json}

Disagreements you are part of. For each option, the other hat's verdict and claim (its reasoning is not shown):
{disagreements}

Rules for round two:
- Hold your verdict unless a source you did not use in round one supports a change. A changed verdict with no new source is rejected.
- Challenge one or two of the hats above, and only on an option where its verdict differs from yours. For each challenge give "to" (the hat's name), "option", "text" (the reason, one or two sentences), and "sources" (evidence ids from the frame, URLs, file:line, or UNSUPPORTED). Never cite a frame field, a criterion, or another hat's output as a source: the checker rejects those, and the trial showed sub-agents tend to try.
- Return the complete file: every option and every finding that still applies, with "round": 2 and a "challenges" list.
- Same verdict rules as round one: "issue" needs a specific defect cited; "needs_evidence" says what would settle it; "no_issue" names the falsifier you checked and cites what you checked. No scores, ratings, rankings, votes or a recommendation. Do not speak for other hats.
- Do not use any tools. Reply with one JSON object and nothing else.

Output schema (strings only, valid JSON, no comments): the round-one schema with "round": 2, plus:
  "challenges": [{"to": "<hat name>", "option": "O1", "text": "...", "sources": ["..."]}]
```

A hat that holds its verdict and challenges a dissenter is doing the job. A hat that returns its round-one output unchanged with no challenge is a `HASH_REPEAT` halt.

## Halt codes and what to do

The checker prints `HALT <code> <where>: <message>` and exits 1. Warnings print as `WARN` and exit 0.

| Code | Meaning | Action |
|---|---|---|
| `VOTE_RETURNED`, `SCORE_RETURNED`, `SCORE_TEXT` | a vote or score came back in place of a verdict | ask the sub-agent again for verdicts only |
| `UNKNOWN_KEY`, `HAT_FILE_INVALID`, `HAT_UNKNOWN` | the reply does not match the schema | ask again with the schema quoted |
| `OPTION_MISSING`, `OPTION_UNKNOWN`, `VERDICT_INVALID` | an option is missing, unknown, or has a bad verdict | ask again |
| `UNSOURCED`, `SOURCE_INVALID`, `UNSUPPORTED_MISUSE` | a verdict cites nothing usable | ask again, or move the verdict to `needs_evidence` with UNSUPPORTED |
| `FALSIFIER_MISSING` | `no_issue` without the defect it looked for | ask again |
| `MISSING_EMPTY` | `needs_evidence` without the evidence that would settle it | ask again |
| `FINDING_LIMIT`, `FINDING_UNLINKED`, `FINDING_CONTRADICTS`, `FINDING_OPTION` | findings do not match verdicts | ask again |
| `HAT_OVERLAP` | two hats gave the same claim, so they were not independent | re-run one of them in a fresh context |
| `CAPITULATION_NO_EVIDENCE` | a verdict changed with no new source | keep the round-one verdict or ask for the evidence |
| `HASH_REPEAT`, `CHALLENGE_MISSING`, `CHALLENGE_NOT_CONFLICT`, `CHALLENGE_TARGET`, `CHALLENGE_LIMIT`, `CHALLENGE_IN_ROUND1` | the challenge round did not challenge anything real | ask again |
| `HAT_LIMIT`, `ROUND_LIMIT`, `HAT_NOT_IN_ROUND1`, `SKIP_CHANGED` | the panel broke a budget or a rule | fix the panel shape |
| `ROUND2_REASON_MISSING` | round one shows a disagreement, round two did not run, and no reason is recorded | run round two (step 5), or add a non-empty `round2_skip_reason` to `frame.json` that says why not |
| `FRAME_INVALID` | `frame.json` breaks the frame rules, including a blank `round2_skip_reason` | fix `frame.json` |
| `PANEL_MISSING`, `NO_ROUND1` | the panel folder or `round1/` is missing or empty | create the folder and run round one |
| `CLAIM_MISSING`, `OPTION_INVALID`, `FINDING_INVALID`, `CHALLENGE_INVALID` | an option, finding or challenge is malformed (no claim, not an object, empty text, or a bad `option` or `to`) | ask again with the schema quoted |
| `SKIP_REASON_MISSING`, `SKIPPED_HAS_OUTPUT` | a skipped hat gives no reason, or gives verdicts, findings or challenges anyway | ask again: a skip needs a reason and nothing else |
| `SOURCE_INVALID` | a source is not an evidence id, a URL, a `file:line` or `UNSUPPORTED`, or a finding or challenge has no source | ask again with valid sources |
| `DECISION_SECTION`, `DECISION_ACCEPTED`, `RECOMMENDATION_UNLABELLED`, `RECOMMENDATION_MISSING` | the decision file is missing a required section, sets `Accepted:` to a value other than `pending`, `true` or `false`, or does not label and name the recommendation | edit `decision.md` as [consolidation.md](consolidation.md) says |
| `DECISION_*`, `CONSENSUS_CLAIMED`, `DISSENT_DROPPED`, `RECOMMENDATION_*` | the decision file breaks the consolidation rules | see [consolidation.md](consolidation.md) |

A sub-agent that fails the checker twice is recorded as skipped, with the halt code as its skip reason. That keeps the failure visible in the ledger rather than hiding it.

## Warnings to read, not to ignore

- `ROUND2_SKIPPED`: a disagreement exists, round two has not run, and a reason is recorded in `frame.json`. The reason is repeated in the ledger's status line. Read it and decide whether it still holds.
- `NO_DISSENT`: every hat said `no_issue` on every option. Recheck the falsifiers before trusting that.
- `SEQUENTIAL_MODE`: the hats shared a context. Say so in the decision.
- `FEW_HATS`: fewer than three hats. Add one, or say the panel is thin.
- `ROUND2_UNNEEDED`: round two ran without a disagreement. It adds nothing; say why it was run.
- `CONSENSUS_IN_LEDGER`: a hat's own text says something like "the panel agreed" or "majority", and it was copied into the ledger. Hats cannot speak for the panel. Do not carry the phrase into `decision.md`, where it halts as `CONSENSUS_CLAIMED`; ignore the warning only when the word means something else, such as a consensus protocol.

## Example

The trial in `evals/elicitation-judgement/fixtures/csv-import-trial/` is a three-hat panel (black, green, frontline) on how an internal tool should import an uploaded file. It has one round of independent verdicts and was checked unedited. Its ledger shows where the hats disagreed and what would settle each point.
