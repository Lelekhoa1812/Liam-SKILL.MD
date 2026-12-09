# Evidence

Contents: how to read this page; what the evidence supports; what is a design choice; sources; gaps.

Research was compiled in December 2026 from vendor documentation, papers and practitioner write-ups. **E** means supported by a cited source. **I** means an inference or default chosen by this skill and not validated. Several sources are anecdotal or one research group's own claim; those are marked.

## What the evidence supports (E)

| Rule or default | Support |
| --- | --- |
| Keep always-loaded files short (about 200 lines) | Claude Code docs set this target; Cursor guidance says keep rules under about 500 lines; context-degradation research (context rot, instruction-count studies) shows performance falls as input grows |
| Admit only non-derivable items | Vendor docs say to omit what the agent can read from code; an empirical study of repository context files found overviews did not help and non-standard practices did |
| Auto-generated context is not free | The same study found context files often did not improve task success and raised inference cost by more than 20%; LLM-written ones tended to do worse |
| Two tiers: committed rules are authoritative, auto memory is advisory | Codex and Claude Code docs both say memory is a recall aid, not the place for rules that must always apply |
| Learn only from trusted sources | Memory-injection research shows attackers can plant memories through ordinary interaction; a rules-file attack hid instructions in invisible Unicode; OWASP lists memory and context poisoning with mitigations (provenance, scanning writes, review, rollback, expiry) |
| Edit single entries, not whole files | One agentic-context study reports collapse when an LLM rewrote a whole evolving context (one group's result, not independently replicated); itemised updates with counters preserved detail |
| Supersede, do not edit, decisions | Nygard, MADR and cloud-vendor guidance all treat accepted records as immutable and use status plus supersession |
| Conflicting rules are resolved arbitrarily | Claude Code docs say contradictory instructions may be picked arbitrarily; agent decision-record write-ups say agents apply recorded decisions too rigidly |
| Zero-exception rules belong in tools | Claude Code best practices recommend hooks for rules that must always hold, and note prose is guidance, not enforcement |
| Review before writing shared files | A reflect-and-queue plugin and a retrospective command both write only after approval; one reported bug had personal memory written into a team repository's tracked file |
| Split episodic state from durable rules | Anthropic's long-running agent harness article and practitioner posts keep progress notes apart from conventions |

## Design choices (I)

- Promote at two observations. Reasonable and echoed by "second time" guidance, but no source validates two.
- About five proposals per batch. Taken from one retrospective tool's design.
- Review window and audit cadence. No source supports a particular interval.
- The `.learning/` directory layout and the closed status set.
- Verbatim quote required for each candidate.
- The precedence order in `safeguards.md`.
- Categorical ban on learned permission changes.
- The secret, personal-data and client-fact exclusion lists. No primary source on exclusion lists for agent instruction files was found; this is inferred from OWASP guidance and general practice.

## Sources

Vendor and standards documentation:

- Claude Code memory: https://code.claude.com/docs/en/memory
- Claude Code best practices: https://code.claude.com/docs/en/best-practices
- Anthropic, effective context engineering: https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- Anthropic, harnesses for long-running agents: https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents
- Codex AGENTS.md and memories guides: https://learn.chatgpt.com/docs/agent-configuration/agents-md and https://learn.chatgpt.com/docs/customization/memories.md?surface=app
- OpenCode rules: https://opencode.ai/docs/rules/
- AGENTS.md convention: https://agents.md
- OWASP agentic applications, memory and context poisoning: https://genai.owasp.org/agentic-applications-2026/asi06-memory-context-poisoning/

Decision records:

- Nygard: https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions
- MADR: https://adr.github.io/madr/
- AWS ADR process: https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/adr-process.html
- Zimmermann on ADR creation: https://ozimmer.ch/practices/2023/04/03/ADRCreation.html
- Spotify on when to write an ADR: https://engineering.atspotify.com/2020/04/when-should-i-write-an-architecture-decision-record
- Coding agents and decision records (practitioner, anecdotal): https://oreilly.com/radar/coding-agents-love-decision-records/

Papers (arXiv):

- Reflexion 2303.11366; Generative Agents 2304.03442; Voyager 2305.16291; ExpeL 2308.10144
- Mem0 2504.19413 (authors' own results)
- ACE, agentic context engineering 2510.04618 (one group's results)
- Memory injection attack on agents 2503.03704
- Instruction-count degradation 2507.11538
- Repository context files and task success 2602.11988

Other:

- Context rot: https://www.trychroma.com/research/context-rot
- Rules-file backdoor: https://www.pillar.security/blog/new-vulnerability-in-github-copilot-and-cursor-how-hackers-can-weaponize-code-agents (security vendor write-up)
- A practitioner essay on self-improving agents (not linked; outside projects are unnamed by policy)
- A community plugin that reflects on a session and queues proposed memories for review (not linked, same policy)
- Retrospective command: https://every.to/compound-engineering/guides/ce-retro/
- Sleep-time agents: https://docs.letta.com/guides/agents/sleep-time-agents

## Gaps

- Cursor's own documentation could not be fetched during research, so Cursor details are medium confidence.
- No study measures correction-detector accuracy, expiry intervals or approval fatigue.
- No study measures poisoning through agent-written instruction files specifically, or the staleness of agent-authored rules.
- Most evidence on agents and decision records is practitioner-level and anecdotal.
- Some recent arXiv identifiers appeared only in search results; check them before citing.
