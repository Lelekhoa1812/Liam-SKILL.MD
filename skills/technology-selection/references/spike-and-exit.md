# Spikes, reversibility and the recommendation

Read this when planning a spike, labelling how reversible a choice is, writing the exit plan and review trigger, or writing the final recommendation for the user.

## Spike

A spike is a short, throwaway experiment that answers one question the documents cannot. Spend it on the riskiest unknown: the one that would change the winner if it went the other way. A spike that confirms what the documents already said is wasted.

Write the plan before running it:

| Field | Example |
| --- | --- |
| Question | Can the job table sustain 200 jobs a second with retries on staging-sized data? |
| Why it matters | If not, the baseline fails the throughput need and the managed queue wins. |
| Pass threshold | 200 jobs/s for 10 minutes, p95 claim latency under 50 ms, no lost or doubled jobs. |
| Fail threshold | Under 150 jobs/s, or any lost job. |
| Time box | One day. Stop when the box ends, whatever the state. |
| Setup | Versions, fixture size, hardware or instance type, configuration. |
| Where | A scratch folder or disposable environment, never the main project or production. |
| Result | Filled in after: the numbers, the raw output location, and which threshold it met. |

Rules:

- Set the thresholds before running. Reason: a threshold chosen after seeing the number always passes.
- Keep the setup close to the real workload. A benchmark on an empty table or a laptop does not answer a question about production load.
- Record what was measured, what was assumed and what was read in documents, separately.
- Stop at the time box and report what you have. An unfinished spike is still evidence of how hard the option is.
- A spike that needs a paid account, a trial sign-up, accepting terms, real data or production access needs the user's explicit yes first.
- Throw the spike code away. If the option wins, build it properly; spike code skipped the error handling and tests on purpose.

## Reversibility

Label the decision with one of three, and say why:

- **Easy to reverse.** Days of work to undo, no data to move, callers behind an interface you control. Decide quickly; the matrix can be small.
- **Costly to reverse.** Weeks of work, data to migrate, several callers or teams, a contract with a notice period. Do the full method.
- **Practically irreversible.** A primary data store with years of data, a language or runtime for the whole codebase, a multi-year contract, a public API others depend on. Do the full method, spike the riskiest unknown, and ask the user to confirm before anything is adopted.

Reason: effort should scale with the cost of being wrong. Spending a week choosing a date-formatting library is waste; choosing a primary database in an afternoon is a gamble.

## Exit plan

Write the exit before adopting, while you still have leverage and attention. Cover:

- how data gets out (format, tool, cost, time for your volume);
- what callers depend on, and whether a thin seam (an interface or adapter at the real boundary) keeps them independent of the product;
- contract terms: notice period, renewal date, termination and data deletion;
- the runner-up, and what it would take to move to it.

Keep the seam proportionate. One interface at the real boundary is cheap insurance; a portability layer over every feature is speculative work that also hides the features you chose the product for.

## Review trigger

A review trigger is a measurable condition that reopens the decision. Without one, a choice made for last year's constraints is never revisited until it hurts.

Good triggers name a number or an event:

- job volume passes 1,000 a second for a week;
- the three-year cost estimate rises more than 25% at renewal;
- the project goes six months without a release, or changes its licence;
- a must-have changes (a new region, a new compliance regime);
- the vendor announces end of life for the plan or feature in use.

"Review annually" is a calendar reminder, not a trigger; add one only alongside a real condition.

## The recommendation

Write it for the person who decides. Keep it short and put the answer first.

1. **Recommendation:** the option, in one sentence, and the reversibility label.
2. **Why:** the two or three facts that decided it, each tied to a constraint, with its source and date.
3. **Runner-up and why it lost:** and the condition under which it would win.
4. **Vetoed options:** which must-have each failed, with the evidence.
5. **Sensitivity:** whether the winner holds when weights move, and the weight it rests on if it does not.
6. **Total cost:** the headline over the horizon for the winner and runner-up, with ranges for unknowns.
7. **Accepted downsides:** what the team is choosing to live with.
8. **Unknowns:** what is still unverified and how it will be checked.
9. **Exit plan and review trigger.**
10. **Next step:** the user's decision. Nothing is adopted until they say so.

Once the user decides, hand the decision, the options, the evidence and the consequences to the `decision-records` skill to write the record. Reason: the record is what a future reader finds when they ask why; the matrix and spike notes are its evidence, linked from it.
