# shellcheck shell=bash
# shellcheck disable=SC2034
ATELIER_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
REGISTRY="$ATELIER_ROOT/config/repositories.local.json"

fail() {
  printf 'error: %s\n' "$*" >&2
  exit 1
}

warn() {
  printf 'aviso: %s\n' "$*" >&2
}

require_tool() {
  command -v "$1" >/dev/null 2>&1 || fail "falta la herramienta '$1'"
}

is_valid_name() {
  local pattern='^[A-Za-z0-9][A-Za-z0-9._-]*$'
  [[ $1 =~ $pattern ]]
}

is_valid_registry() {
  jq -es 'length == 1 and (.[0] | (.repositories | type) == "array"
    and all(.repositories[];
      [.name, .remote, .path, .default_branch] | all(type == "string")))' \
    "$1" >/dev/null 2>&1
}
