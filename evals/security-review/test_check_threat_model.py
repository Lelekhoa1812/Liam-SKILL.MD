"""Tests for skills/security-review/scripts/check_threat_model.py.

Run from the repository root:
    python3 -m unittest discover -s evals/security-review -t evals/security-review
"""
from __future__ import annotations

import contextlib
import copy
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "security-review" / "scripts" / "check_threat_model.py"

_spec = importlib.util.spec_from_file_location("check_threat_model", SCRIPT)
ctm = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = ctm
assert _spec.loader is not None
_spec.loader.exec_module(ctm)

BASE_MODEL = {
    "version": 1,
    "target": "documents service",
    "revision": "0" * 40,
    "assets": [{"id": "A1", "name": "customer documents"}],
    "boundaries": [{"id": "B1", "name": "browser to API"}],
    "entry_points": [{"id": "E1", "boundary": "B1", "name": "GET /documents",
                      "evidence": ["routes/documents.py:1-3"]}],
    "threats": [
        {"id": "T1", "title": "read another user's document", "entry_point": "E1",
         "assets": ["A1"], "status": "finding", "finding": "F1",
         "evidence": ["routes/documents.py:2-4"]},
        {"id": "T2", "title": "enumerate document ids", "entry_point": "E1",
         "assets": ["A1"], "status": "mitigated",
         "justification": "random ids and owner-scoped lookup",
         "evidence": ["routes/documents.py:5"]},
        {"id": "T3", "title": "oversized upload", "entry_point": "E1",
         "assets": ["A1"], "status": "open"},
    ],
}


class Workspace:
    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="threat-model-test-"))
        (self.root / "routes").mkdir()
        (self.root / "routes" / "documents.py").write_text(
            "".join(f"line {n}\n" for n in range(1, 7)), encoding="utf-8")

    def write(self, name: str, data: object) -> Path:
        path = self.root / name
        path.write_text(json.dumps(data, indent=1), encoding="utf-8")
        return path

    def run(self, model: object, *extra: str, **files: object) -> tuple[int, str, str]:
        args = [str(self.write("model.json", model)), "--root", str(self.root)]
        for flag, data in files.items():
            args += [f"--{flag}", str(self.write(f"{flag}.json", data))]
        args += list(extra)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ctm.main(args)
        return code, out.getvalue(), err.getvalue()

    def cleanup(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)


class CheckThreatModel(unittest.TestCase):
    def setUp(self) -> None:
        self.ws = Workspace()
        self.model = copy.deepcopy(BASE_MODEL)

    def tearDown(self) -> None:
        self.ws.cleanup()

    def assertFails(self, needle: str, *extra: str, **files: object) -> str:
        code, out, _ = self.ws.run(self.model, *extra, **files)
        self.assertEqual(code, 1, out)
        self.assertIn(needle, out)
        return out

    def test_valid_model_passes(self) -> None:
        code, out, _ = self.ws.run(self.model)
        self.assertEqual(code, 0, out)
        self.assertIn("PASS", out)
        self.assertIn("1 finding", out)

    def test_duplicate_id_is_an_error(self) -> None:
        self.model["threats"][1]["id"] = "T1"
        self.assertFails("duplicate id T1")

    def test_wrong_prefix_is_an_error(self) -> None:
        self.model["threats"][2]["id"] = "X3"
        self.assertFails("must look like T1")

    def test_missing_evidence_file(self) -> None:
        self.model["threats"][0]["evidence"] = ["routes/missing.py:1-2"]
        self.assertFails("does not exist")

    def test_range_past_end_of_file(self) -> None:
        self.model["threats"][0]["evidence"] = ["routes/documents.py:5-9"]
        self.assertFails("runs past the end of the file (6 lines)")

    def test_single_line_evidence_is_accepted(self) -> None:
        self.model["threats"][0]["evidence"] = ["routes/documents.py:6"]
        code, out, _ = self.ws.run(self.model)
        self.assertEqual(code, 0, out)

    def test_reversed_range_is_an_error(self) -> None:
        self.model["threats"][0]["evidence"] = ["routes/documents.py:4-2"]
        self.assertFails("not a valid range")

    def test_malformed_evidence(self) -> None:
        self.model["threats"][0]["evidence"] = ["routes/documents.py lines 2 to 4"]
        self.assertFails("not in the form path:start-end")

    def test_evidence_outside_root_is_refused(self) -> None:
        self.model["threats"][0]["evidence"] = ["../outside.py:1"]
        self.assertFails("leaves the review root")

    def test_absolute_evidence_path_is_refused(self) -> None:
        self.model["threats"][0]["evidence"] = [str(self.ws.root / "routes" / "documents.py") + ":1"]
        self.assertFails("must be relative")

    def test_closed_threat_without_evidence(self) -> None:
        self.model["threats"][1]["evidence"] = []
        self.assertFails("cites no evidence lines")

    def test_finding_status_needs_finding_link(self) -> None:
        del self.model["threats"][0]["finding"]
        self.assertFails("names no finding id")

    def test_mitigated_needs_justification(self) -> None:
        self.model["threats"][1]["justification"] = "  "
        self.assertFails("gives no justification")

    def test_accepted_and_retired_need_justification(self) -> None:
        for status in ("accepted", "retired"):
            with self.subTest(status=status):
                self.model["threats"][1]["status"] = status
                del self.model["threats"][1]["justification"]
                self.assertFails(f"is {status} but gives no justification")
                self.model = copy.deepcopy(BASE_MODEL)

    def test_open_threat_needs_no_evidence(self) -> None:
        code, out, _ = self.ws.run(self.model)
        self.assertEqual(code, 0, out)
        self.assertNotIn("T3", out.split("PASS")[0])

    def test_unknown_status(self) -> None:
        self.model["threats"][2]["status"] = "done"
        self.assertFails("status 'done' is not one of")

    def test_unknown_references(self) -> None:
        self.model["threats"][0]["entry_point"] = "E9"
        self.model["threats"][1]["assets"] = ["A7"]
        self.model["entry_points"][0]["boundary"] = "B4"
        out = self.assertFails("unknown entry point 'E9'")
        self.assertIn("unknown asset 'A7'", out)
        self.assertIn("unknown boundary 'B4'", out)

    def test_removed_threat_against_previous_version(self) -> None:
        previous = copy.deepcopy(self.model)
        self.model["threats"].pop(2)
        self.assertFails("T3: was in the previous model and has been removed", previous=previous)

    def test_retired_threat_keeps_previous_id(self) -> None:
        previous = copy.deepcopy(self.model)
        self.model["threats"][2].update(status="retired", justification="upload route deleted",
                                        evidence=["routes/documents.py:1"])
        code, out, _ = self.ws.run(self.model, previous=previous)
        self.assertEqual(code, 0, out)

    def test_changed_title_is_a_warning_and_fails_only_in_strict(self) -> None:
        previous = copy.deepcopy(self.model)
        self.model["threats"][2]["title"] = "something else entirely"
        code, out, _ = self.ws.run(self.model, previous=previous)
        self.assertEqual(code, 0, out)
        self.assertIn("WARN  T3: title changed", out)
        code, out, _ = self.ws.run(self.model, "--strict", previous=previous)
        self.assertEqual(code, 1, out)

    def test_findings_file_link_must_resolve(self) -> None:
        self.assertFails("links to finding 'F1', which is not in the findings file", findings=["F2"])
        code, out, _ = self.ws.run(self.model, findings=["F1"])
        self.assertEqual(code, 0, out)

    def test_fixer_cannot_close_own_finding(self) -> None:
        findings = [{"id": "F1", "status": "closed", "fixed_by": "agent-a", "verified_by": "Agent-A"}]
        self.assertFails("same party that fixed it", findings=findings)
        findings[0]["verified_by"] = "reviewer-b"
        code, out, _ = self.ws.run(self.model, findings=findings)
        self.assertEqual(code, 0, out)

    def test_closed_finding_needs_verifier(self) -> None:
        self.assertFails("names no 'verified_by'", findings={"findings": [{"id": "F1", "status": "closed"}]})

    def test_json_output(self) -> None:
        code, out, _ = self.ws.run(self.model, "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertTrue(data["pass"])
        self.assertEqual(data["threats_by_status"], {"finding": 1, "mitigated": 1, "open": 1})

    def test_invalid_json_is_exit_two(self) -> None:
        bad = self.ws.root / "bad.json"
        bad.write_text("{not json", encoding="utf-8")
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = ctm.main([str(bad), "--root", str(self.ws.root)])
        self.assertEqual(code, 2)
        self.assertIn("not valid JSON", err.getvalue())

    def test_missing_file_is_exit_two(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            code = ctm.main([str(self.ws.root / "nope.json")])
        self.assertEqual(code, 2)

    def test_help_runs(self) -> None:
        result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0)
        self.assertIn("--previous", result.stdout)


if __name__ == "__main__":
    unittest.main()
