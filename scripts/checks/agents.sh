# shellcheck shell=bash

check_agent() {
  local file="$1" label name
  label="agents/$(basename "$file")"
  name="$(basename "$file" .md)"
  ! is_valid_role_catalog || is_known_role "$name" ||
    report "$label: the file name must be a role from config/roles.json"
  [ "$(frontmatter_value "$file" name)" = "$name" ] ||
    report "$label: 'name' must match the file name"
  [ -n "$(frontmatter_value "$file" description)" ] ||
    report "$label: 'description' is missing"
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
