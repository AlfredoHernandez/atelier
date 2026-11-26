# shellcheck shell=bash

check_agent() {
  local file="$1" label name role
  label="agents/$(basename "$file")"
  name="$(basename "$file" .md)"
  role="${name#atelier-}"
  if [ "$name" != "$(default_for "$role")" ] || ! is_known_role "$role"; then
    report "$label: the file name must be atelier-<role>, with a role from config/roles.json"
  fi
  [ "$(frontmatter_value "$file" name)" = "$name" ] ||
    report "$label: 'name' must match the file name"
  [ -n "$(frontmatter_value "$file" description)" ] ||
    report "$label: 'description' is missing"
  [ "$(frontmatter_value "$file" memory)" != "user" ] ||
    report "$label: 'memory: user' keeps notes in the home folder; use 'local' or remove it"
}

check_agents() {
  local entry
  for entry in "$ATELIER_ROOT"/agents/*; do
    [ -e "$entry" ] || [ -L "$entry" ] || continue
    if [ -f "$entry" ] && [ "${entry%.md}" != "$entry" ]; then
      check_agent "$entry"
    else
      report "agents/$(basename "$entry"): only agent files (*.md) belong here"
    fi
  done
}
