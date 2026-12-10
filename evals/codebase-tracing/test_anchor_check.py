"""Tests for skills/codebase-tracing/scripts/anchor_check.py.

Run from the repository root:
    python3 -m unittest discover -s evals/codebase-tracing -t evals/codebase-tracing
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "codebase-tracing" / "scripts" / "anchor_check.py"
FORMAT_DOC = ROOT / "skills" / "codebase-tracing" / "references" / "notes-format.md"

spec = importlib.util.spec_from_file_location("anchor_check", SCRIPT)
anchor_check = importlib.util.module_from_spec(spec)
sys.modules["anchor_check"] = anchor_check
assert spec.loader is not None
spec.loader.exec_module(anchor_check)

VIEWS = textwrap.dedent(
    """\
    from app.service import refund


    def cancel_order(request, order_id):
        order = load(order_id)
        require_owner(request.user, order)
        refund(order)
        return {"status": "cancelled"}
    """
)
SERVICE = "def refund(order):\n    queue.publish('refund.requested', order.id)\n"
HEADER = "# Trace: cancel\nQuestion: does cancel refund?\nRevision: 3f2c9ab\n\n## Path\n"


EXAMPLE_FILES = {
    "app/routes.py": """\
        from app.orders.views import cancel_order

        def register_routes(router):
            router.add("POST", "/orders/{id}/cancel", cancel_order)
            router.add("GET", "/orders/{id}", show_order)
            return router
        """,
    "app/orders/views.py": """\
        from app.orders.service import mark_cancelled


        def cancel_order(request, order_id):
            order = load_order(order_id)
            require_owner(request.user, order)
            mark_cancelled(order)
            return {"status": "cancelled"}
        """,
    "app/orders/service.py": """\
        from app.queue import publish


        def mark_cancelled(order):
            order.status = "cancelled"
            order.save()
            publish("refund.requested", order.id)
        """,
    "config/queues.yaml": """\
        queues:
          refunds: refund.requested
        """,
    "app/worker/dispatch.py": """\
        HANDLERS = {
            "refund.requested": "issue_refund",
        }

        def dispatch(message):
            return getattr(handlers, HANDLERS[message.topic])(message)
        """,
}


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "app").mkdir()
        (self.root / "app" / "views.py").write_text(VIEWS, encoding="utf-8")
        (self.root / "app" / "service.py").write_text(SERVICE, encoding="utf-8")
        (self.root / "Makefile").write_text("run:\n\tpython -m app\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def check(self, body: str, header: str = HEADER, **kwargs):
        return anchor_check.check_notes(header + textwrap.dedent(body), self.root, **kwargs)

    def kinds(self, body: str, header: str = HEADER, **kwargs) -> list[str]:
        return [f["kind"] for f in self.check(body, header, **kwargs).findings]


class CleanNotes(Base):
    def test_good_claims_pass(self) -> None:
        report = self.check("""\
            - [read] `cancel_order` calls `require_owner` before `refund`, app/views.py:4-7.
            - [run] `python -m pytest tests/test_cancel.py` passed and the log showed `refund` publish, app/service.py:2.
            - [inferred] A worker probably consumes the queue named at app/service.py:2; confirm by starting it locally.
            """)
        self.assertEqual(report.findings, [])
        self.assertEqual(report.claims, 3)
        self.assertEqual(report.marks["read"], 1)
        self.assertEqual(report.marks["run"], 1)
        self.assertEqual(report.marks["inferred"], 1)

    def test_documented_example_passes(self) -> None:
        text = FORMAT_DOC.read_text(encoding="utf-8")
        example = re.search(r"```markdown\n(.*?)```", text, re.S).group(1)
        for name, content in EXAMPLE_FILES.items():
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(textwrap.dedent(content), encoding="utf-8")
        report = anchor_check.check_notes(example, self.root)
        self.assertEqual(report.findings, [], report.findings)
        self.assertEqual(report.marks, {"read": 4, "run": 1, "inferred": 1, "open": 0})

    def test_open_questions_section_needs_no_anchor_or_mark(self) -> None:
        kinds = self.kinds("- [read] `refund` at app/service.py:1.\n\n## Open questions\n- Which worker runs in production?\n")
        self.assertEqual(kinds, [])

    def test_open_mark_needs_no_anchor(self) -> None:
        self.assertEqual(self.kinds("- [open] Which worker version is deployed?\n"), [])

    def test_extensionless_file_anchor(self) -> None:
        self.assertEqual(self.kinds("- [read] The `run` target starts the app, Makefile:1-2.\n"), [])

    def test_code_fence_lines_are_not_claims(self) -> None:
        body = "- [read] `refund` at app/service.py:1.\n\n```\n- not a claim app/none.py:9\n```\n"
        self.assertEqual(self.kinds(body), [])

    def test_multiline_item_is_one_claim(self) -> None:
        report = self.check("- [read] `cancel_order` checks ownership\n  before refunding, app/views.py:4-6.\n")
        self.assertEqual(report.findings, [])
        self.assertEqual(report.claims, 1)

    def test_table_rows_with_bare_mark_cell(self) -> None:
        body = "| Step | Mark | Anchor |\n| --- | --- | --- |\n| entry `cancel_order` | read | app/views.py:4 |\n"
        report = self.check(body)
        self.assertEqual(report.findings, [])
        self.assertEqual(report.claims, 1)

    def test_times_versions_and_hosts_are_not_anchors(self) -> None:
        body = "- [read] Runs at 10:30 against 127.0.0.1:8000 and v1.2:3, `refund` app/service.py:1.\n"
        self.assertEqual(self.kinds(body), [])

    def test_checkbox_items_are_parsed(self) -> None:
        self.assertEqual(self.kinds("- [x] [read] `refund` at app/service.py:1.\n"), [])


class Anchors(Base):
    def test_unanchored_claim(self) -> None:
        self.assertIn("unanchored", self.kinds("- [read] Cancel refunds the order.\n"))

    def test_missing_file(self) -> None:
        self.assertIn("bad-path", self.kinds("- [read] Refund at app/nope.py:3.\n"))

    def test_directory_is_not_a_file(self) -> None:
        kinds = self.kinds("- [read] The app lives in app:1.\n")
        # "app" alone is not a plausible path, so this is simply unanchored
        self.assertIn("unanchored", kinds)
        (self.root / "pkg.d").mkdir()
        self.assertIn("bad-path", self.kinds("- [read] Config in pkg.d:1.\n"))

    def test_path_outside_root(self) -> None:
        self.assertIn("bad-path", self.kinds("- [read] See ../outside.py:1.\n"))

    def test_absolute_path_flagged(self) -> None:
        self.assertIn("absolute-path", self.kinds("- [read] See /srv/repo/app/views.py:4.\n"))

    def test_line_past_end(self) -> None:
        self.assertIn("out-of-range", self.kinds("- [read] Refund at app/views.py:99.\n"))

    def test_line_zero(self) -> None:
        self.assertIn("out-of-range", self.kinds("- [read] Refund at app/views.py:0.\n"))

    def test_range_end_past_file(self) -> None:
        self.assertIn("out-of-range", self.kinds("- [read] Refund at app/views.py:4-40.\n"))

    def test_reversed_range(self) -> None:
        self.assertIn("bad-range", self.kinds("- [read] Refund at app/views.py:7-4.\n"))

    def test_wide_range(self) -> None:
        (self.root / "big.py").write_text("x = 1\n" * 300, encoding="utf-8")
        self.assertIn("wide-range", self.kinds("- [read] Everything at big.py:1-300.\n"))
        self.assertNotIn("wide-range", self.kinds("- [read] Everything at big.py:1-300.\n", max_span=400))

    def test_en_dash_range(self) -> None:
        self.assertEqual(self.kinds("- [read] `cancel_order` at app/views.py:4–7.\n"), [])

    def test_duplicate_anchor_in_claim(self) -> None:
        self.assertIn("duplicate-anchor", self.kinds("- [read] `refund` app/views.py:7 and app/views.py:7.\n"))

    def test_overlapping_ranges(self) -> None:
        kinds = self.kinds("- [read] `refund` app/views.py:4-7 and app/views.py:6.\n")
        self.assertIn("duplicate-anchor", kinds)

    def test_same_line_in_two_claims_is_fine(self) -> None:
        body = "- [read] `refund` is called at app/views.py:7.\n- [read] `order` is passed at app/views.py:7.\n"
        self.assertEqual(self.kinds(body), [])

    def test_line_and_column_anchor(self) -> None:
        self.assertEqual(self.kinds("- [read] `refund` app/views.py:7:5.\n"), [])


class Symbols(Base):
    def test_stale_symbol(self) -> None:
        self.assertIn("stale-symbol", self.kinds("- [read] `refund_all` is called at app/views.py:7.\n"))

    def test_symbol_moved_lines(self) -> None:
        self.assertIn("stale-symbol", self.kinds("- [read] `require_owner` checks ownership, app/views.py:7.\n"))

    def test_slack_tolerates_small_shift(self) -> None:
        body = "- [read] `require_owner` checks ownership, app/views.py:7.\n"
        self.assertNotIn("stale-symbol", self.kinds(body, slack=1))

    def test_no_symbols_flag(self) -> None:
        body = "- [read] `refund_all` is called at app/views.py:7.\n"
        self.assertNotIn("stale-symbol", self.kinds(body, symbols=False))

    def test_dotted_symbol_checks_last_part(self) -> None:
        self.assertEqual(self.kinds("- [read] `queue.publish` sends it, app/service.py:2.\n"), [])

    def test_call_parentheses_stripped(self) -> None:
        self.assertEqual(self.kinds("- [read] `refund(order)` is called at app/views.py:7.\n"), [])

    def test_non_identifiers_ignored(self) -> None:
        body = "- [read] `POST /orders/{id}/cancel` returns `200` and `true`, `refund` app/views.py:7.\n"
        self.assertEqual(self.kinds(body), [])

    def test_file_names_in_backticks_ignored(self) -> None:
        self.assertEqual(self.kinds("- [read] In `views.py`, `refund` runs at app/views.py:7.\n"), [])

    def test_symbol_found_in_any_cited_file(self) -> None:
        body = "- [read] `cancel_order` calls `publish` via app/views.py:4-7 and app/service.py:2.\n"
        self.assertEqual(self.kinds(body), [])

    def test_symbol_not_matched_as_substring(self) -> None:
        self.assertIn("stale-symbol", self.kinds("- [read] `cancel` is defined at app/views.py:4.\n"))


class Marks(Base):
    def test_no_mark(self) -> None:
        self.assertIn("no-mark", self.kinds("- `refund` is called at app/views.py:7.\n"))

    def test_unknown_mark(self) -> None:
        self.assertIn("unknown-mark", self.kinds("- [guess] `refund` is called at app/views.py:7.\n"))

    def test_mixed_marks(self) -> None:
        self.assertIn("mixed-marks", self.kinds("- [read] [run] `refund` is called at app/views.py:7; test passed.\n"))

    def test_mark_is_case_insensitive(self) -> None:
        self.assertEqual(self.kinds("- [Read] `refund` is called at app/views.py:7.\n"), [])

    def test_inferred_certain_wording(self) -> None:
        body = "- [inferred] The worker always consumes it, app/service.py:2; confirm with the worker log.\n"
        self.assertIn("inferred-certain", self.kinds(body))

    def test_inferred_negated_certainty_is_fine(self) -> None:
        body = "- [inferred] A worker consumes it, not confirmed, app/service.py:2; confirm with the worker log.\n"
        self.assertNotIn("inferred-certain", self.kinds(body))

    def test_certain_word_inside_backticks_ignored(self) -> None:
        (self.root / "flags.py").write_text("always_on = True\n", encoding="utf-8")
        body = "- [inferred] `always_on` probably gates it, flags.py:1; check the deployed config.\n"
        self.assertEqual(self.kinds(body), [])

    def test_inferred_without_check(self) -> None:
        self.assertIn("inferred-no-check", self.kinds("- [inferred] A worker probably consumes it, app/service.py:2.\n"))

    def test_run_without_evidence(self) -> None:
        self.assertIn("run-no-evidence", self.kinds("- [run] It works as expected, app/views.py:7.\n"))

    def test_run_with_backticked_command(self) -> None:
        body = "- [run] `curl -X POST localhost/orders/1/cancel` gave the refund, app/views.py:7.\n"
        self.assertNotIn("run-no-evidence", self.kinds(body))


class Absence(Base):
    def test_absence_without_search(self) -> None:
        self.assertIn("absence-unbacked", self.kinds("- [read] `refund` has no other callers, app/service.py:1.\n"))

    def test_unused_without_search(self) -> None:
        self.assertIn("absence-unbacked", self.kinds("- [inferred] `refund` looks unused, app/service.py:1; check logs.\n"))

    def test_only_writer_without_search(self) -> None:
        self.assertIn("absence-unbacked", self.kinds("- [read] `refund` is the only writer of the queue, app/service.py:2.\n"))

    def test_absence_with_search_named(self) -> None:
        body = ("- [read] `refund` has no other callers: searched with `git grep -n refund` and "
                "checked for string dispatch, app/service.py:1.\n")
        self.assertNotIn("absence-unbacked", self.kinds(body))


class Document(Base):
    def test_no_revision(self) -> None:
        header = "# Trace\n\n## Path\n"
        self.assertIn("no-revision", self.kinds("- [read] `refund` app/service.py:1.\n", header))

    def test_placeholder_revision(self) -> None:
        header = "# Trace\nRevision: TBD\n\n## Path\n"
        self.assertIn("no-revision", self.kinds("- [read] `refund` app/service.py:1.\n", header))

    def test_no_revision_flag(self) -> None:
        header = "# Trace\n\n## Path\n"
        kinds = self.kinds("- [read] `refund` app/service.py:1.\n", header, require_revision=False)
        self.assertEqual(kinds, [])

    def test_bold_revision_accepted(self) -> None:
        header = "# Trace\n**Revision:** `3f2c9ab`\n\n## Path\n"
        self.assertEqual(self.kinds("- [read] `refund` app/service.py:1.\n", header), [])

    def test_no_claims(self) -> None:
        self.assertIn("no-claims", self.kinds("Just prose, no list.\n"))

    def test_duplicate_claim(self) -> None:
        body = "- [read] `refund` app/service.py:1.\n- [read] `refund` app/service.py:1.\n"
        self.assertIn("duplicate-claim", self.kinds(body))

    def test_findings_carry_line_numbers(self) -> None:
        report = self.check("- [read] `refund` app/service.py:1.\n- [read] Missing anchor.\n")
        lines = [f["line"] for f in report.findings if f["kind"] == "unanchored"]
        self.assertEqual(lines, [7])


class Cli(Base):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def write_notes(self, body: str) -> Path:
        path = self.root / "notes.md"
        path.write_text(HEADER + body, encoding="utf-8")
        return path

    def test_exit_zero_when_clean(self) -> None:
        notes = self.write_notes("- [read] `refund` app/service.py:1.\n")
        result = self.run_cli(str(notes), "--root", str(self.root))
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("0 findings", result.stdout)

    def test_exit_one_with_findings(self) -> None:
        notes = self.write_notes("- [read] Missing anchor.\n")
        result = self.run_cli(str(notes), "--root", str(self.root))
        self.assertEqual(result.returncode, 1)
        self.assertIn("unanchored", result.stdout)

    def test_json_output(self) -> None:
        notes = self.write_notes("- [read] `refund_all` app/service.py:1.\n")
        result = self.run_cli(str(notes), "--root", str(self.root), "--json")
        payload = json.loads(result.stdout)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["files"][0]["findings"][0]["kind"], "stale-symbol")

    def test_missing_notes_file_is_usage_error(self) -> None:
        result = self.run_cli(str(self.root / "absent.md"), "--root", str(self.root))
        self.assertEqual(result.returncode, 2)

    def test_bad_root_is_usage_error(self) -> None:
        notes = self.write_notes("- [read] `refund` app/service.py:1.\n")
        result = self.run_cli(str(notes), "--root", str(self.root / "nowhere"))
        self.assertEqual(result.returncode, 2)

    def test_negative_slack_is_usage_error(self) -> None:
        notes = self.write_notes("- [read] `refund` app/service.py:1.\n")
        self.assertEqual(self.run_cli(str(notes), "--root", str(self.root), "--slack", "-1").returncode, 2)

    def test_non_utf8_notes_is_usage_error(self) -> None:
        path = self.root / "bad.md"
        path.write_bytes(b"\xff\xfe\x00bad")
        self.assertEqual(self.run_cli(str(path), "--root", str(self.root)).returncode, 2)

    def test_help(self) -> None:
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)


if __name__ == "__main__":
    unittest.main()
