#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"
# shellcheck source=scripts/roles.sh
. "$(dirname "$0")/roles.sh"

current_choice() {
  local chosen=""
  if [ -f "$ROLES_FILE" ]; then
    chosen="$(jq -r --arg role "$1" '.roles[$role] // empty' "$ROLES_FILE")"
  fi
  echo "${chosen:-$(default_for "$1")}"
}

ask_replacement() {
  local role="$1" current="$2" answer
  while true; do
    printf '%s [%s]: ' "$role" "$current"
    IFS= read -r answer <&3 || fail "no answer for $role; the roles were not changed"
    answer="${answer:-$current}"
    if [[ $answer =~ $REPLACEMENT_PATTERN ]]; then
      REPLY="$answer"
      return
    fi
    warn "'$answer' is not a valid name; type the name of an agent or a skill"
  done
}

with_choice() {
  local roles="$1" role="$2" replacement="$3"
  if [ "$replacement" = "$(default_for "$role")" ]; then
    jq --arg role "$role" 'del(.roles[$role])' <<<"$roles"
  else
    jq --arg role "$role" --arg replacement "$replacement" '.roles[$role] = $replacement' <<<"$roles"
  fi
}

save_roles() {
  local temporary
  temporary="$(mktemp "$ROLES_FILE.XXXXXX")"
  chmod 644 "$temporary"
  printf '%s\n' "$1" >"$temporary"
  mv "$temporary" "$ROLES_FILE"
  echo "Roles saved: config/roles.local.json"
}

check_can_choose() {
  is_valid_role_catalog || fail "config/roles.json is missing or not valid"
  [ ! -L "$ROLES_FILE" ] || fail "config/roles.local.json is a link; edit the file it points to"
  [ ! -e "$ROLES_FILE" ] || is_valid_roles_file ||
    fail "config/roles.local.json is not valid; fix it or delete it first"
}

main() {
  local original='{"roles": {}}' chosen role
  check_can_choose
  [ ! -f "$ROLES_FILE" ] || original="$(cat "$ROLES_FILE")"
  chosen="$(jq . <<<"$original")"
  echo "Press Enter to keep the name in brackets, or type another agent or skill."
  for role in $(known_roles); do
    ask_replacement "$role" "$(current_choice "$role")"
    chosen="$(with_choice "$chosen" "$role" "$REPLY")"
    warn_if_missing "$role" "$REPLY"
  done
  if [ "$chosen" != "$(jq . <<<"$original")" ]; then
    save_roles "$chosen"
  fi
}

require_tool jq
main 3<&0
