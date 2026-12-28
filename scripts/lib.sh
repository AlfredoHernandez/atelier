# shellcheck shell=bash
# shellcheck disable=SC2034
# With CDPATH, cd can enter a folder of the same name somewhere else, and it prints the path.
unset CDPATH
ATELIER_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
REGISTRY="$ATELIER_ROOT/config/repositories.local.json"

fail() {
  printf 'error: %s\n' "$*" >&2
  exit 1
}

warn() {
  printf 'warning: %s\n' "$*" >&2
}

require_tool() {
  command -v "$1" >/dev/null 2>&1 || fail "missing tool '$1'"
}

is_valid_name() {
  local pattern='^[A-Za-z0-9][A-Za-z0-9._-]*$'
  [[ $1 =~ $pattern ]]
}

frontmatter() {
  awk '{ sub(/\r$/, "") } NR == 1 { if ($0 != "---") exit; next } /^---$/ { exit } { print }' "$1"
}

frontmatter_value() {
  frontmatter "$1" | sed -n "s/^$2:[[:space:]]*//p" | tr -d "\"'" | sed 's/[[:space:]]*$//'
}

is_valid_registry() {
  jq -es 'length == 1 and (.[0] | (.repositories | type) == "array"
    and all(.repositories[];
      [.name, .remote, .path, .default_branch] | all(type == "string" and . != "")))' \
    "$1" >/dev/null 2>&1
}

expected_links() {
  local rule file
  echo ".claude/agents ../agents"
  echo ".cursor/agents ../agents"
  echo ".claude/skills ../skills"
  echo ".cursor/skills ../skills"
  for rule in "$ATELIER_ROOT"/rules/*.md; do
    [ -f "$rule" ] || continue
    file="$(basename "$rule")"
    echo ".claude/rules/$file ../../rules/$file"
    echo ".cursor/rules/${file%.md}.mdc ../../rules/$file"
  done
}

link_points_to() {
  [ -L "$1" ] && [ "$(readlink "$1")" = "$2" ]
}
