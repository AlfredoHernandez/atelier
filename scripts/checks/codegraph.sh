# shellcheck shell=bash

join_names() {
  local joined="" name
  for name in "$@"; do
    joined="${joined:+$joined, }$name"
  done
  echo "$joined"
}

check_codegraph() {
  local name indexed=() missing=()
  if ! command -v codegraph >/dev/null 2>&1; then
    echo "CodeGraph: not installed (optional)"
    return
  fi
  { [ -f "$REGISTRY" ] && is_valid_registry "$REGISTRY"; } || return 0
  while IFS= read -r name; do
    is_valid_name "$name" && [ -d "$ATELIER_ROOT/repositories/$name/.git" ] || continue
    if [ -d "$ATELIER_ROOT/repositories/$name/.codegraph" ]; then
      indexed+=("$name")
    else
      missing+=("$name")
    fi
  done < <(jq -r '.repositories[].name' "$REGISTRY")
  [ "${#indexed[@]}" -eq 0 ] || echo "CodeGraph: indexed: $(join_names "${indexed[@]}")"
  [ "${#missing[@]}" -eq 0 ] ||
    echo "CodeGraph: not indexed: $(join_names "${missing[@]}"); to index one: codegraph init repositories/<name>"
}
