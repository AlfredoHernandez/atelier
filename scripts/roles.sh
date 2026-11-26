# shellcheck shell=bash

ROLES_CATALOG="$ATELIER_ROOT/config/roles.json"
ROLES_FILE="$ATELIER_ROOT/config/roles.local.json"
REPLACEMENT_PATTERN='^[A-Za-z0-9][A-Za-z0-9._-]*(:[A-Za-z0-9][A-Za-z0-9._-]*)?$'

is_valid_role_catalog() {
  jq -es 'length == 1 and (.[0].roles | type == "array" and length > 0
    and all(.[]; type == "string" and test("\\A[a-z0-9][a-z0-9-]*\\z"))
    and (unique | length) == length)' "$ROLES_CATALOG" >/dev/null 2>&1
}

is_valid_roles_file() {
  jq -es --arg pattern "$REPLACEMENT_PATTERN" 'length == 1 and (.[0].roles | type == "object"
    and all(.[]; type == "string" and test($pattern) and (contains("\n") | not)))' \
    "$ROLES_FILE" >/dev/null 2>&1
}

known_roles() {
  jq -r '.roles[]' "$ROLES_CATALOG"
}

is_known_role() {
  known_roles | grep -qxF -- "$1"
}

default_for() {
  echo "atelier-$1"
}

name_or() {
  local name
  name="$(frontmatter_value "$1" name)"
  echo "${name:-$2}"
}

agent_exists() {
  local folder file
  for folder in "$ATELIER_ROOT/agents" "$HOME/.claude/agents" "$HOME/.cursor/agents"; do
    [ -d "$folder" ] || continue
    while IFS= read -r file; do
      [ "$(head -n 1 "$file" | tr -d '\r')" = "---" ] || continue
      [ "$(name_or "$file" "$(basename "$file" .md)")" = "$1" ] && return 0
    done < <(find -L "$folder" -type f -name '*.md' 2>/dev/null)
  done
  return 1
}

skill_exists() {
  local folder file
  for folder in "$ATELIER_ROOT/skills" "$HOME/.claude/skills" "$HOME/.cursor/skills" \
    "$HOME/.agents/skills" "$HOME/.codex/skills"; do
    for file in "$folder"/*/SKILL.md; do
      [ -f "$file" ] || continue
      [ "$(name_or "$file" "$(basename "$(dirname "$file")")")" = "$1" ] && return 0
    done
  done
  return 1
}

warn_if_missing() {
  local role="$1" replacement="$2"
  [ "$replacement" = "$(default_for "$role")" ] && return
  agent_exists "$replacement" || skill_exists "$replacement" ||
    warn "role $role: cannot find an agent or skill named '$replacement'"
}
