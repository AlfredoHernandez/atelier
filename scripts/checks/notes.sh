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

MAX_MEMORY_LINES=80

check_memory_length() {
  local note="$1" name="$2" lines
  [ "$(basename "$note")" = MEMORY.md ] || return 0
  lines="$(awk 'END { print NR }' "$note")"
  [ "$lines" -le "$MAX_MEMORY_LINES" ] ||
    warn "$name has $lines lines: keep it to $MAX_MEMORY_LINES or fewer"
}

is_calendar_date() {
  [[ $1 =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || return 1
  local year=$((10#${1:0:4})) month=$((10#${1:5:2})) day=$((10#${1:8:2}))
  local days=(0 31 28 31 30 31 30 31 31 30 31 30 31)
  if ((year % 4 == 0 && (year % 100 != 0 || year % 400 == 0))); then days[2]=29; fi
  ((year >= 1 && month >= 1 && month <= 12 && day >= 1 && day <= days[month]))
}

check_note_expiry() {
  local note="$1" name="$2" today="$3" expires
  expires="$(frontmatter_value "$note" expires)"
  [ -n "$expires" ] || return 0
  if ! is_calendar_date "$expires"; then
    warn "$name: cannot read its expires date '$expires'"
  elif [[ $expires < $today ]]; then
    warn "$name expired on $expires: delete it"
  fi
}

check_notes() {
  local note name source today
  { [ -d "$ATELIER_ROOT/memories/knowledge" ] && [ -f "$REGISTRY" ] && is_valid_registry "$REGISTRY"; } || return 0
  today="$(date +%F)"
  while IFS= read -r note; do
    name="${note#"$ATELIER_ROOT"/}"
    check_memory_length "$note" "$name"
    check_note_expiry "$note" "$name" "$today"
    while IFS= read -r source; do
      check_note_source "$name" "$source"
    done < <(note_sources "$note")
  done < <(find "$ATELIER_ROOT/memories/knowledge" -name '*.md' -type f | sort)
}
