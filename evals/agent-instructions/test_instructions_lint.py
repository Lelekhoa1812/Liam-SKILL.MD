"""Tests for skills/agent-instructions/scripts/instructions_lint.py.

Run from the repository root:
    python3 -m unittest discover -s evals/agent-instructions -t evals/agent-instructions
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
SCRIPT = ROOT / "skills" / "agent-instructions" / "scripts" / "instructions_lint.py"

spec = importlib.util.spec_from_file_location("instructions_lint", SCRIPT)
lint_mod = importlib.util.module_from_spec(spec)
sys.modules["instructions_lint"] = lint_mod
assert spec.loader is not None
spec.loader.exec_module(lint_mod)

GOOD = """# Shop

## Commands

- Test one file: `pnpm vitest run <file>`.
- Test everything: `pnpm test:unit`, because the root `test` script only lints docs.
- Lint: `make lint`.

## Policy

- Never push to `main`; open a pull request, because `main` deploys to production.
- Do not edit `src/generated/`; run `make codegen`, which overwrites it.
"""


class Repo:
    """A temporary repository with helpers to add files and run the linter."""

    def __init__(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def write(self, rel: str, text: str) -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def standard(self) -> "Repo":
        self.write("package.json", json.dumps({"scripts": {"test:unit": "vitest run", "lint": "eslint ."}}))
        self.write("Makefile", "lint:\n\truff check .\ncodegen:\n\tpython gen.py\n.PHONY: lint codegen\n")
        self.write("src/generated/.keep", "")
        return self

    def run(self, *extra: str) -> tuple[int, dict]:
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = lint_mod.main([str(self.root), "--json", *extra])
        data = json.loads(out.getvalue()) if out.getvalue().strip().startswith("{") else {"stderr": err.getvalue()}
        return code, data

    def codes(self, *extra: str) -> list[str]:
        return [f["code"] for f in self.run(*extra)[1].get("findings", [])]

    def close(self) -> None:
        self._tmp.cleanup()


class LintCase(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Repo().standard()

    def tearDown(self) -> None:
        self.repo.close()


class CleanFile(LintCase):
    def test_good_file_passes(self) -> None:
        self.repo.write("AGENTS.md", GOOD)
        code, data = self.repo.run()
        self.assertEqual(data["findings"], [], data["findings"])
        self.assertEqual(code, 0)

    def test_pointer_file_is_not_a_second_canonical(self) -> None:
        self.repo.write("AGENTS.md", GOOD)
        self.repo.write("CLAUDE.md", "@AGENTS.md\n")
        self.assertEqual(self.repo.codes(), [])


class Discovery(LintCase):
    def test_finds_tool_specific_files(self) -> None:
        self.repo.write("AGENTS.md", GOOD)
        self.repo.write(".cursor/rules/web.mdc", "---\nglobs: web/**\n---\n- Use `pnpm test:unit`.\n")
        self.repo.write(".github/copilot-instructions.md", "@AGENTS.md\n")
        self.repo.write("services/api/AGENTS.md", "- Run `make lint` here.\n")
        self.repo.write("node_modules/pkg/AGENTS.md", "- ignored\n")
        _, data = self.repo.run()
        files = {f["file"] for f in data["files"]}
        self.assertEqual(files, {"AGENTS.md", ".cursor/rules/web.mdc", ".github/copilot-instructions.md", "services/api/AGENTS.md"})

    def test_mdc_without_always_apply_is_not_always_loaded(self) -> None:
        self.repo.write("AGENTS.md", GOOD)
        self.repo.write(".cursor/rules/web.mdc", "---\nglobs: web/**\nalwaysApply: false\n---\n- x\n")
        self.repo.write(".cursor/rules/all.mdc", "---\nalwaysApply: true\n---\n- y\n")
        _, data = self.repo.run()
        loaded = {f["file"]: f["always_loaded"] for f in data["files"]}
        self.assertFalse(loaded[".cursor/rules/web.mdc"])
        self.assertTrue(loaded[".cursor/rules/all.mdc"])
        self.assertFalse(lint_mod.is_always_loaded(".github/instructions/a.instructions.md", {"applyTo": "src/**"}, True))
        self.assertTrue(lint_mod.is_always_loaded(".github/instructions/a.instructions.md", {"applyTo": "**"}, True))

    def test_no_instruction_files_is_input_error(self) -> None:
        code, data = self.repo.run()
        self.assertEqual(code, 2)
        self.assertIn("no agent instruction files", data["stderr"])

    def test_missing_target_is_input_error(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lint_mod.main([str(self.repo.root / "nope")]), 2)

    def test_unknown_ignore_code_is_usage_error(self) -> None:
        self.repo.write("AGENTS.md", GOOD)
        code, _ = self.repo.run("--ignore", "not-a-code")
        self.assertEqual(code, 2)

    def test_non_utf8_file_is_input_error(self) -> None:
        (self.repo.root / "AGENTS.md").write_bytes(b"- caf\xe9\n")
        code, _ = self.repo.run()
        self.assertEqual(code, 2)


class Size(LintCase):
    def test_line_budget(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "\n".join(f"Line {i} of filler." for i in range(30)))
        self.assertIn("size", self.repo.codes("--max-lines", "20"))

    def test_byte_budget(self) -> None:
        self.repo.write("AGENTS.md", GOOD)
        self.assertIn("size", self.repo.codes("--max-bytes", "100"))

    def test_total_budget_counts_only_always_loaded(self) -> None:
        self.repo.write("AGENTS.md", GOOD)
        self.repo.write("services/api/AGENTS.md", "x" * 5000 + "\n")
        self.assertNotIn("size-total", self.repo.codes("--max-total-bytes", "2000"))
        self.repo.write("CLAUDE.md", "@AGENTS.md\n" + "y" * 3000 + "\n")
        self.assertIn("size-total", self.repo.codes("--max-total-bytes", "2000"))


class Paths(LintCase):
    def test_missing_code_span_path(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "- Seed with `scripts/seed.sh`, because fixtures are large.\n")
        _, data = self.repo.run()
        msgs = [f["message"] for f in data["findings"] if f["code"] == "missing-path"]
        self.assertTrue(any("scripts/seed.sh" in m for m in msgs), msgs)

    def test_existing_paths_pass(self) -> None:
        self.repo.write("docs/db.md", "# db\n")
        self.repo.write("AGENTS.md", GOOD + "- Before editing migrations, read [the rules](docs/db.md) and `docs/db.md#ordering`.\n")
        self.assertNotIn("missing-path", self.repo.codes())

    def test_missing_link_and_import(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "- Read [the guide](docs/guide.md) first, because it lists owners.\n")
        self.repo.write("CLAUDE.md", "@docs/agents.md\n")
        _, data = self.repo.run()
        missing = [f for f in data["findings"] if f["code"] == "missing-path"]
        self.assertEqual({f["file"] for f in missing}, {"AGENTS.md", "CLAUDE.md"})

    def test_branch_and_repo_slugs_are_not_paths(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "- Rebase on `origin/main`, because merges clutter history.\n- Upstream is `acme/shop`; never push there, because it is read-only.\n")
        self.assertNotIn("missing-path", self.repo.codes())

    def test_stale_subpath_under_existing_folder_is_flagged(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "- Handlers live in `src/handlers`, which the router imports.\n")
        self.assertIn("missing-path", self.repo.codes())

    def test_urls_globs_env_and_never_commit_are_skipped_or_resolved(self) -> None:
        self.repo.write("src/a.ts", "")
        text = GOOD + (
            "- Docs: https://example.com/a/b.md and `https://example.com/x.json`.\n"
            "- Tests match `src/**/*.ts`.\n"
            "- Never commit `.env.local`, because it holds keys.\n"
            "- Never commit `secrets/prod.json`, because it holds keys.\n"
        )
        self.repo.write("AGENTS.md", text)
        self.assertNotIn("missing-path", self.repo.codes())

    def test_glob_with_no_match_is_flagged(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "- Tests match `tests/**/*.spec.ts`.\n")
        self.assertIn("missing-path", self.repo.codes())

    def test_script_arguments_in_shell_block(self) -> None:
        self.repo.write("tools/ok.py", "")
        block = "\n```bash\npython tools/ok.py\npython tools/gone.py --fast\ncd services/missing && make lint\n```\n"
        self.repo.write("AGENTS.md", GOOD + block)
        _, data = self.repo.run()
        msgs = [f["message"] for f in data["findings"] if f["code"] == "missing-path"]
        self.assertTrue(any("tools/gone.py" in m for m in msgs), msgs)
        self.assertTrue(any("services/missing/" in m for m in msgs), msgs)
        self.assertFalse(any("tools/ok.py" in m for m in msgs), msgs)

    def test_paths_inside_non_shell_fence_are_ignored(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "\n```json\n{\"file\": \"nope/missing.json\"}\n```\n")
        self.assertNotIn("missing-path", self.repo.codes())

    def test_looks_like_path_filters(self) -> None:
        f = lint_mod.looks_like_path
        self.assertEqual(f("src/app.ts:12"), "src/app.ts")
        self.assertEqual(f("package.json"), "package.json")
        self.assertEqual(f("Makefile"), "Makefile")
        self.assertIsNone(f("Node.js"))
        self.assertIsNone(f("@types/node"))
        self.assertIsNone(f("v1.2.3"))
        self.assertIsNone(f("--fix"))
        self.assertIsNone(f("example.com/path"))
        self.assertIsNone(f("pnpm"))


class Scripts(LintCase):
    def test_missing_npm_script_suggests_close_name(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "- Run `pnpm test:units` before pushing, because CI is slow.\n")
        _, data = self.repo.run()
        msgs = [f["message"] for f in data["findings"] if f["code"] == "missing-script"]
        self.assertTrue(msgs and "test:unit" in msgs[0], msgs)

    def test_npm_forms(self) -> None:
        lines = "\n```sh\nnpm test\nnpm run lint\nyarn lint\nbun run lint\npnpm --filter web lint\npnpm install\nnpm ci\nyarn workspace web lint\n```\n"
        self.repo.write("AGENTS.md", GOOD + lines)
        _, data = self.repo.run()
        msgs = [f["message"] for f in data["findings"] if f["code"] == "missing-script"]
        self.assertEqual(len(msgs), 1, msgs)
        self.assertIn("`npm test`", msgs[0])

    def test_scripts_from_nested_package_json_count(self) -> None:
        self.repo.write("apps/web/package.json", json.dumps({"scripts": {"e2e": "playwright test"}}))
        self.repo.write("AGENTS.md", GOOD + "- In `apps/web/`: run `pnpm --filter web e2e`, which needs a dev server.\n")
        self.assertNotIn("missing-script", self.repo.codes())

    def test_no_package_json(self) -> None:
        (self.repo.root / "package.json").unlink()
        self.repo.write("AGENTS.md", GOOD)
        _, data = self.repo.run()
        msgs = [f["message"] for f in data["findings"] if f["code"] == "missing-script"]
        self.assertTrue(any("none was found" in m for m in msgs), msgs)

    def test_make_targets(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "\n```bash\nmake -j 4 lint\nmake deploy\nmake VERBOSE=1 codegen\n```\n")
        _, data = self.repo.run()
        msgs = [f["message"] for f in data["findings"] if f["code"] == "missing-script"]
        self.assertEqual(len(msgs), 1, msgs)
        self.assertIn("deploy", msgs[0])

    def test_make_with_directory_and_include(self) -> None:
        self.repo.write("services/api/Makefile", "include common.mk\nserve:\n\tuvicorn app:app\n")
        self.repo.write("services/api/common.mk", "test-api:\n\tpytest\n")
        self.repo.write("AGENTS.md", GOOD + "- API tests: `make -C services/api test-api`, which also starts the db.\n- Serve: `make -C services/api serve`.\n- Gone: `make -C services/api migrate`.\n")
        _, data = self.repo.run()
        msgs = [f["message"] for f in data["findings"] if f["code"] == "missing-script"]
        self.assertEqual(len(msgs), 1, msgs)
        self.assertIn("migrate", msgs[0])

    def test_pattern_rule_makefile_is_not_judged(self) -> None:
        self.repo.write("Makefile", "%:\n\t@echo $@\n")
        self.repo.write("AGENTS.md", GOOD.replace("make codegen", "make anything"))
        self.assertNotIn("missing-script", self.repo.codes())

    def test_pyproject_scripts_and_dependencies(self) -> None:
        self.repo.write("pyproject.toml", (
            "[project]\nname = 'x'\ndependencies = ['httpx']\n[project.scripts]\nserve = 'x:main'\n"
            "[dependency-groups]\ndev = ['pytest>=8', 'Ruff']\n[tool.poe.tasks]\ncheck = 'ruff check'\n"
        ))
        block = "\n```bash\nuv run pytest -q\nuv run serve\nuv run ruff check .\nuv run --with rich lintall\nuv run poe check\npoe typecheck\nuv run -m mypy src\nuv run scripts/tool.py\n```\n"
        self.repo.write("AGENTS.md", GOOD + block)
        _, data = self.repo.run()
        msgs = sorted(f["message"] for f in data["findings"] if f["code"] == "missing-script")
        self.assertEqual(len(msgs), 2, msgs)
        self.assertTrue(any("lintall" in m for m in msgs))
        self.assertTrue(any("typecheck" in m for m in msgs))

    def test_split_commands(self) -> None:
        cmds = lint_mod.split_commands("$ FOO=1 npm run build && sudo make lint | tee out.txt")
        self.assertEqual(cmds[0][:3], ["npm", "run", "build"])
        self.assertEqual(cmds[1][:2], ["make", "lint"])
        self.assertEqual(lint_mod.split_commands("echo 'unbalanced"), [["echo", "'unbalanced"]])


class Rules(LintCase):
    def test_duplicate_within_file(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "- Never push to `main`; open a pull request, because `main` deploys to production.\n")
        self.assertIn("duplicate-rule", self.repo.codes())

    def test_duplicate_file_across_files(self) -> None:
        self.repo.write("AGENTS.md", GOOD)
        self.repo.write("CLAUDE.md", GOOD.replace("# Shop", "# Shop (copy)"))
        codes = self.repo.codes("--pointer-lines", "5")
        self.assertIn("duplicate-rule", codes)
        self.assertIn("duplicate-file", codes)
        self.assertIn("several-canonical", codes)

    def test_contradiction_across_files(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "- Always squash commits when merging, because history stays linear.\n")
        self.repo.write(".github/copilot-instructions.md", "- Never squash commits when merging, because reviewers need each step.\n")
        _, data = self.repo.run()
        found = [f for f in data["findings"] if f["code"] == "contradiction"]
        self.assertEqual(len(found), 1, found)
        self.assertIn("AGENTS.md", found[0]["message"])

    def test_prohibition_with_alternative_is_not_a_contradiction(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "- Do not use npm; use pnpm instead, because the lockfile is pnpm's.\n- Use pnpm, not yarn, because of workspaces.\n")
        self.assertNotIn("contradiction", self.repo.codes())

    def test_scoped_rules_are_not_contradictions(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "- In `web/`, always use vitest, because jest is not installed there.\n- In `api/`, never use vitest, because the suite is pytest.\n")
        self.assertNotIn("contradiction", self.repo.codes())

    def test_no_reason(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "- Never edit `CHANGELOG.md` by hand.\n- Only edit files under `src/` - the rest is vendored.\n- Never touch `src/generated/`: generated by `make codegen`.\n")
        _, data = self.repo.run()
        lines = [f["line"] for f in data["findings"] if f["code"] == "no-reason"]
        self.assertEqual(len(lines), 1, data["findings"])

    def test_vague_without_check(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "- Handle errors properly.\n- Follow best practices, checked by `make lint`.\n")
        _, data = self.repo.run()
        vague = [f for f in data["findings"] if f["code"] == "vague"]
        self.assertEqual(len(vague), 1, vague)
        self.assertIn("properly", vague[0]["message"])

    def test_undated_pitfall(self) -> None:
        text = GOOD + (
            "\n## Known pitfalls\n\n"
            "- Agents run `pytest` from the root, which skips the API tests.\n"
            "- 2026-03-01: validate every row before commit, because partial imports corrupt totals (PR #42).\n"
            "- 2026-04-02: regenerate the client after schema edits, or CI fails.\n"
        )
        self.repo.write("AGENTS.md", text)
        _, data = self.repo.run()
        found = [f for f in data["findings"] if f["code"] == "undated-pitfall"]
        self.assertEqual(len(found), 2, found)
        self.assertIn("date", found[0]["message"])
        self.assertIn("evidence", found[1]["message"])
        self.assertNotIn("date and", found[1]["message"])

    def test_commands_late_and_missing(self) -> None:
        filler = "".join(f"- Rule {i} keeps the tree tidy, because reviews are faster.\n" for i in range(25))
        self.repo.write("AGENTS.md", "# Shop\n\n" + filler + "\n- Test: `make lint`.\n")
        self.assertIn("commands-late", self.repo.codes())
        self.repo.write("AGENTS.md", "# Shop\n\n" + filler)
        self.assertIn("no-commands", self.repo.codes())

    def test_rules_in_code_blocks_are_not_rules(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "\n```text\n- Never do the thing.\n- Never do the thing.\n```\n")
        codes = self.repo.codes()
        self.assertNotIn("duplicate-rule", codes)
        self.assertNotIn("no-reason", codes)


class Controls(LintCase):
    def test_inline_ignore(self) -> None:
        self.repo.write("CHANGELOG.md", "# Changes\n")
        text = GOOD + "<!-- instructions-lint: ignore no-reason -->\n- Never edit `CHANGELOG.md` by hand.\n- Handle errors properly. <!-- instructions-lint: ignore -->\n"
        self.repo.write("AGENTS.md", text)
        self.assertEqual(self.repo.codes(), [])

    def test_ignore_flag_and_fail_on(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "- Handle errors properly.\n")
        code, data = self.repo.run("--fail-on", "error")
        self.assertEqual(code, 0)
        self.assertEqual([f["code"] for f in data["findings"]], ["vague"])
        code, data = self.repo.run("--ignore", "vague")
        self.assertEqual((code, data["findings"]), (0, []))

    def test_text_output_and_help(self) -> None:
        self.repo.write("AGENTS.md", GOOD + "- Handle errors properly.\n")
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.repo.root)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("AGENTS.md:", result.stdout)
        self.assertIn("warning vague", result.stdout)
        helped = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(helped.returncode, 0)
        self.assertIn("--fail-on", helped.stdout)

    def test_explicit_files_with_root(self) -> None:
        path = self.repo.write("AGENTS.md", GOOD + "- Seed with `scripts/seed.sh`, because fixtures are large.\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = lint_mod.main([str(path), "--root", str(self.repo.root), "--json"])
        data = json.loads(out.getvalue())
        self.assertEqual(code, 1)
        self.assertEqual([f["code"] for f in data["findings"]], ["missing-path"])


class Helpers(unittest.TestCase):
    def test_stem_and_words(self) -> None:
        self.assertEqual(lint_mod.stem("committing"), "commit")
        self.assertEqual(lint_mod.stem("commits"), "commit")
        self.assertEqual(lint_mod.stem("pushes"), "push")
        self.assertNotIn("never", lint_mod.words_of("Never push to main"))

    def test_polarity(self) -> None:
        self.assertEqual(lint_mod.polarity("Never push to main"), "never")
        self.assertEqual(lint_mod.polarity("Always run the tests"), "always")
        self.assertEqual(lint_mod.polarity("Use pnpm, not npm"), "always")
        self.assertIsNone(lint_mod.polarity("The API lives in services"))

    def test_frontmatter(self) -> None:
        fields, end = lint_mod.parse_frontmatter(["---", "alwaysApply: true", "globs: a/**", "---", "body"])
        self.assertEqual((fields["alwaysApply"], end), ("true", 4))
        self.assertEqual(lint_mod.parse_frontmatter(["---", "never closed"]), ({}, 0))


if __name__ == "__main__":
    unittest.main()
