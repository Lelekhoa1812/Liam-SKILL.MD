import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "brief_check.py")
TEMPLATE = os.path.join(HERE, "..", "assets", "brief-template.md")

FULL = {
    "audience": "client managing director, non-technical, five minutes",
    "decision": "sign off projects A and B by 20 March",
    "conductor-goal": "client signs 2 of 3 projects, 3rd gets a workshop",
    "tone": "warm and direct, for example: here is what you get",
    "projects": "A works today (demo run 3 March), B has two steps to finish, C gathering",
    "done-when": "each step passes on the client's 30-row test list",
    "client-supplies": "provider key and test list, shared securely, blocks 12 March",
    "exclusions": "outreach sequences, assumed by the client in the last call",
    "dependencies": "access in place before delivery",
    "risks": "access delay, the client expects outreach",
    "dates": "delivery 1 week after approval",
    "costs": "usage on the client's own account",
    "length": "6 pages and 5 slides",
    "style": "reference deck theme, footer text, no em dashes",
    "never-send": "internal names and margin figures",
    "release-gate": "reviewer first, then the director",
    "handoff": "the person attaches and sends",
}


def run(text):
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as fh:
        fh.write(text)
    try:
        return subprocess.run([sys.executable, SCRIPT, fh.name], capture_output=True, text=True)
    finally:
        os.unlink(fh.name)


def brief(overrides=None, status="confirmed"):
    data = dict(FULL)
    data.update(overrides or {})
    return "\n".join("- **%s** [%s]: %s" % (k, status, v) for k, v in data.items())


class BriefCheck(unittest.TestCase):
    def test_help(self):
        r = subprocess.run([sys.executable, SCRIPT, "--help"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)

    def test_template_is_not_ready(self):
        r = subprocess.run([sys.executable, SCRIPT, TEMPLATE], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("NOT READY", r.stdout)

    def test_full_brief_is_ready(self):
        r = run(brief())
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_inferred_blocks(self):
        text = brief().replace("[confirmed]: client managing", "[inferred]: client managing")
        r = run(text)
        self.assertEqual(r.returncode, 1)
        self.assertIn("audience", r.stdout)

    def test_missing_field_blocks(self):
        text = "\n".join(l for l in brief().splitlines() if "**costs**" not in l)
        r = run(text)
        self.assertEqual(r.returncode, 1)
        self.assertIn("costs", r.stdout)

    def test_subjective_length_blocks(self):
        r = run(brief({"length": "short and professional"}))
        self.assertEqual(r.returncode, 1)
        self.assertIn("subjective", r.stdout)

    def test_measured_subjective_passes(self):
        r = run(brief({"length": "short: 5 pages"}))
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_missing_file(self):
        r = subprocess.run([sys.executable, SCRIPT, "/nonexistent/brief.md"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
