# shellcheck shell=bash

check_replacement() {
  if ! is_known_role "$1"; then
    warn "config/roles.local.json: unknown role '$1'"
    return
  fi
  warn_if_missing "$1" "$2"
}

check_roles() {
  local role replacement
  if ! is_valid_role_catalog; then
    report "config/roles.json is missing or not valid"
    return
  fi
  if [ ! -e "$ROLES_FILE" ] && [ ! -L "$ROLES_FILE" ]; then
    return
  fi
  if ! is_valid_roles_file; then
    report "config/roles.local.json is not valid"
    return
  fi
  while IFS=$'\t' read -r role replacement; do
    check_replacement "$role" "$replacement"
  done < <(jq -r '.roles | to_entries[] | [.key, .value] | @tsv' "$ROLES_FILE")
}
