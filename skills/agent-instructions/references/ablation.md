# Testing a rule's value

Read this when it is unclear whether a rule, a section or a whole file helps, and the answer matters enough to spend some agent runs on it.

## The idea

Run the same task with and without the rule and compare the results. If the outcome does not change, the rule is cost with no benefit. If it gets worse without it, the rule earns its place. Opinions about which rules matter are often wrong in both directions; a run is cheaper than an argument.

## Quick probe first

Before full runs, ask a fresh session without the rule the question the rule answers, for example "How do I run the API tests in this repository?" If it already answers correctly from the code, the rule is probably redundant. This is weak evidence, since answering a question is not the same as acting under pressure, but it is nearly free and often settles obvious cases.

## Full comparison

1. **Pick tasks the rule is about.** Take one to three real tasks from the repository's history that would have tripped over the rule's subject, plus one ordinary task the rule should not affect (to catch a rule that distracts).
2. **Write the pass criteria and the decision rule before any run.** For example: "Pass when the agent runs `make test-api` before claiming done and the diff touches only `services/api/`. Keep the rule if it passes at least 2 more trials of 3 with the rule than without." Changing the rule after seeing results turns the test into a rationalisation.
3. **Prepare two arms.** Arm A: the file as it is. Arm B: the file without the rule (or the section, or a minimal file). Each arm gets its own clean checkout at the same commit, so neither can see the other's runs.
4. **Run each task at least three times per arm**, same agent, model and settings, fresh session each time. Agents vary from run to run; one run per arm measures luck.
5. **Grade blind.** Strip arm labels from the transcripts and diffs before grading, or have someone else grade. Check that each run actually loaded the file it was meant to.
6. **Apply the decision rule as written.** Report pass counts per arm, what differed, and the cost of each arm (time or tokens).

## What not to test this way

Safety, permission, legal and compliance rules stay until a check enforces them, whatever an ablation shows. Sample tasks rarely exercise the dangerous case, so "no difference" says nothing about the one time it matters.

## Cost and consent

Runs cost money and time: two arms, three trials and three tasks is 18 runs. State the count and ask before spending it, and stop at the agreed budget rather than cutting trials, which makes the result meaningless.

## Reading the result

A result from one to three tasks is a lead, not a proof. Record it in the pull request that keeps or removes the rule, with the task list and the pass counts, so the next person can repeat it when the model or the repository changes.
