#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"
# shellcheck source=scripts/swift-hook-install.sh
. "$(dirname "$0")/swift-hook-install.sh"

usage="usage: swift-hook.sh --install|--uninstall <project>"

project_folder() {
  local path
  is_valid_registry "$REGISTRY" || fail "the registry is missing or not valid; run ./scripts/doctor.sh"
  path="$(jq -r --arg name "$1" '.repositories[] | select(.name == $name) | .path' "$REGISTRY")"
  [ -n "$path" ] && is_valid_name "$1" && [ "$path" = "repositories/$1" ] ||
    fail "'$1' is not in the registry"
  # Without its own .git, git would act on the Atelier repo.
  [ -e "$ATELIER_ROOT/$path/.git" ] || fail "$path is not a cloned repo"
  echo "$ATELIER_ROOT/$path"
}

require_tool git
require_tool jq
[ "$#" -eq 2 ] || fail "$usage"
case "$1" in
--install) action=install_swift_hook ;;
--uninstall) action=uninstall_swift_hook ;;
*) fail "$usage" ;;
esac
folder="$(project_folder "$2")"
"$action" "$folder"
