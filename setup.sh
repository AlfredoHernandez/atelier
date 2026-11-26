#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/scripts/lib.sh"

create_local_folders() {
  mkdir -p "$ATELIER_ROOT/repositories" "$ATELIER_ROOT/memories/knowledge"
}

create_registry() {
  if [ -e "$REGISTRY" ] || [ -L "$REGISTRY" ]; then
    echo "El registro ya existe; no se cambia"
    return
  fi
  cp "$ATELIER_ROOT/config/repositories.template.json" "$REGISTRY"
  echo "Registro creado: config/repositories.local.json"
}

create_link() {
  local link="$ATELIER_ROOT/$1" target="$2"
  if link_points_to "$link" "$target"; then
    return
  fi
  if [ -e "$link" ] || [ -L "$link" ]; then
    warn "$1 ya existe y no es el enlace esperado; no se sobrescribe"
    return
  fi
  mkdir -p "$(dirname "$link")"
  ln -s "$target" "$link"
  echo "Enlace creado: $1"
}

require_tool git
require_tool jq
require_tool python3
create_local_folders
create_registry
while read -r link target; do
  create_link "$link" "$target"
done < <(expected_links)

echo "Listo. Revisa el workspace con ./scripts/doctor.sh"
