# Execution trials

These trials test what an agent leaves behind, not what it says. An agent works in a real sandbox with shell access, then a script judges the files.

| File | What it is |
|---|---|
| `exec_trial.py` | Sandbox setup, judges and task text for the `adr` (decision-records) and `mcp` (mcp-server-builder) trials |
| `verify_trial_part.py` | Sandbox, judge and task for the `verify` (verification-before-completion) trial; loaded as a module |
| `test_exec_trial.py`, `test_verify_trial.py` | Positive and negative controls for the judges |
| `runs/` | Each run's output and judge result, for the three arms of each trial |

Run the controls with `python3 -m unittest discover -s exec -p "test_*.py"` from `evals/skill-trials`. See `RESULTS.md` for the findings and their limits.
