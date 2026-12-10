# Evidence, total cost, licence and viability

Read this when gathering evidence for the options, estimating what each costs over its life, checking a licence, or judging whether a project or vendor will still be there.

## Contents

- [Where each fact lives](#where-each-fact-lives)
- [Recording evidence](#recording-evidence)
- [Evidence that misleads](#evidence-that-misleads)
- [Total cost](#total-cost)
- [Licence compatibility](#licence-compatibility)
- [Project and vendor viability](#project-and-vendor-viability)
- [Working offline](#working-offline)

## Where each fact lives

Go to the source that owns the fact. A secondary page (a blog, a comparison site, a forum answer, a model's memory) can point you somewhere, but it cannot be the evidence.

| Fact | Primary source | Watch for |
| --- | --- | --- |
| Current version, what changed | Release notes or changelog; the package registry entry | Marketing pages lag releases; a "latest" badge may be a pre-release. |
| Support or end-of-life dates | The project's or vendor's published support policy | Long-term-support branches with different dates from the main line. |
| Price | The vendor's pricing page and its calculator, on the date read | Per-seat, per-request, egress, minimums, tier cliffs, annual commitment. |
| Quotas and hard limits | The service's limits or quotas page | Soft limits that need a ticket; per-account versus per-region limits. |
| Regions and data residency | The regions or availability page for that exact feature | A service available in a region while one of its features is not. |
| Licence | The licence file at the release tag you would use, and the package metadata | A licence changed between versions; different licences for server and client parts. |
| Security record | The project's advisories page and a vulnerability database (for example the OSV or CVE records) | Advisories open for months; fixes only in a paid edition. |
| Maintenance health | The repository: release history, commit history, issue and pull request activity | Activity from one person; issues closed by a bot, not fixed. |
| Behaviour under your load | Your own spike, with the fixture and versions recorded | A vendor benchmark on hardware and data unlike yours. |
| Contract terms | The signed or proposed agreement, the service terms, the data processing terms | Terms that allow price or feature changes at renewal. |

## Recording evidence

For every score or must-have verdict, write:

- what you observed, in one sentence a reviewer can check;
- where (URL, file path at a commit, or spike folder);
- the date you read it, `YYYY-MM-DD`;
- the version or plan it applies to, when there is one.

Reason: a recommendation is only as current as its oldest fact. Dates let the reviewer see which facts need re-reading before the decision is acted on, and `option_matrix.py` warns when they are older than the limit you set. Tighten the limit for prices and quotas (`max_age_days` on that criterion), which move fastest.

Mark anything you could not verify as **unverified**, keep it out of the scores, and list it under the recommendation's unknowns. Never fill the gap from memory: versions, prices and limits change faster than any memory is refreshed, and a confident wrong number is worse than a stated unknown.

## Evidence that misleads

- **A vendor's benchmark.** Run on their choice of workload, hardware and configuration. Use it to decide what to measure, not as the measurement.
- **Popularity.** Stars, downloads and survey rankings say how many people tried something, not whether it meets your constraints.
- **List price as the bill.** The bill includes usage, transfer, support plans and the tier you will need in a year, not the tier you start on.
- **"Unlimited" or "infinitely scalable".** Every service has a limit; find the documented one or the one in the terms.
- **A demo.** Shows the path the presenter chose. Ask for, or test, the path your constraints name.
- **Your own preference.** Familiarity is a real criterion (skills), so score it there, openly, rather than letting it leak into every other score.

## Total cost

Count cost over a stated horizon (three years is a common choice) and for each option, including the baseline. Where a number is unknown, give a range and say what would narrow it; do not invent precision.

| Component | Questions |
| --- | --- |
| Licence or subscription | Price at the tier you will actually need; growth with users, seats, cores or requests; minimum commitment. |
| Hosting and usage | Compute, storage, transfer out of the provider, cross-zone traffic, backups, non-production environments. |
| Operations | Patching, upgrades, monitoring, on-call, incident time, backup and restore drills. Self-hosting moves this from the bill to the team. |
| Build and integration | Work to adopt it: adapters, authentication, data model changes, tests, CI. For build-in-house, the whole build plus ongoing maintenance. |
| Skills and hiring | Training time, slower delivery while learning, how hard it is to hire people who know it. |
| Migration | Moving data and callers from the current choice, running both during the cutover, and the risk of the move itself. |
| Lock-in and exit | What leaving would cost: proprietary APIs, data export format and fees, contract notice periods, rewrites of callers. |

**Build versus buy.** Buying moves cost from build and operations to subscription and exit. Building keeps control and moves cost to maintenance, which never ends. Compare the two over the same horizon, and count the maintenance of a build honestly: someone keeps it patched and on-call for as long as it runs. Prefer buying for capabilities that do not set the product apart and are well served by the market; prefer building only when the capability is core, the market options fail a must-have, or the exit cost of buying is higher than the build.

**The baseline has costs too.** Keeping the current stack is not free: count its known pain (incidents, workarounds, slow delivery) as cost. But a change must pay for its migration and exit risk on top of matching the baseline, not merely beat it on paper.

## Licence compatibility

1. Identify the licence from the licence file at the exact version you would adopt, not from a README badge or memory. Note the SPDX identifier.
2. Check how you will use it: linked into a distributed binary, run as a network service, modified, or only called over an API. Obligations differ by use.
3. Compare with the project's licence policy (often an allow list of SPDX identifiers). If there is no policy, ask the user rather than deciding.
4. Check the licences of what it pulls in, not just the top package.
5. Check the history: a project that moved from an open licence to a source-available or commercial one once may move again. Record it as a viability risk.

Broad groups, for orientation only (the policy and the licence text decide):

| Group | Typical obligation |
| --- | --- |
| Permissive | Keep the notice. Few restrictions. |
| Weak copyleft | Share changes to the library itself. |
| Strong copyleft | Distributing a combined work may require releasing its source under the same terms. |
| Network copyleft | Offering it as a network service may trigger the source obligation. |
| Source-available or commercial | Read the terms: field-of-use limits, competing-service bans, user or revenue thresholds. |

Licence questions with legal weight go to the user and, through them, to whoever owns legal review. Say what you found and where; do not give a legal opinion.

## Project and vendor viability

For an open-source project:

- releases on a steady cadence, with a changelog and upgrade notes;
- more than one active maintainer, ideally from more than one organisation;
- security advisories published and fixed within a reasonable time;
- issues answered by people, and breaking changes announced ahead;
- a governance or funding arrangement that does not hang on one sponsor.

For a vendor:

- how long the product has existed and whether it is core to the vendor's business;
- a published deprecation policy and notice period;
- a data export path in an open format, and what it costs;
- the terms on price changes at renewal and on account termination;
- support terms that match your incident needs.

A low score here is not automatically a veto, but it raises the cost of exit and should shorten the review trigger.

## Working offline

When you cannot reach the primary sources, say so at the top of the recommendation, mark every price, limit, version and support date as unverified, and make the recommendation provisional until those facts are read. Do not present a recommendation built on unverified facts as settled.
