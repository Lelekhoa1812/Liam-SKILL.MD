#!/usr/bin/env python3
"""Check whether the external sources an adapted skill was read from have moved.

When ideas are adapted from someone else's skills, the reading is pinned to one full
commit (see references/adapting-external-skills.md). This script re-checks each pin:
has the source's branch moved, and if so, did any of the files we read change? A
changed file is a prompt to re-read it and decide whether our version needs the
change; it is never a reason to copy anything.

The pins file is JSON and should live outside the repository or in an ignored folder,
because it names the sources and this library does not:

  {"pins": [{"id": "source-a", "url": "https://example.org/owner/repo.git",
             "ref": "main", "commit": "<40-hex>", "paths": ["skills/foo/"],
             "read_on": "2026-12-11", "adopted_into": ["our-skill"]}]}

Usage:
  upstream_watch.py check --pins FILE [--clone-root DIR] [--max-age-days N] [--json]
  upstream_watch.py bump  --pins FILE --id ID --to SHA [--read-on YYYY-MM-DD]
  upstream_watch.py example

`check` runs only `git ls-remote`, and with --clone-root a metadata-only clone or fetch
plus `git diff --name-status` between the pinned and the current commit. It never checks
out files and never runs anything from the source.

Exit codes: 0 every pin current, 1 a pin moved, is unreachable or is due for a
re-read, 2 usage or input error. Standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable, List, Optional, Sequence

SHA = re.compile(r"^[0-9a-f]{40}$")
ID = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
TIMEOUT = 120
Runner = Callable[[Sequence[str]], "subprocess.CompletedProcess[str]"]


def default_runner(cmd: Sequence[str]) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(list(cmd), capture_output=True, text=True, timeout=TIMEOUT)


def load_pins(path: Path) -> List[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read pins file {path}: {exc}") from exc
    pins = data.get("pins") if isinstance(data, dict) else None
    if not isinstance(pins, list) or not pins:
        raise ValueError("pins file must hold {\"pins\": [ ... ]} with at least one pin")
    seen = set()
    for index, pin in enumerate(pins):
        where = f"pin {index + 1}"
        if not isinstance(pin, dict):
            raise ValueError(f"{where} is not an object")
        for key in ("id", "url", "commit"):
            if not isinstance(pin.get(key), str) or not pin[key].strip():
                raise ValueError(f"{where} needs a non-empty '{key}'")
        if not ID.match(pin["id"]):
            raise ValueError(f"{where}: id '{pin['id']}' must be lowercase letters, digits, '.', '_' or '-'")
        if pin["id"] in seen:
            raise ValueError(f"{where}: id '{pin['id']}' is used twice")
        seen.add(pin["id"])
        if not SHA.match(pin["commit"]):
            raise ValueError(f"{where}: commit must be the full 40-character hash, not a branch or short hash")
        if pin["url"].startswith("-"):
            raise ValueError(f"{where}: url must not start with '-'")
        paths = pin.get("paths", [])
        if not isinstance(paths, list) or not all(isinstance(p, str) and p and not p.startswith("-") for p in paths):
            raise ValueError(f"{where}: paths must be a list of repository paths")
        if pin.get("read_on") is not None:
            try:
                dt.date.fromisoformat(pin["read_on"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{where}: read_on must be YYYY-MM-DD") from exc
    return pins


def remote_head(pin: dict, run: Runner) -> Optional[str]:
    ref = pin.get("ref") or "HEAD"
    try:
        result = run(["git", "ls-remote", "--", pin["url"], ref])
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    wanted = {ref, f"refs/heads/{ref}", f"refs/tags/{ref}"}
    for line in result.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) == 2 and parts[1] in wanted and SHA.match(parts[0]):
            return parts[0]
    return None


def changed_paths(pin: dict, head: str, clone_root: Path, run: Runner) -> Optional[List[str]]:
    """Files under the pin's paths that differ between the pinned commit and head."""
    clone = clone_root / pin["id"]
    try:
        if not (clone / "HEAD").exists() and not (clone / ".git").exists():
            clone_root.mkdir(parents=True, exist_ok=True)
            done = run(["git", "clone", "--bare", "--filter=blob:none", "--quiet", "--", pin["url"], str(clone)])
        else:
            done = run(["git", "-C", str(clone), "fetch", "--quiet", "--filter=blob:none", "origin"])
        if done.returncode != 0:
            return None
        diff = run(["git", "-C", str(clone), "diff", "--name-status", pin["commit"], head, "--", *pin.get("paths", [])])
    except (OSError, subprocess.SubprocessError):
        return None
    if diff.returncode != 0:
        return None
    return [line for line in diff.stdout.splitlines() if line.strip()]


def check(pins: List[dict], run: Runner, clone_root: Optional[Path], max_age_days: Optional[int],
          today: Optional[dt.date] = None) -> List[dict]:
    today = today or dt.date.today()
    results = []
    for pin in pins:
        item = {"id": pin["id"], "pinned": pin["commit"], "adopted_into": pin.get("adopted_into", [])}
        head = remote_head(pin, run)
        if head is None:
            item.update(status="unreachable", head=None)
        elif head == pin["commit"]:
            item.update(status="current", head=head)
        else:
            item.update(status="moved", head=head)
            if clone_root is not None:
                item["changed"] = changed_paths(pin, head, clone_root, run)
                if item["changed"] == []:
                    item["status"] = "moved-no-watched-change"
        if max_age_days is not None and pin.get("read_on"):
            age = (today - dt.date.fromisoformat(pin["read_on"])).days
            item["age_days"] = age
            if age > max_age_days and item["status"] in ("current", "moved-no-watched-change"):
                item["status"] = "due-for-reread"
        results.append(item)
    return results


def bump(path: Path, pin_id: str, to: str, read_on: Optional[str]) -> dict:
    if not SHA.match(to):
        raise ValueError("--to must be the full 40-character commit hash you re-read")
    if read_on is not None:
        dt.date.fromisoformat(read_on)
    data = json.loads(path.read_text(encoding="utf-8"))
    load_pins(path)
    for pin in data["pins"]:
        if pin["id"] == pin_id:
            pin["commit"] = to
            pin["read_on"] = read_on or dt.date.today().isoformat()
            path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            return pin
    raise ValueError(f"no pin with id '{pin_id}'")


EXAMPLE = {
    "pins": [{
        "id": "source-a",
        "url": "https://example.org/owner/repo.git",
        "ref": "main",
        "commit": "0" * 40,
        "paths": ["skills/example/"],
        "read_on": "2026-01-31",
        "adopted_into": ["our-skill"],
    }]
}


def main(argv: Optional[List[str]] = None, run: Runner = default_runner) -> int:
    parser = argparse.ArgumentParser(description="Check whether pinned external sources have moved.")
    sub = parser.add_subparsers(dest="command", required=True)
    chk = sub.add_parser("check", help="compare each pin with the source's current commit")
    chk.add_argument("--pins", type=Path, required=True)
    chk.add_argument("--clone-root", type=Path, help="cache folder for metadata-only clones, to list changed files")
    chk.add_argument("--max-age-days", type=int, help="flag pins not re-read for this many days")
    chk.add_argument("--json", action="store_true")
    bmp = sub.add_parser("bump", help="record that a pin was re-read at a new commit")
    bmp.add_argument("--pins", type=Path, required=True)
    bmp.add_argument("--id", required=True)
    bmp.add_argument("--to", required=True)
    bmp.add_argument("--read-on")
    sub.add_parser("example", help="print an example pins file")
    args = parser.parse_args(argv)

    if args.command == "example":
        print(json.dumps(EXAMPLE, indent=2))
        return 0
    try:
        if args.command == "bump":
            pin = bump(args.pins, args.id, args.to, args.read_on)
            print(f"{pin['id']} now pinned at {pin['commit']} (read {pin['read_on']})")
            return 0
        if args.max_age_days is not None and args.max_age_days < 0:
            raise ValueError("--max-age-days must be zero or more")
        pins = load_pins(args.pins)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    results = check(pins, run, args.clone_root, args.max_age_days)
    if args.json:
        print(json.dumps({"results": results}, indent=2))
    else:
        for item in results:
            line = f"{item['status']:<24} {item['id']}"
            if item.get("head") and item["head"] != item["pinned"]:
                line += f"  {item['pinned'][:12]} -> {item['head'][:12]}"
            print(line)
            for change in item.get("changed") or []:
                print(f"    {change}")
            if item.get("changed") is None and item["status"] == "moved" and "changed" in item:
                print("    could not list changed files (clone or diff failed)")
    return 0 if all(r["status"] == "current" for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
