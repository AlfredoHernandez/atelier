#!/usr/bin/env bash
set -euo pipefail
unset CDPATH

# Old `atelier` links still point here, so find its real folder.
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
  claude-desktop) echo "This opener works only on macOS" ;;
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

desktop_link() {
  local folder
  folder="$(jq -rn --arg folder "$ATELIER_ROOT" '$folder | @uri')"
  echo "claude://code/new?folder=$folder"
}

# `claude --desktop` did not open a session in this folder, so use the app's link.
open_desktop_app() {
  require_opener claude-desktop open
  require_tool jq
  open "$(desktop_link)" || fail "could not open the Claude desktop app. Check that it is installed"
}

# Outside macOS, `open` can be another tool.
can_open_mac_apps() {
  [ "$(uname -s 2>/dev/null)" = Darwin ] && command -v open >/dev/null 2>&1
}

# The Cursor app can be installed without its shell command.
open_cursor() {
  if ! command -v cursor >/dev/null 2>&1 && can_open_mac_apps; then
    open -a Cursor "$ATELIER_ROOT" ||
      fail "missing tool 'cursor' and could not open the Cursor app. $(install_hint cursor)"
  else
    launch cursor cursor "$ATELIER_ROOT"
  fi
}

open_atelier() {
  case "$1" in
  claude-desktop) open_desktop_app ;;
  cursor) open_cursor ;;
  *)
    cd "$ATELIER_ROOT"
    launch "$1" "$1"
    ;;
  esac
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
