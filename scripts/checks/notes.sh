# shellcheck shell=bash

note_sources() {
  frontmatter "$1" | awk '/^sources:[[:space:]]*$/ { inside = 1; next }
    inside && /^[[:space:]]*(#.*)?$/ { next }
    inside && sub(/^[[:space:]]*-[[:space:]]+/, "") { print; next }
    { inside = 0 }'
}

default_branch_of() {
  jq -r --arg name "$1" '.repositories[] | select(.name == $name) | .default_branch' "$REGISTRY"
}

is_commit_id() {
  [[ $1 =~ ^[0-9a-f]{7,40}$ ]]
}

path_is_in_commit() {
  [ -n "$(git -C "$1" --literal-pathspecs ls-tree "$2" -- "$3" 2>/dev/null)" ]
}

can_check_source() {
  local folder="$1" branch="$2" commit="$3" path="$4"
  [ -n "$path" ] && [ -n "$branch" ] && [ -e "$folder/.git" ] &&
    is_commit_id "$commit" && path_is_in_commit "$folder" "$commit" "$path"
}

check_note_source() {
  local note="$1" source="$2" project commit path branch folder status=0
  read -r project commit path <<<"$source"
  branch="$(default_branch_of "$project")"
  folder="$ATELIER_ROOT/repositories/$project"
  if ! can_check_source "$folder" "$branch" "$commit" "$path"; then
    warn "$note: cannot check the source '$source'"
    return
  fi
  git -C "$folder" --literal-pathspecs diff --quiet "$commit" "origin/$branch" -- "$path" 2>/dev/null || status=$?
  case "$status" in
    0) ;;
    1) warn "$note may be out of date: $path changed in $project since $commit" ;;
    *) warn "$note: cannot check the source '$source'" ;;
  esac
}

check_notes() {
  local note source
  { [ -d "$ATELIER_ROOT/memories/knowledge" ] && [ -f "$REGISTRY" ] && is_valid_registry "$REGISTRY"; } || return 0
  while IFS= read -r note; do
    while IFS= read -r source; do
      check_note_source "${note#"$ATELIER_ROOT"/}" "$source"
    done < <(note_sources "$note")
  done < <(find "$ATELIER_ROOT/memories/knowledge" -name '*.md' -type f | sort)
}
