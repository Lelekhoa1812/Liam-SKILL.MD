# Evaluating a skill

Read this when you run the trigger test, the with-and-without outcome test, grade assertions, or decide whether to keep a rule.

## Contents

1. Offline trigger proxy
2. Real trigger test
3. Outcome test with and without the skill
4. Assertions and grading
5. Train and validation split
6. Decide: keep, cut or retire

## 1. Offline trigger proxy

Run `python3 <skill-dir>/scripts/trigger_eval.py <skill-dir> <queries.json>`. The queries file is JSON:

```json
{"should_trigger": ["...", "..."], "should_not": ["...", "..."]}
```

The script counts content words shared with the description and predicts a trigger at `--min-hits` shared words (default 2). It runs no agent. Use it to find a should-trigger query that shares no vocabulary with the description, and to compare two wordings quickly. Do not use its agreement percentage as evidence that the skill triggers.

## 2. Real trigger test

Write 8 to 10 should-trigger queries and 8 to 10 should-not queries. Make the should-trigger set vary in phrasing (formal, casual, a typo), in explicitness (some name the domain, some only describe the need), and in length (a terse request and a long one with paths and backstory). Make the should-not set mostly near misses: queries that share words with the skill but need something else.

Run each query three times through an agent that has the skill installed and can see its full catalogue. Count the runs in which the agent loads the skill's SKILL.md. The trigger rate is loads divided by runs.

- A should-trigger query passes when its rate is at least 0.5.
- A should-not query passes when its rate is below 0.5.

Read the agent's tool or skill-loading log to see whether the skill was loaded. Do not infer a load from the answer's content. Three runs is a starting point, not a statistic; state the run count in the report.

## 3. Outcome test with and without the skill

Pick two or three realistic prompts, the kind a user would type, including at least one that is vague or has an edge case. For each prompt, run two clean sessions:

- with the skill installed;
- without it, or with the previous version of the skill if you are improving one (copy the old folder to a snapshot first and point the run at the snapshot).

Each run starts with no leftover context from the authoring session. Save the outputs, the run's token count and its duration. Read the transcripts. Look for wasted steps, instructions the agent ignored, and instructions it followed too literally.

## 4. Assertions and grading

Write assertions after the first outputs, not before. Good assertions are checkable: "the output is valid JSON", "the report lists at least three findings with file and line", "no command was run that modifies the project". Weak assertions such as "the output is good" cannot be graded. Do not require an exact phrase when a correct answer could word it differently.

Grade each assertion PASS or FAIL with evidence quoted from the output. Require concrete evidence for a PASS: a heading that says "Summary" over one vague sentence is a FAIL. Where a check can be a script, use a script; it is more reliable than a judge and it can be reused.

Then read the pattern:

- An assertion that passes in both configurations tells you nothing about the skill. Remove it or make it harder.
- An assertion that fails in both may be broken or the case may be too hard. Fix the assertion before changing the skill.
- An assertion that passes only with the skill shows what the skill is worth. Find the rule that caused it and keep that rule.
- The same case passing on some runs and failing on others means the instruction is ambiguous. Add the example or the reason that removes the ambiguity.

## 5. Train and validation split

When you revise the description or the rules against the queries, split the queries about 60/40 into train and validation, keeping the same mix of should-trigger and should-not in each part. Shuffle once and keep the split fixed across iterations.

Change the skill only from train failures. Use the validation results to judge whether a change generalises. Pick the iteration with the best validation result, which may not be the last one. Avoid adding the exact words of a failed query; find the concept behind it and address that. Five iterations is usually enough. If nothing improves, suspect the queries (too easy, too hard or mislabelled) before the wording.

## 6. Decide: keep, cut or retire

For each rule, ask whether removing it would change a graded outcome in the outcome test. If not, cut it. A skill that is shorter and passes the same assertions is better.

Retire the whole skill when the bare agent matches it on the assertions across runs and the trigger test shows the skill adds nothing new to the agent's choices. Delete it, or move its single useful rule into a neighbouring skill, and say so in the report. Do not keep a skill because it was expensive to write.

Report the cost as well as the benefit. A skill that adds a little time and tokens for a large gain in graded assertions is worth keeping; one that doubles tokens for a small gain may not be.
