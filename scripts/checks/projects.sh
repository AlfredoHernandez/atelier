# shellcheck shell=bash

check_project() {
  local name="$1" remote="$2" path="$3" default_branch="$4" folder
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
  check_default_branch "$name" "$folder" "$default_branch"
  if [ ! -f "$folder/AGENTS.md" ]; then
    warn "$name has no AGENTS.md"
    return
  fi
  check_tickets_place "$name" "$folder/AGENTS.md"
}

check_default_branch() {
  local name="$1" folder="$2" branch="$3"
  # An empty project, or a clone that never fetched, has no branch of origin to compare with.
  [ -n "$(git -C "$folder" for-each-ref --count=1 refs/remotes/origin)" ] || return 0
  git -C "$folder" show-ref --verify --quiet "refs/remotes/origin/$branch" ||
    report "$name: origin has no branch '$branch'; fix default_branch in the registry, or run 'git fetch' in the project"
}

project_command() {
  awk -v field="- $1: " '
    /^## / { inside = ($0 == "## Project commands") }
    inside && index($0, field) == 1 { value = substr($0, length(field) + 1); sub(/[[:space:]]+$/, "", value); print value; exit }
  ' "$2"
}

check_tickets_place() {
  local name="$1" tickets
  tickets="$(project_command Tickets "$2")"
  case "$tickets" in
    '' | none | *,*[![:space:]]*) ;;
    *)
      tickets="${tickets%%,*}"
      warn "$name: 'Tickets: $tickets' does not say where new tickets go, so a supervised session asks and the others create none; write it as 'Tickets: $tickets, project ABC' or 'Tickets: $tickets, team Mobile'"
      ;;
  esac
}

check_unique_names() {
  local duplicated
  while IFS= read -r duplicated; do
    report "duplicate name in the registry: $duplicated"
  done < <(jq -r '.repositories[].name' "$REGISTRY" | sort | uniq -d)
}

check_projects() {
  local name remote path default_branch
  if [ ! -f "$REGISTRY" ]; then
    report "the registry does not exist; run ./setup.sh"
    return
  fi
  if ! is_valid_registry "$REGISTRY"; then
    report "the registry is not valid: $REGISTRY"
    return
  fi
  check_unique_names
  while IFS=$'\t' read -r name remote path default_branch; do
    check_project "$name" "$remote" "$path" "$default_branch"
  done < <(jq -r '.repositories[] | [.name, .remote, .path, .default_branch] | @tsv' "$REGISTRY")
}
