# Team overrides

A team often agrees with a skill but needs a few extra rules of its own: a ticket id in every commit subject, a second reviewer for migrations, a house test command. Forking the skill to add three lines means missing every later fix to it. An override keeps the skill as installed and adds the team's rules beside it, in the project's own repository.

## The convention

1. Put one file per adjusted skill in the project:

   ```text
   <project>/.agents/overrides/<skill-name>.md
   ```

   The file name is the skill's `name`. The file starts with `# Overrides for <skill-name>` and holds a short list of rules, each with its reason:

   ```markdown
   # Overrides for git-commit-hygiene

   - Start every commit subject with the ticket id, because release notes are built from it.
   - Ask before amending a pushed commit, because the team shares feature branches.
   ```

2. Tell every agent to read overrides by pasting one block into the project's `AGENTS.md` (or `CLAUDE.md`, or the agent's own rules file). Print it with:

   ```bash
   python3 scripts/overrides.py snippet
   ```

   The block tells the agent to read `.agents/overrides/<skill-name>.md` straight after the skill's `SKILL.md`, to follow both, to let the override win a conflict, and to say which override it applied.

3. Check the folder before committing, locally or in CI:

   ```bash
   python3 scripts/overrides.py check <project>
   ```

   `python3 scripts/overrides.py new <skill-name>` prints a starter file.

## What an override can and cannot do

An override can add rules, tighten them, and point the skill at the project's own commands, folders and owners. It cannot relax the rules this library treats as fixed:

| Protected rule | Why it is fixed |
| --- | --- |
| No agent attribution in commits, pull requests or release notes | The repository's history belongs to its people; the rule is identical in every skill |
| Ask before destructive or outward actions (deleting, pushing, publishing, sending, migrating production) | The person who owns the outcome decides; an override written months ago cannot give consent for today's action |
| Keep secrets out of output, logs and files | An override is a file anyone with repository access can edit |
| Run hooks, tests and checks; no `--no-verify`, no force-push, no merge without review | These are the controls that catch the agent's own mistakes |

`overrides.py check` rejects lines that would relax one of these, such as "skip the tests", "do not ask before deleting" or "print the token". It accepts the negated, tightening form ("never print secrets"). The check uses patterns, not understanding, so a reviewer still reads every override.

## Keep overrides small

The checker fails a file over 60 lines (`--max-lines` changes the limit). A long override means the team disagrees with the skill. Propose a change to the skill instead, so everyone gets the fix, or keep a deliberate fork under a different name.

## How well agents honour it

The convention relies on the agent reading the project's instructions file and following the pasted block. Agents that load `AGENTS.md`, `CLAUDE.md` or their own rules file at the start of a session can do this, but no agent enforces it. Each host has to be tested before a team depends on it: add an override with an observable rule (for example "end your first reply with OVERRIDE-OK"), load the skill, and check the reply. Record the result per agent and version, because instruction loading changes between releases.
