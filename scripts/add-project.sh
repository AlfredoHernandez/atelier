#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"

usage() {
  echo "Uso: add-project.sh <remote> [--name <nombre>]" >&2
  exit 2
}

parse_arguments() {
  remote=""
  name=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --name)
        [ $# -ge 2 ] || usage
        name="$2"
        shift 2
        ;;
      -*) usage ;;
      *)
        [ -z "$remote" ] || usage
        remote="$1"
        shift
        ;;
    esac
  done
  [ -n "$remote" ] || usage
  # git guarda como origin la ruta que recibe; una relativa solo vale desde esta carpeta.
  if [ -d "$remote" ]; then
    remote="$(cd "$remote" && pwd -P)"
  fi
  if [ -z "$name" ]; then
    name="$(basename "${remote##*:}" .git)"
  fi
}

check_can_add() {
  is_valid_name "$name" || fail "nombre no válido: '$name'"
  [ -f "$REGISTRY" ] || fail "no existe el registro; ejecuta ./setup.sh"
  is_valid_registry "$REGISTRY" || fail "el registro no es válido: $REGISTRY"
  if jq -e --arg name "$name" --arg remote "$remote" \
    'any(.repositories[]; .name == $name or .remote == $remote)' "$REGISTRY" >/dev/null; then
    fail "ya hay un proyecto con ese nombre o ese remote en el registro"
  fi
  if [ -e "$destination" ] || [ -L "$destination" ]; then
    fail "ya existe $destination; no se sobrescribe"
  fi
}

default_branch_of() {
  local ref
  if ref="$(git -C "$1" symbolic-ref --quiet --short refs/remotes/origin/HEAD)"; then
    echo "${ref#origin/}"
  else
    git -C "$1" symbolic-ref --short HEAD
  fi
}

register() {
  local updated
  updated="$(mktemp "$REGISTRY.XXXXXX")"
  jq --arg name "$name" --arg remote "$remote" --arg path "repositories/$name" --arg branch "$1" \
    '.repositories += [{name: $name, remote: $remote, path: $path, default_branch: $branch}]' \
    "$REGISTRY" >"$updated"
  mv "$updated" "$REGISTRY"
}

require_tool git
require_tool jq
parse_arguments "$@"
destination="$ATELIER_ROOT/repositories/$name"
check_can_add

mkdir -p "$ATELIER_ROOT/repositories"
git clone --quiet -- "$remote" "$destination" || fail "no se pudo clonar '$remote'"
register "$(default_branch_of "$destination")"

echo "Proyecto '$name' clonado y registrado en repositories/$name"
if [ ! -f "$destination/AGENTS.md" ]; then
  warn "el proyecto no tiene AGENTS.md; créalo antes de editar código"
fi
