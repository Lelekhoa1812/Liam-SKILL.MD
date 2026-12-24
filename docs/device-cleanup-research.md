# Device cleanup research

Checked 2026-12-24. Product-specific facts are discovery leads, not stable deletion contracts; verify installed versions before use. The skill is vendor-neutral per repository rules.

- [Docker pruning](https://docs.docker.com/engine/manage-resources/pruning/): system prune spans several resource types; anonymous and named volumes have different defaults. [System df](https://docs.docker.com/reference/cli/docker/system/df/) reports shared and unique image data. These inform the exact-scope and non-additive-size rules.
- [Docker Desktop Linux disk FAQ](https://docs.docker.com/desktop/troubleshoot-and-support/faqs/linuxfaqs/): disk image allocation and recovery can differ from apparent size and may be delayed. Other platforms may differ.
- [Claude Code operation](https://code.claude.com/docs/en/how-claude-code-works): transcripts under project storage enable resume and rewind. Treat session data as user work.
- [Copilot CLI configuration](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference) and [session data](https://docs.github.com/en/enterprise-cloud@latest/copilot/concepts/security-governance-and-network-settings/session-data): local session files, indexes and synchronized copies differ; deletion paths have distinct effects.
- [OpenCode provider storage](https://opencode.ai/docs/cli/providers/): database path varies by environment and release and can contain credentials. Do not delete or edit an application database as cache.
- [Git worktree](https://git-scm.com/docs/git-worktree): normal removal protects dirty worktrees; locks and submodules matter. Clean status still does not prove ignored files or unique commits are disposable.
- Codex and Antigravity local directory names on the example device were observed, not verified as deletion contracts. Treat them as hints and consult current official product documentation and installed help at execution time. Cursor and other assistants likewise require discovery; no universal path list is claimed.

Read-only device check: the example installation contained both cache-like directories and session, project, generated artifact and worktree directories. A live container-engine inventory succeeded. No cleanup was executed. Sizes, contents and private path details are intentionally omitted.
