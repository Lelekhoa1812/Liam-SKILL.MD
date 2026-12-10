# Sources

Read this to see which documentation backs a rule. Rules not listed here are the skill's own practice.

| Source | Backs |
| --- | --- |
| [Git documentation: git log](https://git-scm.com/docs/git-log) | The `--numstat`, `--no-renames`, `--reverse`, `--first-parent`, `--since` and `--until` options and the placeholders in the export format. |
| [Git documentation: git revert](https://git-scm.com/docs/git-revert) | A revert commit records "This reverts commit <hash>" in its message, which is how a revert is tied to the work it undid. |
| [Git documentation: git merge-base](https://git-scm.com/docs/git-merge-base) | Finding the start of a branch's range. |
| [Git documentation: git commit, fixup and squash](https://git-scm.com/docs/git-commit#Documentation/git-commit.txt---fixupamendrewordltcommitgt) | `fixup!` and `squash!` subjects mark follow-up corrections to earlier commits. |
| [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/) | The `fix:` and `revert:` subject types the script recognises. |
| [GitHub CLI manual: gh pr list](https://cli.github.com/manual/gh_pr_list) and [gh run list](https://cli.github.com/manual/gh_run_list) | One way to export pull requests, reviews and CI runs for the forge file; other forges have equivalents. |
| [Site Reliability Engineering, chapter 15: Postmortem Culture](https://sre.google/sre-book/postmortem-culture/) | Blameless review: focus on the contributing causes in the system, not on the people involved, so evidence is shared rather than hidden. |
| [DORA research: software delivery performance metrics](https://dora.dev/guides/dora-metrics-four-keys/) | Change failure rate (work that needed a fix or a revert after it shipped) as a measure of delivery, read for the team and never per person. |
