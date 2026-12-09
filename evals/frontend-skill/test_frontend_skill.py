"""Checks for the frontend-skill package: structure, links, required sections and brand neutrality.

Run from the repository root:
    python3 -m unittest discover -s evals/frontend-skill -t evals/frontend-skill -v
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skills" / "frontend-skill"
SKILL_MD = SKILL / "SKILL.md"
REFERENCES = SKILL / "references"

# Brand, product and vendor names that must not appear in the package. Matching is
# case-insensitive except for the capitalised names, which are matched exactly so that
# ordinary words such as "material" in the generic sense stay allowed.
DENY_INSENSITIVE = re.compile(
    r"\b(claude|cursor|codex|opencode|linear|tailwind|apple|nielsen|figma|"
    r"devtools|lighthouse|webpagetest|chromebook|chromium|safari|firefox|"
    r"roboto|dynamic island|san francisco|sf symbols|sf pro|sf compact|xcode|iphone|ipad\b|"
    r"cupertino|predictive back|google|microsoft|dieter rams|material 3|"
    r"core web vitals|react devtools|framer|gsap|three\.js|ogl|storybook|style dictionary|sentry|datadog|new relic|jetpack|arial black|ibm plex|axe|dm sans|fraunces|playfair display|space grotesk|instrument sans|plus jakarta sans|space mono|cormorant|newsreader|crimson|syne|outfit|lora)\b",
    re.IGNORECASE,
)
# Capitalised names are matched exactly, so generic lowercase uses ("switch windows", "browser
# chrome", "reference material") stay allowed. "Reference Material" is a heading, not a brand.
DENY_EXACT = re.compile(r"(?<!Reference )\b(Material|HIG|Google|Apple|Windows|Chrome|Excel|Inter|WAVE|Impact-font)\b")
CANONICAL_ATTRIBUTION = "## Git attribution"
OWNED_REFERENCES = {
    "harden.md", "optimize.md", "overdrive.md", "polish.md", "shape.md",
    "mode-operate.md", "mode-persuade.md", "mode-read.md",
}

# Platform identifiers (iOS, iPadOS, Android, React) stay, because native scope depends on them.


def package_files() -> list[Path]:
    return sorted(
        p for p in SKILL.rglob("*")
        if p.is_file() and p.suffix in {".md", ".txt", ".py"} and "__pycache__" not in p.parts
    )


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def frontmatter(text: str) -> dict[str, str]:
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        return {}
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if not sep or key.startswith(" "):
            continue
        value = value.strip()
        if value.startswith('"') and value.endswith('"'):
            value = json.loads(value)
        fields[key.strip()] = value
    return fields


def strip_canonical_attribution(text: str) -> str:
    index = text.find(CANONICAL_ATTRIBUTION)
    return text if index == -1 else text[:index]


class FrontmatterTests(unittest.TestCase):
    def test_name_matches_folder_and_is_portable(self):
        fields = frontmatter(read(SKILL_MD))
        self.assertEqual(fields.get("name"), "frontend-skill")
        self.assertRegex(fields["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")

    def test_description_within_portable_limit_and_states_trigger(self):
        fields = frontmatter(read(SKILL_MD))
        description = fields.get("description", "")
        self.assertTrue(description, "description is required")
        self.assertLessEqual(len(description), 1024)
        self.assertIn("redesign", description.lower())
        self.assertIn("behaviour specs", description)

    def test_frontmatter_holds_only_portable_fields(self):
        fields = frontmatter(read(SKILL_MD))
        self.assertEqual(set(fields) - {"name", "description"}, set(), "frontmatter should hold only name and description")

    def test_description_names_near_miss_neighbours(self):
        description = frontmatter(read(SKILL_MD))["description"]
        for neighbour in ("dataviz", "accessibility-audit", "performance-investigation"):
            self.assertIn(neighbour, description)
            self.assertTrue((REPO / "skills" / neighbour).is_dir(), neighbour)

    def test_body_is_under_five_hundred_lines(self):
        self.assertLess(len(read(SKILL_MD).splitlines()), 500)


class LinkTests(unittest.TestCase):
    LINK = re.compile(r"\]\(([^)\s]+)\)")

    def test_every_relative_link_resolves(self):
        broken = []
        for path in package_files():
            for target in self.LINK.findall(read(path)):
                if target.startswith(("http://", "https://", "#", "mailto:")):
                    continue
                file_part = target.split("#", 1)[0]
                if not file_part:
                    continue
                if not (path.parent / file_part).resolve().exists():
                    broken.append(f"{path.relative_to(SKILL)} -> {target}")
        self.assertEqual(broken, [])

    def test_every_reference_is_reachable_from_the_index(self):
        linked_from_skill = set(self.LINK.findall(read(SKILL_MD)))
        linked_names = {Path(t.split("#", 1)[0]).name for t in linked_from_skill if "references/" in t}
        orphans = []
        for ref in sorted(REFERENCES.glob("*.md")):
            if ref.name not in linked_names:
                orphans.append(ref.name)
        self.assertEqual(orphans, [], "every reference should be linked from SKILL.md")

    def test_every_playbook_row_has_a_reference(self):
        rows = re.findall(r"^\| `([a-z.\-]+)` \|.*?\[([^\]]+)\]\(([^)]+)\)", read(SKILL_MD), re.MULTILINE)
        self.assertGreaterEqual(len(rows), 20)
        for name, _, target in rows:
            self.assertTrue((SKILL / target).is_file(), f"playbook {name} points at a missing file: {target}")


class NewReferenceTests(unittest.TestCase):
    def assertHeadings(self, name: str, headings: list[str]):
        text = read(REFERENCES / name)
        for heading in headings:
            self.assertIn(heading, text, f"{name} is missing {heading!r}")

    def test_experience_reference_covers_spec_structure(self):
        self.assertHeadings(
            "experience.md",
            [
                "## Is a spec worth writing?",
                "## Two documents, two jobs",
                "## Precedence",
                "## EXPERIENCE.md structure",
                "## Writing it",
                "## Check before handing off",
            ],
        )

    def test_experience_states_precedence_rule(self):
        text = read(REFERENCES / "experience.md")
        self.assertIn("Mockups illustrate; the written spec decides.", text)

    def test_layout_rules_cover_structure_motion_controls_forms_copy_and_verify(self):
        self.assertHeadings(
            "layout-rules.md",
            [
                "## Page kind decides the page",
                "## Sections",
                "## Motion ranges",
                "## Controls",
                "## Forms",
                "## Copy",
                "## Verify",
            ],
        )

    def test_layout_rules_name_the_widths_and_tap_target(self):
        text = read(REFERENCES / "layout-rules.md")
        for width in ("1440", "1024", "768", "390", "320"):
            self.assertIn(width, text)
        self.assertIn("44 by 44", text)

    def test_principles_list_all_ten(self):
        numbered = re.findall(r"^(\d+)\. \*\*", read(REFERENCES / "principles.md"), re.MULTILINE)
        self.assertEqual(numbered, [str(i) for i in range(1, 11)])

    def test_sources_lists_every_source_kind_and_licence_position(self):
        text = read(REFERENCES / "sources.md")
        self.assertIn("| Source kind | Used for | Licence position |", text)
        self.assertGreaterEqual(text.count("\n| "), 6)
        self.assertIn("No licence file was found", text)

    def test_craft_floor_points_at_layout_rules(self):
        self.assertIn("(layout-rules.md)", read(REFERENCES / "craft-floor.md"))

    def test_audit_states_limits_of_a_visual_review(self):
        self.assertIn("Limits of a visual review", read(REFERENCES / "audit.md"))

    def test_harden_covers_stale_responses_and_unknown_outcomes(self):
        text = read(REFERENCES / "harden.md")
        self.assertIn("## Requests, responses and races", text)
        self.assertIn("Apply a response only if it belongs to the current request", text)
        self.assertRegex(text, r"ticket !== latest")
        self.assertIn("## When a save's outcome is unknown", text)
        self.assertIn("Never offer a blind retry for a non-idempotent write", text)

    def test_stress_fixtures_are_seeded_real_path_and_shrunk(self):
        text = read(REFERENCES / "harden.md")
        section = text[text.index("## Stress fixtures"):]
        for phrase in ("fixed seed", "real data-loading path", "shrink it", "right-to-left", "missing"):
            self.assertIn(phrase, section)
        self.assertIn("harden.md#stress-fixtures", read(REFERENCES / "polish.md"))

    def test_skill_links_and_explains_the_lint_script(self):
        text = read(SKILL_MD)
        self.assertIn("](scripts/ui_lint.py)", text)
        self.assertIn("--baseline", text)
        self.assertIn("--save-baseline", text)
        self.assertTrue((SKILL / "scripts" / "ui_lint.py").is_file())

    def test_long_references_have_contents(self):
        missing = [p.name for p in sorted(REFERENCES.glob("*.md"))
                   if p.name in OWNED_REFERENCES and len(read(p).splitlines()) > 150 and "## Contents" not in read(p)]
        self.assertEqual(missing, [])


class BrandNeutralityTests(unittest.TestCase):
    def test_no_brand_or_product_names_outside_the_canonical_attribution_section(self):
        hits = []
        for path in package_files():
            text = read(path)
            if path == SKILL_MD:
                text = strip_canonical_attribution(text)
            for match in DENY_INSENSITIVE.finditer(text):
                hits.append(f"{path.relative_to(SKILL)}: {match.group(0)!r}")
            for match in DENY_EXACT.finditer(text):
                hits.append(f"{path.relative_to(SKILL)}: {match.group(0)!r}")
        self.assertEqual(hits, [])

    def test_no_local_paths_or_contact_addresses(self):
        hits = []
        for path in package_files():
            text = read(path)
            if "/Users/" in text or "/home/" in text:
                hits.append(f"{path.relative_to(SKILL)}: local path")
            if re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text):
                hits.append(f"{path.relative_to(SKILL)}: email address")
        self.assertEqual(hits, [])

    def test_canonical_attribution_section_is_last(self):
        text = read(SKILL_MD)
        self.assertTrue(text.rstrip().endswith(text[text.index(CANONICAL_ATTRIBUTION):].rstrip()))

class TriggerFixtureTests(unittest.TestCase):
    """The trigger fixture is the contract for when the skill should and should not load."""

    def setUp(self):
        self.fixture = json.loads((Path(__file__).parent / "trigger-queries.json").read_text(encoding="utf-8"))

    def test_fixture_has_positive_and_near_miss_prompts_with_expectations(self):
        self.assertEqual(self.fixture["skill"], "frontend-skill")
        self.assertGreaterEqual(len(self.fixture["should_trigger"]), 3)
        self.assertGreaterEqual(len(self.fixture["should_not_trigger"]), 2)
        for item in self.fixture["should_trigger"] + self.fixture["should_not_trigger"]:
            self.assertTrue(item["prompt"].strip() and item["expected"].strip())

    def test_near_misses_name_the_skill_that_should_take_them(self):
        skills = {p.name for p in (REPO / "skills").iterdir() if p.is_dir()}
        for item in self.fixture["should_not_trigger"]:
            named = [n for n in skills if n in item["expected"]]
            self.assertTrue(named, f"near miss should name its owner: {item['prompt'][:50]}")
            self.assertNotEqual(named, ["frontend-skill"])

    def test_every_positive_prompt_shares_vocabulary_with_the_description(self):
        text = SKILL_MD.read_text(encoding="utf-8")
        desc = re.search(r"^description:\s*(.*)$", text, re.M).group(1).lower()
        words = lambda t: {w for w in re.findall(r"[a-z]{4,}", t.lower())}
        for item in self.fixture["should_trigger"]:
            self.assertTrue(words(item["prompt"]) & words(desc), item["prompt"][:50])



if __name__ == "__main__":
    unittest.main()
