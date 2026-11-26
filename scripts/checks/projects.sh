# shellcheck shell=bash

check_project() {
  local name="$1" remote="$2" path="$3" folder
  if ! is_valid_name "$name"; then
    report "nombre no válido en el registro: '$name'"
    return
  fi
  if [ "$path" != "repositories/$name" ]; then
    report "$name: 'path' debe ser repositories/$name"
    return
  fi
  folder="$ATELIER_ROOT/$path"
  if [ -L "$folder" ] || [ ! -e "$folder/.git" ]; then
    report "$name: $path no es un repo clonado"
    return
  fi
  [ "$(git -C "$folder" config --get remote.origin.url || true)" = "$remote" ] ||
    report "$name: el remote origin no coincide con el registro"
  [ -f "$folder/AGENTS.md" ] || warn "$name no tiene AGENTS.md"
}

check_unique_names() {
  local duplicated
  while IFS= read -r duplicated; do
    report "nombre repetido en el registro: $duplicated"
  done < <(jq -r '.repositories[].name' "$REGISTRY" | sort | uniq -d)
}

check_projects() {
  local name remote path
  if [ ! -f "$REGISTRY" ]; then
    report "no existe el registro; ejecuta ./setup.sh"
    return
  fi
  if ! is_valid_registry "$REGISTRY"; then
    report "el registro no es válido: $REGISTRY"
    return
  fi
  check_unique_names
  while IFS=$'\t' read -r name remote path; do
    check_project "$name" "$remote" "$path"
  done < <(jq -r '.repositories[] | [.name, .remote, .path] | @tsv' "$REGISTRY")
}
