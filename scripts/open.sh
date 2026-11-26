#!/usr/bin/env bash
set -euo pipefail

# This script also runs as the `atelier` link, so find its real folder.
script="$0"
while [ -L "$script" ]; do
  target="$(readlink "$script")"
  case "$target" in
  /*) script="$target" ;;
  *) script="$(dirname "$script")/$target" ;;
  esac
done
scripts="$(cd "$(dirname "$script")" && pwd -P)"
# shellcheck source=scripts/lib.sh
. "$scripts/lib.sh"
# shellcheck source=scripts/favorite.sh
. "$scripts/favorite.sh"

usage="usage: atelier [${OPENERS// /|}]"

install_hint() {
  case "$1" in
  claude) echo "Install Claude Code" ;;
  claude-desktop) echo "Install Claude Code 2.1.285 or later" ;;
  cursor) echo "Install the Cursor app, then run \"Shell Command: Install 'cursor' command\" from its command palette" ;;
  cursor-agent) echo "Install the Cursor CLI" ;;
  esac
}

require_opener() {
  command -v "$2" >/dev/null 2>&1 || fail "missing tool '$2'. $(install_hint "$1")"
}

launch() {
  local opener="$1"
  shift
  require_opener "$opener" "$1"
  exec "$@"
}

open_atelier() {
  if [ "$1" = cursor ]; then
    launch "$1" cursor "$ATELIER_ROOT"
  fi
  cd "$ATELIER_ROOT"
  if [ "$1" = claude-desktop ]; then
    launch "$1" claude --desktop
  fi
  launch "$1" "$1"
}

if [ "$#" -eq 0 ]; then
  has_favorite || fail "no favorite yet. Choose one with ./setup.sh --favorite in $ATELIER_ROOT, or run: $usage"
  require_tool jq
  name="$(favorite)" ||
    fail "config/open.local.json is not valid. Choose again with ./setup.sh --favorite in $ATELIER_ROOT"
  open_atelier "$name"
elif [ "$#" -eq 1 ] && is_opener "$1"; then
  open_atelier "$1"
elif [ "$*" = "-h" ] || [ "$*" = "--help" ]; then
  echo "$usage"
else
  fail "$usage"
fi
