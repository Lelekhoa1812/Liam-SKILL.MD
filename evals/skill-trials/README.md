# Skill trials

A cheap, repeatable check that a skill changes what an agent says it will do.

- `tasks/<skill>.txt`: one scenario with pressure on a non-obvious rule. The agents read only this, so the rubric never leaks into the without-skill arm.
- `specs/<skill>.json`: the regex rubric (`checks`) for that task.
- `runs/<skill>/with-N.md`, `without-N.md`: one answer per run.
- `score.py`: scores the runs against the specs. `python3 evals/skill-trials/score.py [skill ...]`.
- `RESULTS.md`: the latest run and how far to trust it.

To rerun: give an agent the SKILL.md plus `tasks/<skill>.txt` for the with arm, and only the task for the without arm; have each write its answer to `runs/<skill>/`; then run `score.py`. Answers are prose, so no commands are run. Do not edit a rubric after seeing results without saying so in `RESULTS.md`.

## Execution trials

`exec/exec_trial.py` builds a sandbox (`setup adr|mcp <dir>`), and after an agent has worked in it, judges the files (`judge adr|mcp <dir>`). `exec/test_exec_trial.py` holds the controls for the judges. `exec/runs/` keeps each run's output and its judge result.
