# shellcheck shell=bash

# Also true for the user's own pre-commit hook when it calls Atelier's script.
does_commit_format() {
  local hook
  hook="$(swift_hook_path "$1")"
  [ -f "$hook" ] && [ -x "$hook" ] && grep -qF "$SWIFT_FORMATTER" "$hook"
}

check_swift_hooks() {
  local name folder
  is_valid_registry "$REGISTRY" || return 0
  while IFS= read -r name; do
    folder="$ATELIER_ROOT/repositories/$name"
    if ! is_valid_name "$name" || [ ! -e "$folder/.git" ] || ! has_swift_files "$folder"; then
      continue
    fi
    does_commit_format "$folder" ||
      warn "$name does not format Swift on commit; run ./scripts/swift-hook.sh --install $name"
  done < <(jq -r '.repositories[].name' "$REGISTRY")
}
