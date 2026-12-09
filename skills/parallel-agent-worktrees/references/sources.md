# Sources

Primary sources checked for the git behaviour this skill relies on. Re-check against `git <command> --help` for the installed git version before relying on a flag.

| Source | What it supported |
| --- | --- |
| https://git-scm.com/docs/git-worktree | `git worktree add` with `-b`, `-B`, `-d`, `--orphan` and `<commit-ish>`; the refusal when a branch is already checked out in another worktree, and the `-f` override; `git worktree remove` refusing unclean worktrees unless `--force`, and locked worktrees needing `--force` twice; `git worktree prune` and `lock`; `git worktree list --porcelain -z`; per-worktree HEAD and index with shared refs; the marker for branches checked out in linked worktrees. |
| https://git-scm.com/docs/git-branch | `git branch -d` deletes only a branch fully merged into its upstream or into HEAD; `-D` is shorthand for `--delete --force`; branches checked out in linked worktrees are highlighted in cyan and marked with a plus sign. |
| https://git-scm.com/docs/git-merge-tree | `git merge-tree --write-tree <a> <b>` prints the tree a merge would produce without touching the working tree or refs (git 2.38 or later). Checked locally on git 2.50: after a squash merge the printed tree equals the base tree, `git branch -d` refuses, `git diff <base>...<branch>` is not empty, and `git cherry` marks the squashed commits `+`. |
| https://git-scm.com/docs/git-cherry | `-` marks a commit with an equivalent change upstream, `+` one without, compared by patch id. |
| https://git-scm.com/docs/gitignore | Ignored files are not reported as untracked; checked locally that `git worktree remove` without `--force` deletes a worktree holding only an ignored `.env`. `git status --ignored` lists them with `!!`. |
| https://git-scm.com/docs/git-merge | The `--no-ff` option, which records a merge commit even when a fast-forward is possible. |

Process rules in this skill (one writer per worktree, merge in planned order, tests after each merge, brief contents) are the author's guidance, not claims from these sources.
