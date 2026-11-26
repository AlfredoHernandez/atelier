# shellcheck shell=bash

check_project() {
  local name="$1" remote="$2" path="$3" folder
  if ! is_valid_name "$name"; then
    report "invalid name in the registry: '$name'"
    return
  fi
  if [ "$path" != "repositories/$name" ]; then
    report "$name: 'path' must be repositories/$name"
    return
  fi
  folder="$ATELIER_ROOT/$path"
  if [ -L "$folder" ] || [ ! -e "$folder/.git" ]; then
    report "$name: $path is not a cloned repo"
    return
  fi
  [ "$(git -C "$folder" config --get remote.origin.url || true)" = "$remote" ] ||
    report "$name: the origin remote does not match the registry"
  [ -f "$folder/AGENTS.md" ] || warn "$name has no AGENTS.md"
}

check_unique_names() {
  local duplicated
  while IFS= read -r duplicated; do
    report "duplicate name in the registry: $duplicated"
  done < <(jq -r '.repositories[].name' "$REGISTRY" | sort | uniq -d)
}

check_projects() {
  local name remote path
  if [ ! -f "$REGISTRY" ]; then
    report "the registry does not exist; run ./setup.sh"
    return
  fi
  if ! is_valid_registry "$REGISTRY"; then
    report "the registry is not valid: $REGISTRY"
    return
  fi
  check_unique_names
  while IFS=$'\t' read -r name remote path; do
    check_project "$name" "$remote" "$path"
  done < <(jq -r '.repositories[] | [.name, .remote, .path] | @tsv' "$REGISTRY")
}
