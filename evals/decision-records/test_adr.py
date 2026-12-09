"""Behaviour tests for skills/decision-records/scripts/adr.py.

Every fixture is built in a temporary folder inside the test. Positive cases check
that clean folders pass; negative cases check that each rule fails for the reason
it exists. Usage errors must exit 2 and write nothing.

Run from the repository root:
    python3 -m unittest discover -s evals/decision-records -t evals/decision-records
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "decision-records" / "scripts" / "adr.py"

_spec = importlib.util.spec_from_file_location("adr", SCRIPT)
adr = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = adr  # Python 3.12 dataclasses and similar need the module registered
assert _spec.loader is not None
_spec.loader.exec_module(adr)

MADR_ACCEPTED = """# {title}

- Status: accepted
- Date: 2026-02-10
- Deciders: payments lead and platform architect

## Context and Problem Statement

The table hit its limit in the [load test](https://example.org/load-test-2026-02).

## Decision Drivers

- p99 latency under 200 ms

## Considered Options

- Keep the table
- Use a queue

## Decision Outcome

Chosen option: use a queue, because it removes the write bottleneck.

### Consequences

- Good: writes no longer block reads.
- Bad: consumers must handle replays.
"""

MADR_PROPOSED = """# {title}

- Status: proposed
- Date: 2026-03-01

## Context and Problem Statement

Under discussion.

## Considered Options

- Option one

## Decision Outcome

Not yet decided.

### Consequences

- Good: none yet.
- Bad: none yet.
"""

NYGARD = """# {title}

- Date: 2026-04-02

## Status

accepted

## Context

Sessions are sticky to one node, so a node failure drops users.

## Decision

We will store sessions in Redis with a 30 minute expiry.

## Consequences

Good: any node can serve any user.
Bad: one more service to run.
"""


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = adr.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class Folder(unittest.TestCase):
    """Base class that gives each test its own temporary folder."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="adr-test-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.dir = self.root / "decisions"
        self.dir.mkdir()

    def write(self, name: str, text: str) -> Path:
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return path


class LintPositive(Folder):
    def test_madr_style_folder_is_clean_under_strict(self) -> None:
        self.write("0001-use-a-queue.md", MADR_ACCEPTED.format(title="Use a queue"))
        self.write("0002-cache-reads.md", MADR_PROPOSED.format(title="Cache reads"))
        code, out, _ = run("lint", "--dir", str(self.dir), "--strict")
        self.assertEqual(code, 0, out)
        self.assertIn("0 error(s), 0 warning(s)", out)

    def test_nygard_style_with_date_has_only_an_options_warning(self) -> None:
        self.write("0001-sessions.md", NYGARD.format(title="Sessions in Redis"))
        code, out, _ = run("lint", "--dir", str(self.dir))
        self.assertEqual(code, 0, out)
        self.assertIn("no options-considered section", out)
        self.assertEqual(run("lint", "--dir", str(self.dir), "--strict")[0], 1)

    def test_mirrored_supersession_pair_is_clean(self) -> None:
        self.write("0001-old.md", MADR_ACCEPTED.format(title="Old").replace(
            "- Status: accepted", "- Status: superseded by 0002"))
        self.write("0002-new.md", MADR_ACCEPTED.format(title="New").replace(
            "- Date: 2026-02-10", "- Date: 2026-02-10\n- Supersedes: [0001](0001-old.md)"))
        code, out, _ = run("lint", "--dir", str(self.dir), "--strict")
        self.assertEqual(code, 0, out)

    def test_slug_with_four_digits_is_not_read_as_a_number(self) -> None:
        self.assertEqual(adr.parse_numbers("[0003](0003-use-2024-api.md)"), [3])
        self.write("0003-use-2024-api.md", MADR_ACCEPTED.format(title="API").replace(
            "- Status: accepted", "- Status: superseded by 0004"))
        self.write("0004-api-v2.md", MADR_ACCEPTED.format(title="API v2").replace(
            "- Date: 2026-02-10", "- Date: 2026-02-10\n- Supersedes: [0003](0003-use-2024-api.md)"))
        code, out, _ = run("lint", "--dir", str(self.dir), "--strict")
        self.assertEqual(code, 0, out)

    def test_empty_folder_is_clean(self) -> None:
        code, out, _ = run("lint", "--dir", str(self.dir))
        self.assertEqual(code, 0)
        self.assertIn("0 record(s)", out)

    def test_readme_in_folder_is_ignored(self) -> None:
        self.write("README.md", "# Decisions\n\nNot a record.\n")
        code, out, _ = run("lint", "--dir", str(self.dir))
        self.assertEqual(code, 0, out)

    def test_sections_inside_code_fences_do_not_count(self) -> None:
        text = "# Fenced\n\n- Status: proposed\n- Date: 2026-03-01\n\n```\n## Decision\n```\n\n## Context\n\nx\n\n## Consequences\n\ny\n"
        self.write("0001-fenced.md", text)
        code, out, _ = run("lint", "--dir", str(self.dir))
        self.assertEqual(code, 1)
        self.assertIn("missing Decision section", out)


class LintNegative(Folder):
    def assert_lint_fails(self, needle: str, *extra: str) -> str:
        code, out, _ = run("lint", "--dir", str(self.dir), *extra)
        self.assertEqual(code, 1, out)
        self.assertIn(needle, out)
        return out

    def test_duplicate_number_is_an_error(self) -> None:
        self.write("0001-a.md", MADR_PROPOSED.format(title="A"))
        self.write("0001-b.md", MADR_PROPOSED.format(title="B"))
        self.assert_lint_fails("number 0001 is used by 2 files")

    def test_bad_filename_is_an_error(self) -> None:
        self.write("1-short.md", MADR_PROPOSED.format(title="Short"))
        self.assert_lint_fails("filename must match NNNN-slug.md")

    def test_missing_context_is_an_error(self) -> None:
        text = MADR_PROPOSED.format(title="No context").replace("## Context and Problem Statement", "## Notes")
        self.write("0001-no-context.md", text)
        self.assert_lint_fails("missing Context section")

    def test_bare_superseded_is_an_error(self) -> None:
        self.write("0001-bare.md", MADR_PROPOSED.format(title="Bare").replace(
            "- Status: proposed", "- Status: superseded"))
        self.assert_lint_fails("status 'superseded' is not allowed")

    def test_invalid_iso_dates_are_errors(self) -> None:
        for bad in ("2026-02-30", "26/02/2026", "2026-13-01"):
            self.setUp()
            self.write("0001-date.md", MADR_PROPOSED.format(title="Date").replace(
                "2026-03-01", bad))
            self.assert_lint_fails("is not a valid ISO date")

    def test_missing_title_is_an_error(self) -> None:
        self.write("0001-untitled.md", MADR_PROPOSED.format(title="x").replace("# x\n", ""))
        self.assert_lint_fails("missing title")

    def test_status_outside_the_heading_block_is_ignored(self) -> None:
        text = ("# Late status\n\n- Date: 2026-03-01\n\n## Context\n\nStatus: accepted\n\n"
                "## Decision\n\nx\n\n## Consequences\n\ny\n")
        self.write("0001-late.md", text)
        self.assert_lint_fails("missing status")

    def test_one_way_supersession_is_an_error(self) -> None:
        self.write("0001-old.md", MADR_ACCEPTED.format(title="Old").replace(
            "- Status: accepted", "- Status: superseded by 0002"))
        self.write("0002-new.md", MADR_ACCEPTED.format(title="New"))
        self.assert_lint_fails("Supersedes line does not name this one")

    def test_supersedes_without_status_mark_is_an_error(self) -> None:
        self.write("0001-old.md", MADR_ACCEPTED.format(title="Old"))
        self.write("0002-new.md", MADR_ACCEPTED.format(title="New").replace(
            "- Date: 2026-02-10", "- Date: 2026-02-10\n- Supersedes: [0001](0001-old.md)"))
        self.assert_lint_fails("is not marked 'superseded by 0002'")

    def test_dangling_supersession_is_an_error(self) -> None:
        self.write("0001-old.md", MADR_ACCEPTED.format(title="Old").replace(
            "- Status: accepted", "- Status: superseded by 0009"))
        self.assert_lint_fails("superseded by 0009, which does not exist")

    def test_gap_is_a_warning_and_strict_makes_it_fail(self) -> None:
        self.write("0001-a.md", MADR_PROPOSED.format(title="A"))
        self.write("0003-c.md", MADR_PROPOSED.format(title="C"))
        code, out, _ = run("lint", "--dir", str(self.dir))
        self.assertEqual(code, 0, out)
        self.assertIn("gap: no record numbered 0002", out)
        self.assertEqual(run("lint", "--dir", str(self.dir), "--strict")[0], 1)

    def test_accepted_record_with_placeholder_decider_warns(self) -> None:
        text = MADR_ACCEPTED.format(title="Placeholder").replace(
            "payments lead and platform architect", "<names or roles>")
        self.write("0001-placeholder.md", text)
        code, out, _ = run("lint", "--dir", str(self.dir))
        self.assertEqual(code, 0)
        self.assertIn("does not name who decided", out)

    def test_accepted_record_without_evidence_link_warns(self) -> None:
        text = MADR_ACCEPTED.format(title="No link").replace(
            "[load test](https://example.org/load-test-2026-02)", "the load test")
        self.write("0001-no-link.md", text)
        code, out, _ = run("lint", "--dir", str(self.dir))
        self.assertEqual(code, 0)
        self.assertIn("links no evidence", out)

    def test_json_output_lists_each_finding_with_its_file(self) -> None:
        self.write("0001-bad.md", MADR_PROPOSED.format(title="Bad").replace(
            "- Date: 2026-03-01", "- Date: 2026-02-30"))
        code, out, _ = run("lint", "--dir", str(self.dir), "--json")
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertEqual(data["records"], 1)
        self.assertEqual(data["errors"][0]["file"], "0001-bad.md")
        self.assertIn("not a valid ISO date", data["errors"][0]["message"])


class NewCommand(Folder):
    def test_first_record_is_0001_with_template_and_proposed_status(self) -> None:
        code, out, _ = run("new", "--dir", str(self.dir), "--title", "Use Postgres for orders")
        self.assertEqual(code, 0)
        created = self.dir / "0001-use-postgres-for-orders.md"
        self.assertTrue(created.is_file())
        text = created.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# 0001. Use Postgres for orders\n"))
        self.assertIn("- Status: proposed", text)
        self.assertIn("## Options considered", text)
        self.assertIn("## Consequences", text)
        self.assertNotIn("Superseded", text)

    def test_numbering_continues_after_the_highest_number(self) -> None:
        self.write("0001-a.md", MADR_PROPOSED.format(title="A"))
        self.write("0003-c.md", MADR_PROPOSED.format(title="C"))
        run("new", "--dir", str(self.dir), "--title", "Next")
        self.assertTrue((self.dir / "0004-next.md").is_file())

    def test_new_proposed_record_lints_clean_under_strict(self) -> None:
        run("new", "--dir", str(self.dir), "--title", "Proposal")
        code, out, _ = run("lint", "--dir", str(self.dir), "--strict")
        self.assertEqual(code, 0, out)

    def test_slug_is_lowercase_and_bounded(self) -> None:
        run("new", "--dir", str(self.dir), "--title", "Choose: Redis, not Memcached!! " + "x" * 80)
        names = [p.name for p in self.dir.glob("*.md")]
        self.assertEqual(len(names), 1)
        self.assertRegex(names[0], r"^0001-choose-redis-not-memcached-x+\.md$")
        self.assertLessEqual(len(names[0]) - len("0001-.md"), 60)

    def test_supersedes_edits_only_status_and_adds_one_link(self) -> None:
        old = self.write("0001-old.md", MADR_ACCEPTED.format(title="Old"))
        before = old.read_text(encoding="utf-8").splitlines()
        code, out, _ = run("new", "--dir", str(self.dir), "--title", "New", "--status", "accepted",
                           "--supersedes", "1")
        self.assertEqual(code, 0, out)
        after = old.read_text(encoding="utf-8").splitlines()
        removed = [line for line in before if line not in after]
        added = [line for line in after if line not in before]
        self.assertEqual(removed, ["- Status: accepted"])
        # The fixture has no Links section, so one is appended at the end of the file.
        self.assertEqual(added, ["- Status: superseded by 0002", "## Links",
                                 "- Superseded by: [0002](0002-new.md)"])

    def test_supersedes_links_both_ways_and_lints_clean(self) -> None:
        self.write("0001-old.md", MADR_ACCEPTED.format(title="Old"))
        run("new", "--dir", str(self.dir), "--title", "New", "--status", "accepted", "--supersedes", "1")
        new_text = (self.dir / "0002-new.md").read_text(encoding="utf-8")
        self.assertIn("- Supersedes: [0001](0001-old.md)", new_text)
        code, out, _ = run("lint", "--dir", str(self.dir))
        self.assertEqual(code, 0, out)
        self.assertIn("0 error(s)", out)

    def test_supersedes_keeps_the_decision_and_context_of_the_old_record(self) -> None:
        def sections(text: str) -> tuple:
            context = text.split("## Context and Problem Statement")[1].split("## Decision Drivers")[0]
            decision = text.split("## Decision Outcome")[1].split("### Consequences")[0]
            return context, decision

        old = self.write("0001-old.md", MADR_ACCEPTED.format(title="Old"))
        before = sections(old.read_text(encoding="utf-8"))
        run("new", "--dir", str(self.dir), "--title", "New", "--status", "accepted", "--supersedes", "1")
        self.assertEqual(before, sections(old.read_text(encoding="utf-8")))

    def test_supersedes_writes_nothing_outside_the_folder(self) -> None:
        sibling = self.root / "other.md"
        sibling.write_text("keep me\n", encoding="utf-8")
        self.write("0001-old.md", MADR_ACCEPTED.format(title="Old"))
        run("new", "--dir", str(self.dir), "--title", "New", "--status", "accepted", "--supersedes", "1")
        self.assertEqual(sibling.read_text(encoding="utf-8"), "keep me\n")
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["decisions", "other.md"])
        self.assertEqual([p.name for p in self.dir.iterdir() if p.name.startswith(".")], [])

    def test_superseding_a_proposed_record_is_refused_and_writes_nothing(self) -> None:
        old = self.write("0001-old.md", MADR_PROPOSED.format(title="Old"))
        before = old.read_text(encoding="utf-8")
        code, _, err = run("new", "--dir", str(self.dir), "--title", "New", "--supersedes", "1")
        self.assertEqual(code, 2)
        self.assertIn("only an accepted record", err)
        self.assertEqual(old.read_text(encoding="utf-8"), before)
        self.assertEqual(len(list(self.dir.glob("*.md"))), 1)

    def test_superseding_a_missing_number_is_refused(self) -> None:
        code, _, err = run("new", "--dir", str(self.dir), "--title", "New", "--supersedes", "7")
        self.assertEqual(code, 2)
        self.assertIn("no record numbered 0007", err)
        self.assertEqual(list(self.dir.glob("*.md")), [])

    def test_proposed_supersession_prints_a_note(self) -> None:
        self.write("0001-old.md", MADR_ACCEPTED.format(title="Old"))
        code, _, err = run("new", "--dir", str(self.dir), "--title", "New", "--supersedes", "1")
        self.assertEqual(code, 0)
        self.assertIn("note:", err)


class UsageErrors(Folder):
    def test_missing_folder_is_exit_2_for_each_subcommand(self) -> None:
        missing = str(self.root / "nope")
        self.assertEqual(run("lint", "--dir", missing)[0], 2)
        self.assertEqual(run("index", "--dir", missing)[0], 2)
        self.assertEqual(run("new", "--dir", missing, "--title", "x")[0], 2)

    def test_new_refuses_status_superseded(self) -> None:
        code, _, err = run("new", "--dir", str(self.dir), "--title", "x", "--status", "superseded")
        self.assertEqual(code, 2)
        self.assertIn("--status must be one of", err)
        self.assertEqual(list(self.dir.glob("*.md")), [])

    def test_new_refuses_a_title_without_letters_or_digits(self) -> None:
        self.assertEqual(run("new", "--dir", str(self.dir), "--title", "!!!")[0], 2)
        self.assertEqual(list(self.dir.glob("*.md")), [])

    def test_unknown_subcommand_and_missing_arguments_exit_2(self) -> None:
        self.assertEqual(run("frobnicate")[0], 2)
        self.assertEqual(run("lint")[0], 2)

    def test_help_exits_0(self) -> None:
        self.assertEqual(run("--help")[0], 0)


class IndexCommand(Folder):
    def test_index_table_is_sorted_and_linked(self) -> None:
        self.write("0002-b.md", MADR_PROPOSED.format(title="Second | pipe"))
        self.write("0001-a.md", MADR_ACCEPTED.format(title="First"))
        code, out, _ = run("index", "--dir", str(self.dir))
        self.assertEqual(code, 0)
        lines = out.splitlines()
        self.assertEqual(lines[0], "| Number | Title | Status | Date |")
        self.assertIn("| 0001 | [First](0001-a.md) | accepted | 2026-02-10 |", lines[2])
        self.assertIn("Second \\| pipe", lines[3])

    def test_index_json_has_number_title_status_date_and_file(self) -> None:
        self.write("0001-a.md", MADR_ACCEPTED.format(title="First"))
        code, out, _ = run("index", "--dir", str(self.dir), "--json")
        self.assertEqual(code, 0)
        rows = json.loads(out)
        self.assertEqual(rows[0], {"number": "0001", "title": "First", "status": "accepted",
                                   "date": "2026-02-10", "file": "0001-a.md"})


if __name__ == "__main__":
    unittest.main()
