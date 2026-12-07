#!/usr/bin/env bash
# Install the skills in this repository into one or more coding agents.
#
#   scripts/install.sh                          # all skills, user scope, claude + agents folders, symlinked
#   scripts/install.sh --agent cursor --copy    # copy instead of symlink, only Cursor's folder
#   scripts/install.sh --skill handoff --skill db-egress
#   scripts/install.sh --scope project          # into the current directory's agent folders
#   scripts/install.sh --uninstall              # remove what this script installed
#   scripts/install.sh --dry-run                # show what would happen
#
# Symlinks keep the installed skills in step with `git pull`. Use --copy where a
# tool does not follow symlinks.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILLS_SRC="$REPO_ROOT/skills"

agents=()
skills=()
scope="user"
mode="link"
dry_run=0
uninstall=0
force=0

usage() { sed -n '2,12p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --agent)     agents+=("$2"); shift 2 ;;
    --skill)     skills+=("$2"); shift 2 ;;
    --scope)     scope="$2"; shift 2 ;;
    --copy)      mode="copy"; shift ;;
    --dry-run)   dry_run=1; shift ;;
    --uninstall) uninstall=1; shift ;;
    --force)     force=1; shift ;;
    -h|--help)   usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

[[ ${#agents[@]} -eq 0 ]] && agents=(claude agents)
[[ "$scope" == "user" || "$scope" == "project" ]] || { echo "--scope must be user or project" >&2; exit 2; }

# Where each agent looks for skills. Paths shift between releases, so check
# your tool's current documentation if a skill does not appear.
target_dir() {
  local agent="$1"
  if [[ "$scope" == "user" ]]; then
    case "$agent" in
      claude)   echo "$HOME/.claude/skills" ;;
      agents)   echo "$HOME/.agents/skills" ;;
      codex)    echo "$HOME/.codex/skills" ;;
      cursor)   echo "$HOME/.cursor/skills" ;;
      opencode) echo "$HOME/.config/opencode/skills" ;;
      *) return 1 ;;
    esac
  else
    case "$agent" in
      claude)   echo "$PWD/.claude/skills" ;;
      agents|codex) echo "$PWD/.agents/skills" ;;
      cursor)   echo "$PWD/.cursor/skills" ;;
      opencode) echo "$PWD/.opencode/skills" ;;
      *) return 1 ;;
    esac
  fi
}

if [[ ${#skills[@]} -eq 0 ]]; then
  for dir in "$SKILLS_SRC"/*/; do
    [[ -f "$dir/SKILL.md" ]] && skills+=("$(basename "$dir")")
  done
fi

run() { if [[ $dry_run -eq 1 ]]; then echo "[dry-run] $*"; else "$@"; fi; }

for agent in "${agents[@]}"; do
  dest_root="$(target_dir "$agent")" || { echo "unknown agent: $agent (use claude, agents, codex, cursor, opencode)" >&2; exit 2; }
  echo "== $agent -> $dest_root"
  for skill in "${skills[@]}"; do
    src="$SKILLS_SRC/$skill"
    dest="$dest_root/$skill"
    [[ -f "$src/SKILL.md" ]] || { echo "  skip $skill (not found in repo)"; continue; }

    if [[ $uninstall -eq 1 ]]; then
      if [[ -L "$dest" && "$(readlink "$dest")" == "$src" ]]; then
        run rm "$dest"; echo "  removed link $skill"
      elif [[ -f "$dest/.installed-by-skills-repo" ]]; then
        run rm -rf "$dest"; echo "  removed copy $skill"
      elif [[ -e "$dest" ]]; then
        echo "  left $skill alone (not installed by this script)"
      fi
      continue
    fi

    if [[ -e "$dest" || -L "$dest" ]]; then
      if [[ -L "$dest" && "$(readlink "$dest")" == "$src" ]]; then
        echo "  ok   $skill (already linked)"; continue
      elif [[ -f "$dest/.installed-by-skills-repo" || $force -eq 1 ]]; then
        run rm -rf "$dest"
      else
        echo "  skip $skill (exists and was not installed by this script; use --force to replace)"; continue
      fi
    fi

    run mkdir -p "$dest_root"
    if [[ "$mode" == "link" ]]; then
      run ln -s "$src" "$dest"; echo "  link $skill"
    else
      run cp -R "$src" "$dest"
      [[ $dry_run -eq 1 ]] || : > "$dest/.installed-by-skills-repo"
      echo "  copy $skill"
    fi
  done
done
