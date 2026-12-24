# Inventory

Discovery is read-only and metadata-oriented. Resolve roots from the installed version's help, settings, environment variable names (do not print their values if sensitive), and official documentation; defaults and schemas vary. No list can cover every assistant or installation. Ask the user about missing tools and custom roots, and record anything not checked.

## Host and filesystems

Identify OS, user, host, selected mount points and free space using platform-native tools (`df` on Unix-like systems; filesystem information commands on other systems). Record start time and units. Use bounded directory listings and disk-usage tools with no symlink traversal, crossing mounts only when selected. Check allocation rather than assuming apparent file size equals disk use. Avoid scanning entire home directories or reading file contents indiscriminately. On permission errors, locked paths, offline disks or unavailable commands, record incomplete coverage and continue safely. Avoid running elevated commands by default.

## Container engine

For an installed engine, inspect the selected local context and endpoint before querying it; context selection and environment overrides can target a remote host. List contexts without publishing endpoints. If local status is uncertain, ask before querying; do not change contexts globally. Use `docker system df -v`, `docker container ls -a --size`, `docker image ls -a --digests`, `docker volume ls`, `docker network ls`, `docker buildx ls`, and per-builder `docker buildx du` where supported. Inspect candidate objects and container mounts individually. Commands and output vary by version, driver and platform; an unavailable builder or daemon is an explicit coverage gap. Do not start the daemon or containers merely to inspect them without user choice.

Record stopped as well as running containers, image tags and IDs, named and anonymous volumes, bind mounts, networks, build caches and builders, compose/project labels and references. A stopped container may contain unique writable data; an unused volume may hold the only database. Image layers and caches are shared; do not sum their listed sizes as recovered space. Container VM disk images may be sparse or reclaim later; do not manipulate the VM disk directly.

## Assistants and editors

Discover installed tools and configured data/cache/state/config roots, including OS application-support and cache locations, XDG overrides and user-selected roots. Inspect immediate directory names, timestamps and allocated sizes without exposing contents. Search for each installed assistant's local and remote stores; distinguish per-project storage, session archives, logs, generated assets, uploads, snapshots, worktrees, repositories and tool output. Treat observed names such as `cache`, `sessions`, `archived_sessions`, `projects`, `conversations`, `brain`, `snapshot`, `tool-output`, `logs` and `worktrees` only as discovery hints, never deletion rules. A directory can combine credentials, state and user work. Different releases and apps can store data in databases or synchronized services.

Check the installed product's current documentation and native list/delete/export commands. Prefer those over filesystem surgery; do not assume a path from another version, platform or assistant. If exact session-to-file mapping, active use, deletion semantics or local versus synced effects cannot be verified, keep the item. Deleting a local file may leave indexes or remote copies; deleting through an app may also affect synchronized copies. Avoid raw database queries for secrets and never alter database records manually.

For Git worktrees use `git worktree list --porcelain` and inspect status, untracked and ignored files, branches, submodules, locks, ongoing work and unique commits. Clean status alone does not prove no valuable ignored files or unpushed commits exist. Preserve main and active worktrees; use the supported worktree removal command only for explicitly selected, verified safe worktrees, without force.
