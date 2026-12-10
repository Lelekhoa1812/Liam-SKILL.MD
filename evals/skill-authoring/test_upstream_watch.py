"""Tests for skills/skill-authoring/scripts/upstream_watch.py.

Unit tests use a fake git runner; the integration tests build a real local git
repository as the "upstream" and talk to it over a file path, so no network is used.

Run from the repository root:
    python3 -m unittest discover -s evals/skill-authoring -t evals/skill-authoring
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "skill-authoring" / "scripts" / "upstream_watch.py"
_spec = importlib.util.spec_from_file_location("upstream_watch", SCRIPT)
uw = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = uw
_spec.loader.exec_module(uw)

A = "a" * 40
B = "b" * 40


class Fake:
    """Answers git commands from a table; records what was run."""

    def __init__(self, heads=None, diff="", fail=()):
        self.heads = heads or {}
        self.diff = diff
        self.fail = set(fail)
        self.calls = []

    def __call__(self, cmd):
        self.calls.append(list(cmd))
        verb = cmd[1] if cmd[1] != "-C" else cmd[3]
        if verb in self.fail:
            return subprocess.CompletedProcess(cmd, 128, "", "fatal")
        if verb == "ls-remote":
            url, ref = cmd[-2], cmd[-1]
            head = self.heads.get(url)
            out = f"{head}\trefs/heads/{ref}\n" if head else ""
            return subprocess.CompletedProcess(cmd, 0, out, "")
        if verb == "diff":
            return subprocess.CompletedProcess(cmd, 0, self.diff, "")
        return subprocess.CompletedProcess(cmd, 0, "", "")


def pin(**over):
    base = {"id": "src", "url": "https://example.org/o/r.git", "ref": "main", "commit": A, "paths": ["skills/x/"]}
    base.update(over)
    return base


class PinsFile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "pins.json"

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, data):
        self.path.write_text(json.dumps(data), encoding="utf-8")

    def test_valid(self):
        self.write({"pins": [pin()]})
        self.assertEqual(uw.load_pins(self.path)[0]["id"], "src")

    def test_rejects_short_hash(self):
        self.write({"pins": [pin(commit="abc1234")]})
        with self.assertRaisesRegex(ValueError, "full 40-character"):
            uw.load_pins(self.path)

    def test_rejects_branch_as_commit(self):
        self.write({"pins": [pin(commit="main")]})
        with self.assertRaises(ValueError):
            uw.load_pins(self.path)

    def test_rejects_duplicate_ids(self):
        self.write({"pins": [pin(), pin()]})
        with self.assertRaisesRegex(ValueError, "used twice"):
            uw.load_pins(self.path)

    def test_rejects_missing_url(self):
        self.write({"pins": [pin(url="")]})
        with self.assertRaisesRegex(ValueError, "url"):
            uw.load_pins(self.path)

    def test_rejects_option_like_url(self):
        self.write({"pins": [pin(url="--upload-pack=evil")]})
        with self.assertRaisesRegex(ValueError, "must not start"):
            uw.load_pins(self.path)

    def test_rejects_option_like_path(self):
        self.write({"pins": [pin(paths=["--output=x"])]})
        with self.assertRaises(ValueError):
            uw.load_pins(self.path)

    def test_rejects_bad_id(self):
        self.write({"pins": [pin(id="Has Space")]})
        with self.assertRaises(ValueError):
            uw.load_pins(self.path)

    def test_rejects_bad_date(self):
        self.write({"pins": [pin(read_on="11/12/2026")]})
        with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
            uw.load_pins(self.path)

    def test_rejects_empty(self):
        self.write({"pins": []})
        with self.assertRaises(ValueError):
            uw.load_pins(self.path)

    def test_rejects_bad_json(self):
        self.path.write_text("{nope", encoding="utf-8")
        with self.assertRaises(ValueError):
            uw.load_pins(self.path)


class Check(unittest.TestCase):
    def test_current(self):
        fake = Fake({pin()["url"]: A})
        result = uw.check([pin()], fake, None, None)[0]
        self.assertEqual(result["status"], "current")

    def test_moved_without_clone(self):
        fake = Fake({pin()["url"]: B})
        result = uw.check([pin()], fake, None, None)[0]
        self.assertEqual(result["status"], "moved")
        self.assertEqual(result["head"], B)
        self.assertNotIn("changed", result)

    def test_unreachable(self):
        fake = Fake(fail={"ls-remote"})
        self.assertEqual(uw.check([pin()], fake, None, None)[0]["status"], "unreachable")

    def test_ref_missing_on_remote_is_unreachable(self):
        fake = Fake({})
        self.assertEqual(uw.check([pin()], fake, None, None)[0]["status"], "unreachable")

    def test_moved_with_watched_changes(self):
        fake = Fake({pin()["url"]: B}, diff="M\tskills/x/SKILL.md\nA\tskills/x/references/new.md\n")
        with tempfile.TemporaryDirectory() as tmp:
            result = uw.check([pin()], fake, Path(tmp), None)[0]
        self.assertEqual(result["status"], "moved")
        self.assertEqual(result["changed"], ["M\tskills/x/SKILL.md", "A\tskills/x/references/new.md"])

    def test_moved_but_not_in_watched_paths(self):
        fake = Fake({pin()["url"]: B}, diff="")
        with tempfile.TemporaryDirectory() as tmp:
            result = uw.check([pin()], fake, Path(tmp), None)[0]
        self.assertEqual(result["status"], "moved-no-watched-change")

    def test_clone_failure_reports_none(self):
        fake = Fake({pin()["url"]: B}, fail={"clone"})
        with tempfile.TemporaryDirectory() as tmp:
            result = uw.check([pin()], fake, Path(tmp), None)[0]
        self.assertEqual(result["status"], "moved")
        self.assertIsNone(result["changed"])

    def test_diff_is_limited_to_pinned_paths(self):
        fake = Fake({pin()["url"]: B}, diff="")
        with tempfile.TemporaryDirectory() as tmp:
            uw.check([pin(paths=["a/", "b.md"])], fake, Path(tmp), None)
        diff_call = next(c for c in fake.calls if "diff" in c)
        self.assertEqual(diff_call[-3:], ["--", "a/", "b.md"])
        self.assertIn(A, diff_call)
        self.assertIn(B, diff_call)

    def test_never_checks_out_or_runs_source(self):
        fake = Fake({pin()["url"]: B}, diff="")
        with tempfile.TemporaryDirectory() as tmp:
            uw.check([pin()], fake, Path(tmp), None)
        verbs = {c[1] if c[1] != "-C" else c[3] for c in fake.calls}
        self.assertTrue(verbs <= {"ls-remote", "clone", "fetch", "diff"}, verbs)
        clone = next(c for c in fake.calls if "clone" in c)
        self.assertIn("--bare", clone)

    def test_url_passed_after_double_dash(self):
        fake = Fake({pin()["url"]: A})
        uw.check([pin()], fake, None, None)
        call = fake.calls[0]
        self.assertEqual(call[call.index("--") + 1], pin()["url"])

    def test_due_for_reread_when_old(self):
        fake = Fake({pin()["url"]: A})
        result = uw.check([pin(read_on="2026-01-01")], fake, None, 90, today=dt.date(2026, 12, 11))[0]
        self.assertEqual(result["status"], "due-for-reread")
        self.assertGreater(result["age_days"], 90)

    def test_recent_read_stays_current(self):
        fake = Fake({pin()["url"]: A})
        result = uw.check([pin(read_on="2026-12-01")], fake, None, 90, today=dt.date(2026, 12, 11))[0]
        self.assertEqual(result["status"], "current")

    def test_moved_beats_age(self):
        fake = Fake({pin()["url"]: B})
        result = uw.check([pin(read_on="2025-01-01")], fake, None, 30, today=dt.date(2026, 12, 11))[0]
        self.assertEqual(result["status"], "moved")


class Bump(unittest.TestCase):
    def test_bump_updates_commit_and_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pins.json"
            path.write_text(json.dumps({"pins": [pin()]}), encoding="utf-8")
            uw.bump(path, "src", B, "2026-12-11")
            saved = json.loads(path.read_text(encoding="utf-8"))["pins"][0]
        self.assertEqual(saved["commit"], B)
        self.assertEqual(saved["read_on"], "2026-12-11")

    def test_bump_rejects_short_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pins.json"
            path.write_text(json.dumps({"pins": [pin()]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                uw.bump(path, "src", "abc", None)

    def test_bump_unknown_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pins.json"
            path.write_text(json.dumps({"pins": [pin()]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no pin"):
                uw.bump(path, "other", B, None)


class Cli(unittest.TestCase):
    def test_help(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)

    def test_example_is_loadable_shape(self):
        out = subprocess.run([sys.executable, str(SCRIPT), "example"], capture_output=True, text=True).stdout
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pins.json"
            path.write_text(out, encoding="utf-8")
            self.assertEqual(len(uw.load_pins(path)), 1)

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pins.json"
            path.write_text(json.dumps({"pins": [pin()]}), encoding="utf-8")
            self.assertEqual(uw.main(["check", "--pins", str(path)], run=Fake({pin()["url"]: A})), 0)
            self.assertEqual(uw.main(["check", "--pins", str(path)], run=Fake({pin()["url"]: B})), 1)
            self.assertEqual(uw.main(["check", "--pins", str(Path(tmp) / "missing.json")], run=Fake()), 2)
            self.assertEqual(uw.main(["check", "--pins", str(path), "--max-age-days", "-1"], run=Fake()), 2)


@unittest.skipIf(shutil.which("git") is None, "git is not installed")
class RealGit(unittest.TestCase):
    """A real repository stands in for the upstream, reached by a file path."""

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.upstream, capture_output=True, text=True, check=True).stdout.strip()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.upstream = Path(self.tmp.name) / "upstream"
        self.upstream.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "@".join(["test", "example.invalid"]))
        self.git("config", "user.name", "Test")
        (self.upstream / "skills" / "x").mkdir(parents=True)
        (self.upstream / "skills" / "x" / "SKILL.md").write_text("one\n", encoding="utf-8")
        (self.upstream / "other.md").write_text("one\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "first")
        self.first = self.git("rev-parse", "HEAD")
        self.pins = Path(self.tmp.name) / "pins.json"
        self.pins.write_text(json.dumps({"pins": [pin(url=str(self.upstream), commit=self.first)]}), encoding="utf-8")
        self.cache = Path(self.tmp.name) / "cache"

    def tearDown(self):
        self.tmp.cleanup()

    def run_check(self):
        return uw.check(uw.load_pins(self.pins), uw.default_runner, self.cache, None)[0]

    def test_current_against_real_repo(self):
        self.assertEqual(self.run_check()["status"], "current")

    def test_change_outside_watched_paths(self):
        (self.upstream / "other.md").write_text("two\n", encoding="utf-8")
        self.git("commit", "-qam", "second")
        self.assertEqual(self.run_check()["status"], "moved-no-watched-change")

    def test_change_inside_watched_paths_then_fetch(self):
        (self.upstream / "other.md").write_text("two\n", encoding="utf-8")
        self.git("commit", "-qam", "second")
        self.run_check()
        (self.upstream / "skills" / "x" / "SKILL.md").write_text("three\n", encoding="utf-8")
        self.git("commit", "-qam", "third")
        result = self.run_check()
        self.assertEqual(result["status"], "moved")
        self.assertEqual(result["changed"], ["M\tskills/x/SKILL.md"])
        self.assertTrue((self.cache / "src" / "HEAD").exists())


if __name__ == "__main__":
    unittest.main()
