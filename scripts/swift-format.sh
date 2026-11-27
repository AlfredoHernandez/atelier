#!/usr/bin/env bash
# Formats the given Swift files as the commit hook does. Run it from the root of the project.
set -euo pipefail
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"
# shellcheck source=scripts/swift-format-settings.sh
. "$(dirname "$0")/swift-format-settings.sh"

[ "$#" -gt 0 ] || fail "usage: swift-format.sh <file.swift>..."
require_tool git
[ "$(git rev-parse --show-toplevel)" = "$(pwd -P)" ] || fail "run it from the root of the repo"
files=()
for file in "$@"; do
  case "$file" in
  *.swift) ;;
  *) fail "not a Swift file: $file" ;;
  esac
  [ -f "$file" ] && [ ! -L "$file" ] || fail "not a regular file: $file"
  case "$file" in
  /*) files+=("$file") ;;
  *) files+=("./$file") ;;
  esac
done
require_swiftformat

temporary="$(mktemp -d)"
trap 'rm -rf -- "$temporary"' EXIT
choose_options "$temporary"
run_swiftformat "${files[@]}" || fail "SwiftFormat failed. Check whether it changed any file"
