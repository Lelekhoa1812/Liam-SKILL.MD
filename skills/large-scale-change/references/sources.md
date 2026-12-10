# Sources

Read this to see which documentation backs a rule. Rules not listed here are the skill's own practice, drawn from running large changes.

| Source | Backs |
| --- | --- |
| [Python documentation: `ast`](https://docs.python.org/3/library/ast.html) | A rewrite over the syntax tree sees names, imports and literals as distinct nodes, which a regex cannot. |
| [Python documentation: `re`](https://docs.python.org/3/library/re.html) | The ledger's pattern syntax and its per-line matching. |
| [Python documentation: `fnmatch`](https://docs.python.org/3/library/fnmatch.html) | The include and exclude globs, where `*` also matches `/`. |
| [ESLint documentation: `no-restricted-imports`](https://eslint.org/docs/latest/rules/no-restricted-imports) and [`no-restricted-syntax`](https://eslint.org/docs/latest/rules/no-restricted-syntax) | Linters can ban an old import or call, which is how new old-style usages are blocked during the change. |
| [Git documentation: git revert](https://git-scm.com/docs/git-revert) | Reverting one batch's commits without touching others, which needs mechanical and behaviour changes in separate commits. |
| [Git documentation: git log, `-S` and `-G`](https://git-scm.com/docs/git-log) | Finding when a usage was added or removed while reconciling the ledger after a merge. |
