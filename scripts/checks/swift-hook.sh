# shellcheck shell=bash

check_swift_hooks() {
  local name folder
  is_valid_registry "$REGISTRY" || return 0
  while IFS= read -r name; do
    folder="$ATELIER_ROOT/repositories/$name"
    if ! is_valid_name "$name" || [ ! -e "$folder/.git" ] || ! has_swift_files "$folder"; then
      continue
    fi
    is_swift_hook_installed "$folder" ||
      warn "$name does not format Swift on commit; run ./scripts/swift-hook.sh --install $name"
  done < <(jq -r '.repositories[].name' "$REGISTRY")
}
