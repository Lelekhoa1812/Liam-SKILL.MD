"""Tests for skills/find-skill/scripts/find_skill.py: near misses, real matches and the pipeline checker.

Run from the repository root: python3 -m unittest discover -s evals/find-skill -v
"""

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("find_skill", ROOT / "skills" / "find-skill" / "scripts" / "find_skill.py")
fs = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = fs
spec.loader.exec_module(fs)

SKILLS = fs.load()


class NearMisses(unittest.TestCase):
    """Generic question words and verbs alone must not suggest any skill."""

    def test_question_words_and_generic_verbs_match_nothing(self):
        for query in (
            "what is the weather in Sydney tomorrow",
            "write a poem about autumn",
            "explain how this function works",
            "what should I do next",
        ):
            with self.subTest(query=query):
                self.assertEqual(fs.rank(query, SKILLS, 5), [])

    def test_single_description_word_is_not_enough(self):
        # "session" is a description term of several skills but is only one piece of evidence.
        self.assertEqual(fs.rank("session", SKILLS, 5), [])

    def test_stop_words_are_removed_from_query_terms(self):
        for word in ("what", "how", "write", "work", "should"):
            with self.subTest(word=word):
                self.assertNotIn(word, fs.tokens(word))


class RealMatches(unittest.TestCase):
    def test_bug_request_ranks_bugfix_first(self):
        top = fs.rank("fix this bug with a failing test", SKILLS, 3)
        self.assertEqual(top[0]["name"], "bugfix-with-failing-test")

    def test_handoff_request_ranks_handoff_first(self):
        top = fs.rank("write a handoff for a fresh session", SKILLS, 3)
        self.assertEqual(top[0]["name"], "handoff")

    def test_release_request_ranks_release_first(self):
        top = fs.rank("release a new version and write the changelog", SKILLS, 3)
        self.assertEqual(top[0]["name"], "release-and-changelog")

    def test_real_request_with_a_near_miss_word_still_matches(self):
        top = fs.rank("what is the best way to handoff a fresh session", SKILLS, 3)
        self.assertEqual(top[0]["name"], "handoff")

    def test_every_match_has_at_least_minimum_evidence(self):
        for query in ("fix this bug with a failing test", "write a handoff for a fresh session"):
            for row in fs.rank(query, SKILLS, 10):
                with self.subTest(query=query, skill=row["name"]):
                    self.assertGreaterEqual(len(row["matched"]), 1)


class PipelineCheck(unittest.TestCase):
    def test_unknown_name_is_reported(self):
        unknown, _ = fs.check_pipeline(["handoff", "no-such-skill"], SKILLS)
        self.assertEqual(unknown, ["no-such-skill"])

    def test_duplicate_stage_is_reported(self):
        _, problems = fs.check_pipeline(["handoff", "handoff"], SKILLS)
        self.assertTrue(any("more than once" in p for p in problems))

    def test_router_cannot_be_its_own_stage(self):
        _, problems = fs.check_pipeline(["find-skill", "handoff"], SKILLS)
        self.assertTrue(any("router" in p for p in problems))


if __name__ == "__main__":
    unittest.main()
