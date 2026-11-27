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
  # Without a valid .git of its own, git would act on the Atelier repo.
  [ "$(git -C "$ATELIER_ROOT/$path" rev-parse --show-toplevel 2>/dev/null)" = "$ATELIER_ROOT/$path" ] ||
    fail "$path is not a cloned repo"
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
