"""Tests for skills/large-scale-change/scripts/unit_ledger.py.

Run from the repository root:
    python3 -m unittest discover -s evals/large-scale-change -t evals/large-scale-change
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "large-scale-change" / "scripts" / "unit_ledger.py"

spec = importlib.util.spec_from_file_location("unit_ledger", SCRIPT)
ledger_mod = importlib.util.module_from_spec(spec)
sys.modules["unit_ledger"] = ledger_mod
assert spec.loader is not None
spec.loader.exec_module(ledger_mod)

OLD = 'oldLog.write("x")\n'


class LedgerCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.tree = self.dir / "repo"
        self.tree.mkdir()
        self.ledger = self.dir / "change.json"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write(self, rel: str, text: str) -> Path:
        path = self.tree / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = ledger_mod.main(list(argv))
            except SystemExit as exc:  # argparse errors
                code = int(exc.code or 0)
        return code, out.getvalue(), err.getvalue()

    def init(self, *extra: str, ledger: Path | None = None) -> tuple[int, str, str]:
        return self.run_cli("init", "--ledger", str(ledger or self.ledger), "--root", str(self.tree),
                            "--pattern", r"oldLog\.write\(", *extra)

    def data(self, ledger: Path | None = None) -> dict:
        return ledger_mod.load(ledger or self.ledger)

    def gate(self, *extra: str) -> tuple[int, dict]:
        code, out, _ = self.run_cli("gate", "--ledger", str(self.ledger), "--json", *extra)
        return code, json.loads(out)


class Init(LedgerCase):
    def test_per_file_inventory_counts_matches(self) -> None:
        self.write("src/a.ts", OLD * 3)
        self.write("src/b.ts", "nothing here\n")
        self.write("lib/c.ts", OLD)
        code, out, _ = self.init()
        self.assertEqual(code, 0)
        units = self.data()["units"]
        self.assertEqual(sorted(units), ["lib/c.ts", "src/a.ts"])
        self.assertEqual(units["src/a.ts"]["matches"], 3)
        self.assertEqual(units["src/a.ts"]["status"], "pending")
        self.assertIn("2 unit(s), 4 match(es)", out)

    def test_per_match_gives_one_unit_per_line(self) -> None:
        self.write("src/a.ts", 'oldLog.write("a")\nfoo\noldLog.write("b")\n')
        self.init("--per", "match")
        units = self.data()["units"]
        self.assertEqual(len(units), 2)
        self.assertEqual(sorted(u["line"] for u in units.values()), [1, 3])

    def test_per_match_identical_lines_get_distinct_ids(self) -> None:
        self.write("src/a.ts", OLD * 3)
        self.init("--per", "match")
        self.assertEqual(len(self.data()["units"]), 3)

    def test_per_match_id_survives_lines_moving(self) -> None:
        self.write("src/a.ts", OLD)
        self.init("--per", "match")
        before = set(self.data()["units"])
        self.write("src/a.ts", "// header\n\n" + OLD)
        code, _, _ = self.run_cli("scan", "--ledger", str(self.ledger))
        self.assertEqual(code, 0)
        units = self.data()["units"]
        self.assertEqual(set(units), before)
        self.assertEqual(next(iter(units.values()))["line"], 3)

    def test_literal_pattern_escapes_regex_characters(self) -> None:
        self.write("a.ts", "x.y(1)\nxzy(1)\n")
        self.run_cli("init", "--ledger", str(self.ledger), "--root", str(self.tree),
                     "--pattern", "x.y(", "--literal", "--per", "match")
        self.assertEqual(len(self.data()["units"]), 1)

    def test_ignore_case(self) -> None:
        self.write("a.ts", "OLDLOG.WRITE(1)\n")
        self.init("--ignore-case")
        self.assertEqual(list(self.data()["units"]), ["a.ts"])

    def test_include_and_exclude_globs(self) -> None:
        self.write("src/a.ts", OLD)
        self.write("src/vendor/v.ts", OLD)
        self.write("docs/readme.md", OLD)
        self.init("--include", "src/*", "--exclude", "*/vendor/*")
        self.assertEqual(list(self.data()["units"]), ["src/a.ts"])

    def test_skips_binary_and_vcs_folders(self) -> None:
        (self.tree / "blob.bin").write_bytes(b"\0\0oldLog.write(")
        self.write(".git/objects/x", OLD)
        self.write("a.ts", OLD)
        self.init()
        self.assertEqual(list(self.data()["units"]), ["a.ts"])

    def test_ledger_inside_tree_is_not_counted(self) -> None:
        self.write("a.ts", OLD)
        inside = self.tree / "change.json"
        self.init(ledger=inside)
        other = self.tree / "other.csv"
        self.init(ledger=other)
        self.assertEqual(list(self.data(other)["units"]), ["a.ts"])
        code, out, _ = self.run_cli("scan", "--ledger", str(inside), "--json")
        self.assertEqual(json.loads(out)["new"], [])

    def test_refuses_to_overwrite_existing_ledger(self) -> None:
        self.write("a.ts", OLD)
        self.init()
        self.run_cli("set", "--ledger", str(self.ledger), "--status", "blocked", "--reason", "waiting", "a.ts")
        code, _, err = self.init()
        self.assertEqual(code, 2)
        self.assertIn("discard", err)
        self.assertEqual(self.data()["units"]["a.ts"]["status"], "blocked")
        code, _, _ = self.init("--force")
        self.assertEqual(code, 0)
        self.assertEqual(self.data()["units"]["a.ts"]["status"], "pending")

    def test_empty_inventory_warns(self) -> None:
        self.write("a.ts", "clean\n")
        code, _, err = self.init()
        self.assertEqual(code, 0)
        self.assertIn("matched nothing", err)

    def test_invalid_regex_is_usage_error(self) -> None:
        code, _, err = self.run_cli("init", "--ledger", str(self.ledger), "--root", str(self.tree), "--pattern", "(")
        self.assertEqual(code, 2)
        self.assertIn("invalid pattern", err)
        self.assertFalse(self.ledger.exists())

    def test_missing_root_is_usage_error(self) -> None:
        code, _, _ = self.run_cli("init", "--ledger", str(self.ledger), "--root", str(self.dir / "nope"),
                                  "--pattern", "x")
        self.assertEqual(code, 2)

    def test_unknown_extension_needs_format(self) -> None:
        self.write("a.ts", OLD)
        code, _, err = self.init(ledger=self.dir / "ledger.txt")
        self.assertEqual(code, 2)
        self.assertIn("--format", err)
        code, _, _ = self.init("--format", "csv", ledger=self.dir / "ledger.txt")
        self.assertEqual(code, 0)

    def test_root_is_stored_relative_to_ledger(self) -> None:
        self.write("a.ts", OLD)
        self.init()
        self.assertEqual(self.data()["meta"]["root"], "repo")


class Scan(LedgerCase):
    def test_new_usage_appears_as_new(self) -> None:
        self.write("a.ts", OLD)
        self.init()
        self.write("b.ts", OLD)
        code, out, _ = self.run_cli("scan", "--ledger", str(self.ledger), "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["new"], ["b.ts"])
        self.assertEqual(self.data()["units"]["b.ts"]["status"], "new")

    def test_resolved_units_listed_but_not_marked_without_flag(self) -> None:
        self.write("a.ts", OLD)
        self.init()
        self.write("a.ts", "newLog.info('x')\n")
        _, out, _ = self.run_cli("scan", "--ledger", str(self.ledger))
        self.assertIn("resolved: a.ts", out)
        self.assertEqual(self.data()["units"]["a.ts"]["status"], "pending")

    def test_mark_done_marks_resolved_units(self) -> None:
        self.write("a.ts", OLD)
        self.write("b.ts", OLD)
        self.init()
        (self.tree / "b.ts").unlink()
        self.run_cli("scan", "--ledger", str(self.ledger), "--mark-done")
        units = self.data()["units"]
        self.assertEqual(units["b.ts"]["status"], "done")
        self.assertEqual(units["a.ts"]["status"], "pending")
        self.assertEqual(units["b.ts"]["history"][-1]["reason"], "scan: no remaining match")

    def test_done_unit_that_matches_again_is_reopened(self) -> None:
        self.write("a.ts", OLD)
        self.init()
        self.write("a.ts", "clean\n")
        self.run_cli("scan", "--ledger", str(self.ledger), "--mark-done")
        self.write("a.ts", OLD)
        _, out, _ = self.run_cli("scan", "--ledger", str(self.ledger), "--json")
        self.assertEqual(json.loads(out)["reopened"], ["a.ts"])
        self.assertEqual(self.data()["units"]["a.ts"]["status"], "pending")

    def test_scan_updates_match_counts(self) -> None:
        self.write("a.ts", OLD * 4)
        self.init()
        self.write("a.ts", OLD)
        self.run_cli("scan", "--ledger", str(self.ledger))
        self.assertEqual(self.data()["units"]["a.ts"]["matches"], 1)

    def test_missing_ledger_is_usage_error(self) -> None:
        code, _, err = self.run_cli("scan", "--ledger", str(self.dir / "absent.json"))
        self.assertEqual(code, 2)
        self.assertIn("not found", err)

    def test_corrupt_json_ledger_is_usage_error(self) -> None:
        self.ledger.write_text("{not json", encoding="utf-8")
        code, _, _ = self.run_cli("scan", "--ledger", str(self.ledger))
        self.assertEqual(code, 2)

    def test_ledger_with_unknown_status_is_usage_error(self) -> None:
        self.ledger.write_text(json.dumps({"meta": {"pattern": "x", "root": "repo"},
                                           "units": {"a": {"status": "finished"}}}), encoding="utf-8")
        code, _, err = self.run_cli("report", "--ledger", str(self.ledger))
        self.assertEqual(code, 2)
        self.assertIn("unknown status", err)

    def test_ledger_without_meta_is_usage_error(self) -> None:
        self.ledger.write_text(json.dumps({"units": {}}), encoding="utf-8")
        code, _, _ = self.run_cli("report", "--ledger", str(self.ledger))
        self.assertEqual(code, 2)

    def test_root_override(self) -> None:
        self.write("a.ts", OLD)
        self.init()
        other = self.dir / "checkout"
        other.mkdir()
        (other / "z.ts").write_text(OLD, encoding="utf-8")
        _, out, _ = self.run_cli("scan", "--ledger", str(self.ledger), "--root", str(other), "--json")
        self.assertEqual(json.loads(out)["new"], ["z.ts"])


class SetStatus(LedgerCase):
    def setUp(self) -> None:
        super().setUp()
        self.write("src/a.ts", OLD)
        self.write("src/b.ts", OLD)
        self.write("tools/c.ts", OLD)
        self.init()

    def set(self, *argv: str) -> tuple[int, str, str]:
        return self.run_cli("set", "--ledger", str(self.ledger), *argv)

    def test_reason_is_required(self) -> None:
        code, _, err = self.set("--status", "in-progress", "src/a.ts")
        self.assertEqual(code, 2)
        self.assertIn("--reason", err)

    def test_blank_reason_is_rejected(self) -> None:
        code, _, _ = self.set("--status", "blocked", "--reason", "   ", "src/a.ts")
        self.assertEqual(code, 2)

    def test_exception_needs_owner(self) -> None:
        code, _, err = self.set("--status", "exception", "--reason", "audit format", "src/a.ts")
        self.assertEqual(code, 2)
        self.assertIn("--owner", err)

    def test_skipped_needs_owner(self) -> None:
        code, _, _ = self.set("--status", "skipped", "--reason", "next quarter", "src/a.ts")
        self.assertEqual(code, 2)
        code, _, _ = self.set("--status", "skipped", "--reason", "next quarter", "--owner", "tools-team", "src/a.ts")
        self.assertEqual(code, 0)
        unit = self.data()["units"]["src/a.ts"]
        self.assertEqual((unit["status"], unit["owner"]), ("skipped", "tools-team"))

    def test_until_only_for_exception_and_must_be_a_date(self) -> None:
        code, _, _ = self.set("--status", "blocked", "--reason", "r", "--until", "2030-01-01", "src/a.ts")
        self.assertEqual(code, 2)
        code, _, _ = self.set("--status", "exception", "--reason", "r", "--owner", "o", "--until", "soon", "src/a.ts")
        self.assertEqual(code, 2)

    def test_done_refused_while_file_still_matches(self) -> None:
        code, _, err = self.set("--status", "done", "--reason", "converted", "src/a.ts")
        self.assertEqual(code, 1)
        self.assertIn("still matches", err)
        self.assertEqual(self.data()["units"]["src/a.ts"]["status"], "pending")

    def test_done_accepted_once_converted(self) -> None:
        self.write("src/a.ts", "newLog.info('x')\n")
        code, _, _ = self.set("--status", "done", "--reason", "batch 1", "src/a.ts")
        self.assertEqual(code, 0)
        self.assertEqual(self.data()["units"]["src/a.ts"]["status"], "done")

    def test_done_force_overrides_with_reason(self) -> None:
        code, _, _ = self.set("--status", "done", "--reason", "false positive: comment", "--force", "src/a.ts")
        self.assertEqual(code, 0)

    def test_glob_selects_several_units(self) -> None:
        code, out, _ = self.set("--status", "in-progress", "--reason", "batch 2", "src/*", "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["updated"], ["src/a.ts", "src/b.ts"])
        self.assertEqual(self.data()["units"]["tools/c.ts"]["status"], "pending")

    def test_unknown_unit_is_usage_error(self) -> None:
        code, _, err = self.set("--status", "blocked", "--reason", "r", "nope.ts")
        self.assertEqual(code, 2)
        self.assertIn("no unit matches", err)

    def test_unknown_status_is_rejected_by_argparse(self) -> None:
        code, _, _ = self.set("--status", "finished", "--reason", "r", "src/a.ts")
        self.assertEqual(code, 2)

    def test_history_keeps_every_change(self) -> None:
        self.set("--status", "in-progress", "--reason", "batch 2", "src/a.ts")
        self.set("--status", "blocked", "--reason", "needs sync flush", "src/a.ts")
        history = self.data()["units"]["src/a.ts"]["history"]
        self.assertEqual([h["status"] for h in history], ["pending", "in-progress", "blocked"])

    def test_leaving_exception_clears_expiry(self) -> None:
        self.set("--status", "exception", "--reason", "r", "--owner", "o", "--until", "2030-01-01", "src/a.ts")
        self.assertEqual(self.data()["units"]["src/a.ts"]["until"], "2030-01-01")
        self.set("--status", "in-progress", "--reason", "converting after all", "src/a.ts")
        self.assertEqual(self.data()["units"]["src/a.ts"]["until"], "")


class Gate(LedgerCase):
    def finish(self, rel: str) -> None:
        self.write(rel, "newLog.info('x')\n")
        self.run_cli("set", "--ledger", str(self.ledger), "--status", "done", "--reason", "converted", rel)

    def test_fails_while_units_are_pending(self) -> None:
        self.write("a.ts", OLD)
        self.init()
        code, result = self.gate()
        self.assertEqual(code, 1)
        self.assertEqual(result["findings"][0]["kind"], "open")

    def test_passes_when_all_done(self) -> None:
        self.write("a.ts", OLD)
        self.init()
        self.finish("a.ts")
        code, result = self.gate()
        self.assertEqual(code, 0)
        self.assertTrue(result["passed"])

    def test_skipped_unit_still_fails(self) -> None:
        self.write("a.ts", OLD)
        self.init()
        self.run_cli("set", "--ledger", str(self.ledger), "--status", "skipped", "--reason", "later",
                     "--owner", "team", "a.ts")
        code, result = self.gate()
        self.assertEqual(code, 1)
        self.assertIn("skipped", result["findings"][0]["detail"])

    def test_allowed_exception_passes_and_covers_its_matches(self) -> None:
        self.write("a.ts", OLD)
        self.write("pay.ts", OLD)
        self.init()
        self.finish("a.ts")
        self.run_cli("set", "--ledger", str(self.ledger), "--status", "exception", "--reason", "auditor format",
                     "--owner", "payments", "--until", "2030-01-01", "pay.ts")
        code, result = self.gate("--today", "2029-06-01")
        self.assertEqual(code, 0, result)

    def test_expired_exception_fails(self) -> None:
        self.write("pay.ts", OLD)
        self.init()
        self.run_cli("set", "--ledger", str(self.ledger), "--status", "exception", "--reason", "auditor format",
                     "--owner", "payments", "--until", "2030-01-01", "pay.ts")
        code, result = self.gate("--today", "2030-01-02")
        self.assertEqual(code, 1)
        self.assertIn("expired", result["findings"][0]["detail"])

    def test_hand_edited_exception_without_owner_fails(self) -> None:
        self.write("pay.ts", OLD)
        self.init()
        data = json.loads(self.ledger.read_text(encoding="utf-8"))
        data["units"]["pay.ts"].update(status="exception", reason="audit", owner="")
        self.ledger.write_text(json.dumps(data), encoding="utf-8")
        code, result = self.gate()
        self.assertEqual(code, 1)
        self.assertIn("no owner", result["findings"][0]["detail"])

    def test_new_usage_outside_ledger_fails(self) -> None:
        self.write("a.ts", OLD)
        self.init()
        self.finish("a.ts")
        self.write("sneaky.ts", OLD)
        code, result = self.gate()
        self.assertEqual(code, 1)
        self.assertEqual(result["findings"][0]["kind"], "match")
        self.assertIn("not in the ledger", result["findings"][0]["detail"])

    def test_done_unit_matching_again_fails(self) -> None:
        self.write("a.ts", OLD)
        self.init()
        self.finish("a.ts")
        self.write("a.ts", OLD)
        code, result = self.gate()
        self.assertEqual(code, 1)
        self.assertIn("after being marked done", result["findings"][0]["detail"])

    def test_exception_in_one_file_does_not_cover_another(self) -> None:
        self.write("pay.ts", OLD)
        self.init()
        self.run_cli("set", "--ledger", str(self.ledger), "--status", "exception", "--reason", "audit",
                     "--owner", "payments", "pay.ts")
        self.write("other.ts", OLD)
        code, result = self.gate()
        self.assertEqual(code, 1)
        self.assertEqual([f["id"] for f in result["findings"]], ["other.ts"])

    def test_per_match_exception_does_not_cover_new_line_in_same_file(self) -> None:
        self.write("pay.ts", OLD)
        self.init("--per", "match")
        uid = next(iter(self.data()["units"]))
        self.run_cli("set", "--ledger", str(self.ledger), "--status", "exception", "--reason", "audit",
                     "--owner", "payments", uid)
        self.write("pay.ts", OLD + 'oldLog.write("another")\n')
        code, result = self.gate()
        self.assertEqual(code, 1)
        self.assertEqual(len(result["findings"]), 1)
        self.assertEqual(result["findings"][0]["kind"], "match")

    def test_unreadable_expiry_fails(self) -> None:
        self.write("pay.ts", OLD)
        self.init()
        data = json.loads(self.ledger.read_text(encoding="utf-8"))
        data["units"]["pay.ts"].update(status="exception", reason="r", owner="o", until="someday")
        self.ledger.write_text(json.dumps(data), encoding="utf-8")
        code, result = self.gate()
        self.assertEqual(code, 1)
        self.assertIn("unreadable expiry", result["findings"][0]["detail"])

    def test_bad_today_is_usage_error(self) -> None:
        self.write("a.ts", OLD)
        self.init()
        code, _, _ = self.run_cli("gate", "--ledger", str(self.ledger), "--today", "31/12/2030")
        self.assertEqual(code, 2)


class ReportAndCsv(LedgerCase):
    def test_report_counts_by_status_and_directory(self) -> None:
        self.write("svc/billing/a.ts", OLD)
        self.write("svc/billing/b.ts", OLD)
        self.write("svc/search/c.ts", OLD)
        self.init()
        self.run_cli("set", "--ledger", str(self.ledger), "--status", "exception", "--reason", "audit",
                     "--owner", "billing", "svc/billing/a.ts")
        code, out, _ = self.run_cli("report", "--ledger", str(self.ledger), "--depth", "2", "--json")
        self.assertEqual(code, 0)
        rep = json.loads(out)
        self.assertEqual(rep["total"], 3)
        self.assertEqual(rep["by_status"]["pending"], 2)
        self.assertEqual(rep["by_directory"]["svc/billing"], {"exception": 1, "pending": 1})
        self.assertEqual(rep["exceptions"][0]["owner"], "billing")

    def test_report_text_flags_expired_exception(self) -> None:
        self.write("a.ts", OLD)
        self.init()
        self.run_cli("set", "--ledger", str(self.ledger), "--status", "exception", "--reason", "audit",
                     "--owner", "o", "--until", "2020-01-01", "a.ts")
        _, out, _ = self.run_cli("report", "--ledger", str(self.ledger), "--today", "2021-01-01")
        self.assertIn("expired", out)

    def test_bad_depth_is_usage_error(self) -> None:
        self.write("a.ts", OLD)
        self.init()
        code, _, _ = self.run_cli("report", "--ledger", str(self.ledger), "--depth", "0")
        self.assertEqual(code, 2)

    def test_csv_round_trip_keeps_status_owner_and_history(self) -> None:
        self.write("a, b.ts", 'oldLog.write("has, comma and \\"quotes\\"")\n')
        csv_ledger = self.dir / "change.csv"
        self.init(ledger=csv_ledger)
        self.run_cli("set", "--ledger", str(csv_ledger), "--status", "exception", "--reason", "kept, for now",
                     "--owner", "team", "a, b.ts")
        text = csv_ledger.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# meta: "))
        unit = self.data(csv_ledger)["units"]["a, b.ts"]
        self.assertEqual((unit["status"], unit["owner"], unit["reason"]), ("exception", "team", "kept, for now"))
        self.assertEqual(len(unit["history"]), 2)
        code, _, _ = self.run_cli("gate", "--ledger", str(csv_ledger))
        self.assertEqual(code, 0)

    def test_csv_without_meta_line_is_usage_error(self) -> None:
        bad = self.dir / "bad.csv"
        bad.write_text("id,path,status\na.ts,a.ts,pending\n", encoding="utf-8")
        code, _, err = self.run_cli("report", "--ledger", str(bad))
        self.assertEqual(code, 2)
        self.assertIn("meta", err)


class CommandLine(unittest.TestCase):
    def test_help_and_exit_codes_from_subprocess(self) -> None:
        result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("gate", result.stdout)
        result = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp) / "repo"
            tree.mkdir()
            (tree / "a.py").write_text("old_call()\n", encoding="utf-8")
            ledger = str(Path(tmp) / "l.json")
            run = lambda *a: subprocess.run([sys.executable, str(SCRIPT), *a], capture_output=True, text=True)
            self.assertEqual(run("init", "--ledger", ledger, "--root", str(tree), "--pattern", "old_call").returncode, 0)
            self.assertEqual(run("gate", "--ledger", ledger).returncode, 1)
            (tree / "a.py").write_text("new_call()\n", encoding="utf-8")
            self.assertEqual(run("scan", "--ledger", ledger, "--mark-done").returncode, 0)
            self.assertEqual(run("gate", "--ledger", ledger).returncode, 0)

    def test_never_writes_to_the_tree(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp) / "repo"
            tree.mkdir()
            source = tree / "a.py"
            source.write_text("old_call()\n", encoding="utf-8")
            before = source.read_bytes()
            ledger = str(Path(tmp) / "l.json")
            for argv in (["init", "--ledger", ledger, "--root", str(tree), "--pattern", "old_call"],
                         ["scan", "--ledger", ledger, "--mark-done"], ["gate", "--ledger", ledger]):
                subprocess.run([sys.executable, str(SCRIPT), *argv], capture_output=True, text=True)
            self.assertEqual(source.read_bytes(), before)
            self.assertEqual(sorted(p.name for p in tree.iterdir()), ["a.py"])


if __name__ == "__main__":
    unittest.main()
