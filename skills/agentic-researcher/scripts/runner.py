#!/usr/bin/env python3
"""Run one experiment command reproducibly and write run.json as evidence.

For each seed, creates <out>/seed-<seed>-<timestamp>/ holding stdout.txt, stderr.txt and run.json with the
command, working folder, seed, start and end time, wall time, exit code, timeout flag, Python and platform,
git commit and dirty flag, the SHA-256 of the preregistered plan and of each declared input file, and any
metrics the command wrote. Standard library only (Python 3.8+).

The command receives two environment variables:
  RESEARCH_SEED     the seed for this run; use it to seed every random number generator
  RESEARCH_RUN_DIR  this run's folder; write metrics.json here ({"name": number, ...}) to have it recorded

Timeouts are a safety guard for one run, not a research budget. Omit --timeout to let a run take as long
as it needs; set one when a hung run would block the programme.

Exit codes: 0 every run exited 0, 1 usage or file problem, 4 at least one run failed or timed out.

Example:
  runner.py --out .research/experiments/E-1/runs --plan .research/experiments/E-1/plan.md \\
            --seeds 1,2,3 --timeout 1800 --input data/train.csv -- python train.py --epochs 5
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

EXIT_OK, EXIT_USAGE, EXIT_RUN_FAILED = 0, 1, 4
# names that usually hold credentials; values with user:password@ in a URL are refused too
SECRET_WORDS = ("KEY", "TOKEN", "SECRET", "PASSW", "CREDENTIAL", "AUTH", "COOKIE", "SESSION", "PRIVATE", "DSN")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_info(cwd: Path) -> dict:
    def run(*args: str) -> str | None:
        try:
            out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            return None
        return out.stdout.strip() if out.returncode == 0 else None

    commit = run("rev-parse", "HEAD")
    if commit is None:
        return {"commit": None, "dirty": None}
    status = run("status", "--porcelain")
    return {"commit": commit, "dirty": bool(status)}


def parse_seeds(text: str) -> list[int]:
    seeds: list[int] = []
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part[1:]:
            lo, hi = part.split("-", 1)
            seeds.extend(range(int(lo), int(hi) + 1))
        else:
            seeds.append(int(part))
    if not seeds:
        raise ValueError("no seeds given")
    if any(seed < 0 for seed in seeds):
        raise ValueError("seeds must be non-negative integers")
    if len(set(seeds)) != len(seeds):
        raise ValueError("seeds must be distinct")
    return seeds


def kill_tree(proc: subprocess.Popen) -> None:
    try:
        if os.name == "posix":
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
    except (ProcessLookupError, PermissionError, OSError):
        pass


def run_once(command: list[str], seed: int, out: Path, cwd: Path, timeout: float | None,
             plan_sha: str | None, inputs: dict[str, str], env_keys: list[str]) -> dict:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_dir = out / f"seed-{seed}-{stamp}"
    run_dir.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, RESEARCH_SEED=str(seed), RESEARCH_RUN_DIR=str(run_dir.resolve()), PYTHONHASHSEED=str(seed % 4294967296))
    started = dt.datetime.now(dt.timezone.utc)
    t0 = time.monotonic()
    timed_out = False
    with (run_dir / "stdout.txt").open("wb") as so, (run_dir / "stderr.txt").open("wb") as se:
        try:
            proc = subprocess.Popen(command, cwd=cwd, env=env, stdout=so, stderr=se,
                                    start_new_session=(os.name == "posix"))
        except OSError as exc:
            se.write(f"could not start command: {exc}\n".encode())
            exit_code = 127
        else:
            try:
                exit_code = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                kill_tree(proc)
                exit_code = proc.wait()
    wall = time.monotonic() - t0
    metrics = None
    metrics_path = run_dir / "metrics.json"
    if metrics_path.is_file():
        try:
            metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            metrics = {"_error": "metrics.json is not valid JSON"}
    record = {
        "command": command,
        "cwd": str(cwd),
        "seed": seed,
        "started": started.isoformat(timespec="seconds"),
        "ended": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "wall_seconds": round(wall, 3),
        "exit_code": exit_code,
        "timed_out": timed_out,
        "timeout_seconds": timeout,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "git": git_info(cwd),
        "plan_sha256": plan_sha,
        "inputs_resolved": inputs,
        "env": {k: os.environ.get(k) for k in env_keys},
        "metrics": metrics,
        "stdout": "stdout.txt",
        "stderr": "stderr.txt",
    }
    (run_dir / "run.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    record["run_json"] = str(run_dir / "run.json")
    return record


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="runner.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", required=True, help="folder that receives one sub-folder per run")
    p.add_argument("--seeds", default="0", help="comma list or ranges, e.g. 1,2,3 or 1-5 (default 0)")
    p.add_argument("--timeout", type=float, help="seconds before one run is killed (safety guard; default none)")
    p.add_argument("--plan", help="preregistered plan.md; its hash is recorded so lab.py can match runs to the lock")
    p.add_argument("--input", action="append", default=[], help="data or config file to fingerprint (repeatable)")
    p.add_argument("--env", action="append", default=[], help="environment variable name to record (repeatable; never secrets)")
    p.add_argument("--cwd", default=".", help="working folder for the command")
    p.add_argument("command", nargs=argparse.REMAINDER, help="the command, after --")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    command = args.command[1:] if args.command and args.command[0] == "--" else args.command
    if not command:
        print("error: give the command after --", file=sys.stderr)
        return EXIT_USAGE
    try:
        seeds = parse_seeds(args.seeds)
    except ValueError as exc:
        print(f"error: --seeds: {exc}", file=sys.stderr)
        return EXIT_USAGE
    if args.timeout is not None and args.timeout <= 0:
        print("error: --timeout must be positive", file=sys.stderr)
        return EXIT_USAGE
    cwd = Path(args.cwd).resolve()
    plan_sha = None
    if args.plan:
        plan = Path(args.plan)
        if not plan.is_file():
            print(f"error: plan {plan} not found", file=sys.stderr)
            return EXIT_USAGE
        plan_sha = sha256_file(plan)
    inputs = {}
    for raw in args.input:
        path = Path(raw)
        if not path.is_file():
            print(f"error: input {raw} not found", file=sys.stderr)
            return EXIT_USAGE
        inputs[str(path.resolve())] = sha256_file(path)
    secret_like = [k for k in args.env if any(w in k.upper() for w in SECRET_WORDS)
                   or re.search(r"://[^/\s]*:[^/\s]*@", os.environ.get(k, ""))]
    if secret_like:
        print(f"error: refusing to record secret-looking variables: {', '.join(secret_like)}", file=sys.stderr)
        return EXIT_USAGE
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    summary = []
    for seed in seeds:
        rec = run_once(command, seed, out, cwd, args.timeout, plan_sha, inputs, args.env)
        summary.append({k: rec[k] for k in ("seed", "exit_code", "timed_out", "wall_seconds", "metrics", "run_json")})
    print(json.dumps({"runs": summary}, indent=2))
    return EXIT_OK if all(r["exit_code"] == 0 and not r["timed_out"] for r in summary) else EXIT_RUN_FAILED


if __name__ == "__main__":
    sys.exit(main())
