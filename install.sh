#!/usr/bin/env bash
# Install shared agent skills into supported tools via symlinks / manifests.
# Usage:
#   ./install.sh [--force] [--dry-run]
#   --force     back up conflicting paths under ~/.agent-skills-backup/<ts>/ and replace
#   --dry-run   print actions without changing anything
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_DIR="$REPO_DIR/skills"
DRY_RUN=0
FORCE=0

for arg in "$@"; do
  case "$arg" in
    --force) FORCE=1 ;;
    --dry-run) DRY_RUN=1 ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) echo "unknown argument: $arg" >&2; exit 2 ;;
  esac
done

BACKUP_ROOT="$HOME/.agent-skills-backup/$(date +%Y%m%d-%H%M%S)"
say() { printf '%s\n' "$*"; }
run() {
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] %s\n' "$*"
  else
    "$@"
  fi
}

backup_path() {
  local target="$1"
  local rel="${target#"$HOME"/}"
  local dest="$BACKUP_ROOT/$rel"
  say "  backup: $target -> $dest"
  run mkdir -p "$(dirname "$dest")"
  run mv "$target" "$dest"
}

# Ensure target is a symlink to source. Back up conflicts when --force.
link_path() {
  local target="$1" source="$2"
  if [[ -L "$target" ]]; then
    local current
    current="$(readlink "$target")"
    if [[ "$current" == "$source" ]]; then
      say "  ok: $target -> $source"
      return 0
    fi
  fi
  if [[ -e "$target" || -L "$target" ]]; then
    if [[ "$FORCE" -ne 1 ]]; then
      say "  skip (exists, use --force): $target"
      return 0
    fi
    backup_path "$target"
  fi
  say "  link: $target -> $source"
  run mkdir -p "$(dirname "$target")"
  run ln -s "$source" "$target"
}

# Move a stale copy out of the way so it cannot shadow the shared skill.
remove_stale_copy() {
  local path="$1"
  [[ -e "$path" || -L "$path" ]] || return 0
  if [[ -L "$path" ]]; then
    local current
    current="$(readlink "$path")"
    if [[ "$current" == "$SKILLS_DIR/"* ]]; then
      return 0
    fi
  fi
  if [[ "$FORCE" -ne 1 ]]; then
    say "  stale copy not removed (use --force): $path"
    return 0
  fi
  backup_path "$path"
}

say "repo: $REPO_DIR"
say "backup root: $BACKUP_ROOT"
if [[ "$DRY_RUN" -eq 1 ]]; then say "(dry run)"; fi

SKILL_NAMES=()
while IFS= read -r dir; do
  SKILL_NAMES+=("$(basename "$dir")")
done < <(find "$SKILLS_DIR" -mindepth 1 -maxdepth 1 -type d | sort)
if [[ "${#SKILL_NAMES[@]}" -eq 0 ]]; then
  echo "no skills found under $SKILLS_DIR" >&2
  exit 1
fi

# 1) ~/.agents/skills: auto-loaded by OpenCode and Claude Code-compatible tools.
say "[agents] ~/.agents/skills"
for name in "${SKILL_NAMES[@]}"; do
  link_path "$HOME/.agents/skills/$name" "$SKILLS_DIR/$name"
done

# 2) OpenCode global directory:
#    - remove old copies under ~/.config/opencode/skills/<name> to avoid duplicate names
#      (OpenCode auto-loads ~/.agents/skills, linked above)
#    - symlink slash commands
say "[opencode] commands + dedupe ~/.config/opencode/skills"
for name in "${SKILL_NAMES[@]}"; do
  remove_stale_copy "$HOME/.config/opencode/skills/$name"
done
if [[ -d "$REPO_DIR/adapters/opencode/commands" ]]; then
  for cmd in "$REPO_DIR"/adapters/opencode/commands/*.md; do
    [[ -e "$cmd" ]] || continue
    link_path "$HOME/.config/opencode/commands/$(basename "$cmd")" "$cmd"
  done
fi

# 3) Cursor: ~/.cursor/skills/<name> symlink.
if [[ -d "$HOME/.cursor" ]]; then
  say "[cursor] ~/.cursor/skills"
  for name in "${SKILL_NAMES[@]}"; do
    link_path "$HOME/.cursor/skills/$name" "$SKILLS_DIR/$name"
  done
fi

# 4) Claude Code: symlink if ~/.claude exists (points at ~/.agents/skills).
if [[ -d "$HOME/.claude" ]]; then
  say "[claude] ~/.claude/skills"
  for name in "${SKILL_NAMES[@]}"; do
    link_path "$HOME/.claude/skills/$name" "$HOME/.agents/skills/$name"
  done
fi

# 5) Antigravity: global skills.json manifest + plugin wrapper + remove stale copies.
if [[ -d "$HOME/.gemini" ]]; then
  say "[antigravity] skills.json + plugin wrapper"
  for name in "${SKILL_NAMES[@]}"; do
    remove_stale_copy "$HOME/.gemini/config/skills/$name"
  done
  if [[ "$DRY_RUN" -eq 1 ]]; then
    say "  [dry-run] ensure $HOME/.gemini/config/skills.json contains entry: $SKILLS_DIR"
  else
    mkdir -p "$HOME/.gemini/config"
    python3 - "$HOME/.gemini/config/skills.json" "$SKILLS_DIR" <<'PY'
import json, os, sys
path, skills = sys.argv[1], os.path.realpath(sys.argv[2])
data = {}
if os.path.exists(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
if not isinstance(data, dict):
    raise SystemExit(f"{path} is not a JSON object")
entries = data.setdefault("entries", [])
if not isinstance(entries, list):
    raise SystemExit(f"{path}: entries must be an array")
def resolve(p):
    return os.path.realpath(os.path.expanduser(p))
if not any(isinstance(e, dict) and resolve(e.get("path", "")) == skills for e in entries):
    entries.append({"path": skills})
with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
    f.write("\n")
PY
  fi
  PLUGIN_SRC="$REPO_DIR/adapters/antigravity/plugins/phased-delivery"
  PLUGIN_DST="$HOME/.gemini/config/plugins/phased-delivery"
  if [[ -d "$PLUGIN_SRC" ]]; then
    if [[ -e "$PLUGIN_DST" || -L "$PLUGIN_DST" ]]; then
      if [[ "$FORCE" -ne 1 ]]; then
        say "  skip plugin wrapper (exists, use --force): $PLUGIN_DST"
      else
        backup_path "$PLUGIN_DST"
        say "  copy plugin wrapper: $PLUGIN_SRC -> $PLUGIN_DST"
        run mkdir -p "$(dirname "$PLUGIN_DST")"
        run cp -R "$PLUGIN_SRC" "$PLUGIN_DST"
      fi
    else
      say "  copy plugin wrapper: $PLUGIN_SRC -> $PLUGIN_DST"
      run mkdir -p "$(dirname "$PLUGIN_DST")"
      run cp -R "$PLUGIN_SRC" "$PLUGIN_DST"
    fi
  fi
fi

say "done. Re-open a new agent session for skill discovery changes to take effect."
