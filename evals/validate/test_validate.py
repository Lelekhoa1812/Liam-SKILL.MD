"""Tests for the checks added to scripts/validate.py: reference mentions, tables of contents and description overlap."""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("validate_script", ROOT / "scripts" / "validate.py")
validate = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = validate
spec.loader.exec_module(validate)


def make_skill(tmp: Path, refs: dict) -> Path:
    skill = tmp / "demo"
    (skill / "references").mkdir(parents=True)
    for name, text in refs.items():
        (skill / "references" / name).write_text(text, encoding="utf-8")
    return skill


class ReferenceChecks(unittest.TestCase):
    def run_check(self, refs, body):
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(Path(tmp), refs)
            rep = validate.Report()
            validate.check_references(skill, body, rep)
            return rep.warnings

    def test_a_mentioned_short_reference_passes(self):
        self.assertEqual(self.run_check({"a.md": "# A\nshort\n"}, "Read `references/a.md` when needed."), [])

    def test_an_unmentioned_reference_is_flagged(self):
        warnings = self.run_check({"a.md": "# A\n", "b.md": "# B\n"}, "Read [a](references/a.md).")
        self.assertEqual(len(warnings), 1)
        self.assertIn("b.md", warnings[0])

    def test_a_long_reference_without_a_table_of_contents_is_flagged(self):
        long = "# Title\n" + "line\n" * 160
        warnings = self.run_check({"a.md": long}, "references/a.md")
        self.assertEqual(len(warnings), 1)
        self.assertIn("table of contents", warnings[0])

    def test_a_long_reference_with_a_contents_heading_or_line_passes(self):
        for toc in ("## Contents\n\n- one\n", "Contents\n\n1. one\n", "## Table of contents\n- one\n"):
            long = "# Title\n\n" + toc + "line\n" * 160
            self.assertEqual(self.run_check({"a.md": long}, "references/a.md"), [], toc)

    def test_a_long_reference_with_anchor_links_passes(self):
        long = "# T\n[one](#a) [two](#b) [three](#c)\n" + "line\n" * 160
        self.assertEqual(self.run_check({"a.md": long}, "references/a.md"), [])


class AgentToolFallbacks(unittest.TestCase):
    def run_check(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(Path(tmp), {"a.md": text})
            rep = validate.Report()
            validate.check_agent_tool_fallbacks(skill, rep)
            return rep.errors

    def test_a_named_tool_without_a_fallback_is_an_error(self):
        errors = self.run_check("Ask with AskUserQuestion.\n")
        self.assertEqual(len(errors), 1)
        self.assertIn("AskUserQuestion", errors[0])

    def test_a_named_tool_with_a_fallback_on_the_same_line_passes(self):
        self.assertEqual(self.run_check("Ask with AskUserQuestion in Claude Code; otherwise ask in chat.\n"), [])

    def test_table_rows_and_code_fences_are_exempt(self):
        text = "| Claude Code | `AskUserQuestion` | notes |\n```\nAskUserQuestion(...)\n```\n"
        self.assertEqual(self.run_check(text), [])


class DescriptionOverlap(unittest.TestCase):
    def warnings(self, descriptions):
        rep = validate.Report()
        validate.check_description_overlap(descriptions, rep)
        return rep.warnings

    def test_distinct_descriptions_pass(self):
        self.assertEqual(self.warnings({
            "a": "Reviews Kubernetes manifests and Dockerfiles for privileged containers and missing probes",
            "b": "Writes changelog entries and picks the next semantic version from a diff",
        }), [])

    def test_near_identical_descriptions_are_flagged(self):
        text = "Plans which skills to load for a task and saves a checked plan with gates for every step"
        found = self.warnings({"a": text, "b": text + " today"})
        self.assertEqual(len(found), 1)
        self.assertIn("overlaps", found[0])


class FileListing(unittest.TestCase):
    def test_repo_files_skips_git_ignored_folders(self):
        names = {p.relative_to(ROOT).as_posix() for p in validate.repo_files()}
        self.assertIn("scripts/validate.py", names)
        self.assertFalse(any(n.startswith("research_notes/") for n in names))
        self.assertFalse(any(".git/" in n for n in names))


if __name__ == "__main__":
    unittest.main()


class PlainScalars(unittest.TestCase):
    def test_colon_space_in_unquoted_value_is_unsafe(self):
        self.assertTrue(validate.unsafe_plain_scalar("Runs a loop in two modes: hands-off and guided."))

    def test_hash_after_space_is_unsafe(self):
        self.assertTrue(validate.unsafe_plain_scalar("Checks issue #12 style refs"))

    def test_quoted_and_block_values_are_safe(self):
        self.assertFalse(validate.unsafe_plain_scalar('"Two modes: a and b."'))
        self.assertFalse(validate.unsafe_plain_scalar(">"))

    def test_plain_value_without_markers_is_safe(self):
        self.assertFalse(validate.unsafe_plain_scalar("Writes a handoff file for the next session, e.g. after a long run."))

    def test_text_of_key_reads_raw_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "SKILL.md"
            path.write_text('---\nname: x\ndescription: "a: b"\n---\nbody\n', encoding="utf-8")
            self.assertEqual(validate.text_of_key(path, "description"), '"a: b"')

