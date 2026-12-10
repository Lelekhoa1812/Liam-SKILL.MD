# What earns a line

Read this when deciding whether a rule belongs in an instruction file, rewriting a weak one, or settling the ledger for an existing file.

## The question to ask of every line

Would an agent act differently on a real task here if this line were gone? Weigh it by what a miss costs, not by whether the fact is discoverable. A fact the agent could find in two minutes still earns a line if the agent will not think to look before it acts (for example that `pnpm test` at the root runs nothing). A fact the agent reads more accurately from the code does not earn a line even if it is important, because the copy goes stale and the agent then trusts the copy.

## Usually earns a line

| Kind | Example | Why it earns its place |
| --- | --- | --- |
| A command where the obvious guess is wrong | "Run `uv run pytest`, not `pytest`: the bare command uses the system interpreter and misses the project's dependencies." | The agent acts on the first plausible command. |
| A command caveat config files do not say | "Integration tests need `docker compose up -d db` first; without it they hang for ten minutes." | Found only after the failure. |
| Policy | "Never push to `main`; open a pull request, because `main` deploys to production." | The code cannot express it. |
| Generated or frozen paths | "Do not edit `src/gen/`; run `make codegen`, which overwrites it." | Edits there vanish silently. |
| A convention that differs from the ecosystem default | "Money is integer cents (`amount_cents`), never floats, because rounding errors reached invoices before." | Agents follow the common default unless told. |
| A rule that spans components | "Every write to `orders` goes through `OrderService`, because it also writes the audit log." | The agent editing one file cannot see the other. |
| Required versions | "Node 22 (see `.nvmrc`); Node 20 fails on the `using` syntax in `src/db/`." | The agent's own environment answers first and wrongly. |
| An observed pitfall | See [pitfalls-and-upkeep.md](pitfalls-and-upkeep.md). | Real mistakes predict future ones; guessed traps do not. |
| A pointer with an observable trigger | "Before changing anything in `infra/`, read `infra/README.md`." | A trigger the agent can see beats one it must judge ("when the task is complex"). |

## Usually does not

| Content | Where it goes instead |
| --- | --- |
| Directory tours, file maps, stack lists | Nowhere: the agent lists folders itself, and the copy is wrong after the next rename. |
| Style a formatter or linter enforces | The tool's config. Delete the prose once the check runs in CI. |
| Language or framework defaults ("write tests", "use meaningful names") | Nowhere: the model already does this. |
| Pasted code, changelog entries, fast-changing numbers | The code, the changelog, a dashboard. |
| Plans and intentions ("we are moving to GraphQL") | The issue tracker or a spec. An agent that reads intent as current state writes code for a system that does not exist yet. |
| How a rule was discovered | The commit or pull request that added it, linked from the rule. |
| Habits of a single developer | Their own agent config, outside the repository. |
| Secrets, private hostnames, or anything that must not become public | The secret store or private runbooks, never a committed file. |

## Rewriting weak rules

| Weak | Better |
| --- | --- |
| Write clean code following best practices. | Delete it. If a specific practice matters, name it and the check: "Functions over 60 lines fail `ruff` rule `PLR0915`; split them." |
| Handle errors properly. | "Wrap external calls in `retry()` from `src/net.ts`; raw `fetch` has no timeout and hung the worker twice." |
| Run tests as needed. | "Before pushing, run `make test`; for a quick loop run `pytest path/to/test_file.py`." |
| Be careful with migrations. | "Never edit a migration that has merged; add a new one. Released databases have already run the old file." |
| Don't use moment. | "Use `date-fns`, not `moment`: `moment` is not in the bundle budget and is being removed." |
| Keep files small. | Delete the prose and add a lint rule for file length, or name the threshold: "Split files over 400 lines." |

## The ledger

For an existing file, list every rule with one decision, so the user can see where each one went:

| Rule (short) | Decision | Reason or evidence | Destination |
| --- | --- | --- | --- |
| "Use 2-space indent" | delete | `.editorconfig` and `prettier --check` in CI already fail on it | |
| "Run `npm test`" | rewrite | the script was renamed to `test:unit` in `package.json` | same file |
| "Never edit `legacy/`" | keep | still frozen per the user | |
| "Format SQL with sqlfluff" | automate | no check yet; add `sqlfluff lint` to CI, keep the line until it runs | CI |
| Long API conventions section | move | only applies in `services/api/` | path-qualified lines at the root, or `services/api/AGENTS.md` once loading is verified |

Decisions are keep, rewrite, automate (keep the line until the check is live), move, or delete. A rewrite that drops part of a rule counts as a deletion of that part and is listed separately. A move into a file nothing loads is a deletion too.

Delete only on a named ground: stale (evidence named), enforced by a check that fails on the exact violation, contradicts a live rule and loses, or the user approved that line by name. A check that merely covers the same files does not count as enforcement.
