# Sources

Read this to see which documentation backs a rule. Rules not listed here are the skill's own practice.

| Source | Backs |
| --- | --- |
| [Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding Agents? (arXiv 2602.11988)](https://arxiv.org/abs/2602.11988) | Context files did not generally raise task success but raised inference cost by over 20%; instructions in them were followed, while repository overviews did not help. Backs keeping only behaviour-changing rules, leaving out tours, and testing a rule before trusting it. |
| [How Many Instructions Can LLMs Follow at Once? (arXiv 2507.11538)](https://arxiv.org/abs/2507.11538) | Instruction-following accuracy falls as the number of simultaneous instructions grows, with a bias towards earlier ones. Backs the size budget and putting commands first. |
| [Lost in the Middle: How Language Models Use Long Contexts (arXiv 2307.03172)](https://arxiv.org/abs/2307.03172) | Models use information at the start and end of a long context better than the middle. Backs putting the map at the top of a long document and splitting long documents. |
| [AGENTS.md format](https://agents.md/) | `AGENTS.md` as a shared, agent-neutral file name, with nested files for subprojects. Backs choosing it as the canonical file. |
| [Claude Code documentation: memory](https://code.claude.com/docs/en/memory) | `CLAUDE.md` loading and `@path` imports. Backs the one-line pointer file. |
| [GitHub Docs: adding repository custom instructions](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/add-custom-instructions/add-repository-instructions) | `.github/copilot-instructions.md` and path-scoped `.instructions.md` files with `applyTo`. Backs the file table and the linter's loading rules. |
| [Gemini CLI documentation: configuration](https://geminicli.com/docs/get-started/configuration/) | The configurable context file name. Backs pointing it at the canonical file. |
| [CommonMark specification 0.31.2](https://spec.commonmark.org/0.31.2/) | ATX and setext headings, fenced code blocks and their closing rules, HTML blocks. Backs how `doc_shard.py` and the linter find headings and skip code. |
| [GitHub Flavored Markdown specification](https://github.github.com/gfm/) | Tables, and heading anchors in the common lowercase-hyphen style. Backs the index anchors. |
| [Git documentation: git log](https://git-scm.com/docs/git-log) | `--diff-filter` and `--name-status` to list files deleted, renamed or modified since the last verified commit. Backs the refresh procedure. |
