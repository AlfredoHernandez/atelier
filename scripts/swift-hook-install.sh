# shellcheck shell=bash

SWIFT_FORMATTER="$ATELIER_ROOT/scripts/swift-format-staged.sh"

shell_quoted() {
  local quoted="'\\''"
  printf "'%s'" "${1//\'/$quoted}"
}

# A small script, not a link: if Atelier moves, the commit fails instead of skipping the format.
swift_hook_content() {
  echo '#!/bin/sh'
  echo '# Installed by Atelier: formats the Swift files of each commit.'
  echo "exec $(shell_quoted "$SWIFT_FORMATTER")"
}

swift_hook_path() {
  echo "$(git -C "$1" rev-parse --path-format=absolute --git-path hooks)/pre-commit"
}

has_swift_files() {
  [ -n "$(git -C "$1" ls-files -- '*.swift')" ]
}

is_swift_hook_installed() {
  local hook
  hook="$(swift_hook_path "$1")"
  [ -f "$hook" ] && [ ! -L "$hook" ] && [ -x "$hook" ] && [ "$(cat "$hook")" = "$(swift_hook_content)" ]
}

install_swift_hook() {
  local hook
  # That folder can be shared by every repo on the machine.
  [ -z "$(git -C "$1" config --get core.hooksPath || true)" ] ||
    fail "this repo sets core.hooksPath; not writing there. Call $SWIFT_FORMATTER from its pre-commit hook"
  ! is_swift_hook_installed "$1" || return 0
  hook="$(swift_hook_path "$1")"
  if [ -e "$hook" ] || [ -L "$hook" ]; then
    fail "this repo already has a pre-commit hook; not replacing it. To format, call $SWIFT_FORMATTER from it"
  fi
  mkdir -p "$(dirname "$hook")"
  swift_hook_content >"$hook"
  chmod +x "$hook"
  echo "Swift format hook installed: $hook"
}

uninstall_swift_hook() {
  local hook
  hook="$(swift_hook_path "$1")"
  if is_swift_hook_installed "$1"; then
    rm "$hook"
    echo "Swift format hook removed: $hook"
  elif [ -e "$hook" ] || [ -L "$hook" ]; then
    warn "$hook is not the Atelier hook; not removing it"
  fi
}
