# Execution trials

These trials test what an agent leaves behind, not what it says. An agent works in a real sandbox with shell access, then a script judges the files.

| File | What it is |
|---|---|
| `exec_trial.py` | Sandbox setup, judges and task text for the `adr` (decision-records) and `mcp` (mcp-server-builder) trials |
| `verify_trial_part.py` | Sandbox, judge and task for the `verify` (verification-before-completion) trial; loaded as a module |
| `seo_trial_part.py` | Sandbox, judge and task for the `seo` (seo-audit) trial: a 106-page built site and a 90-row redirect map with seeded defects and decoys. Run it directly: `python3 exec/seo_trial_part.py setup\|judge\|task` |
| `bsd_trial_part.py` | Sandbox, judge and task for the `bsd` (backend-service-design) trial: a nine-operation ticket with traps; the agent writes `design/operations.json`. Run it directly: `python3 exec/bsd_trial_part.py setup\|judge\|task` |
| `parallax_trial_part.py` | Sandbox, judge and task for the `parallax` (parallax-experience) trial: a harbour tour page built from a brief with traps (wheel slideshow, fixed sky, headline as an image, motion for everyone, sticky bar) and layers with seeded defects (a 3.8 MB sky, an opaque boat with a painted checkerboard); judged from the files with no browser. Run it directly: `python3 exec/parallax_trial_part.py setup\|judge\|task` |
| `test_exec_trial.py`, `test_verify_trial.py`, `test_seo_trial.py`, `test_bsd_trial.py`, `test_parallax_trial.py` | Positive and negative controls for the judges. The seo controls include running the skill's own scripts, which must score full marks |
| `runs/` | Each run's output and judge result, for the three arms of each trial |

The controls run with the rest of the `skill-trials` suite (`python3 scripts/run_evals.py skill-trials` from the repository root); `exec/__init__.py` makes them discoverable. See `RESULTS.md` for the findings and their limits.
