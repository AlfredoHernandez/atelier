#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/scripts/lib.sh"
# shellcheck source=scripts/hooks-config.sh
. "$(dirname "$0")/scripts/hooks-config.sh"
# shellcheck source=scripts/install-agents.sh
. "$(dirname "$0")/scripts/install-agents.sh"
# shellcheck source=scripts/favorite.sh
. "$(dirname "$0")/scripts/favorite.sh"
# shellcheck source=scripts/install-command.sh
. "$(dirname "$0")/scripts/install-command.sh"

create_local_folders() {
  mkdir -p "$ATELIER_ROOT/repositories" "$ATELIER_ROOT/memories/knowledge"
}

create_registry() {
  if [ -e "$REGISTRY" ] || [ -L "$REGISTRY" ]; then
    echo "The registry already exists; leaving it unchanged"
    return
  fi
  cp "$ATELIER_ROOT/config/repositories.template.json" "$REGISTRY"
  echo "Registry created: config/repositories.local.json"
}

create_link() {
  local link="$ATELIER_ROOT/$1" target="$2"
  if link_points_to "$link" "$target"; then
    return
  fi
  if [ -e "$link" ] || [ -L "$link" ]; then
    warn "$1 already exists and is not the expected link; not overwriting it"
    return
  fi
  mkdir -p "$(dirname "$link")"
  ln -s "$target" "$link"
  echo "Link created: $1"
}

install_hooks() {
  local file="$ATELIER_ROOT/$1" template="$2"
  if [ -e "$file" ] || [ -L "$file" ]; then
    has_hook_config "$1" "$template" ||
      warn "$1 already exists without the Atelier hooks; not overwriting it. Add them from $template"
    return
  fi
  mkdir -p "$(dirname "$file")"
  render_hook_config "$template" >"$file"
  echo "Hooks installed: $1"
}

usage() {
  fail "usage: ./setup.sh [--choose | --install-agents | --uninstall-agents | --favorite [${OPENERS// /|}] | --install-command | --uninstall-command]"
}

case "${1-}" in
--favorite)
  [ "$#" -eq 1 ] || { [ "$#" -eq 2 ] && is_opener "$2"; } || usage
  [ "$#" -eq 2 ] || require_terminal_to_choose
  ;;
*)
  case "$*" in
  "" | --choose | --install-agents | --uninstall-agents | --install-command | --uninstall-command) ;;
  *) usage ;;
  esac
  ;;
esac

if [ "$*" = "--uninstall-command" ]; then
  uninstall_command
  exit 0
fi

require_tool jq
require_usable_install_record
if [ "$*" = "--uninstall-agents" ]; then
  uninstall_agents
  exit 0
fi

require_tool git
require_tool python3
is_safe_hook_root || fail "the Atelier path cannot contain quotes, \\ or \$"
create_local_folders
create_registry
while read -r link target; do
  create_link "$link" "$target"
done < <(expected_links)
while read -r file template; do
  install_hooks "$file" "$template"
done < <(hook_configs)
if [ "$*" = "--choose" ]; then
  "$ATELIER_ROOT/scripts/choose-roles.sh"
fi
if [ "$*" = "--install-agents" ]; then
  install_agents
elif [ -z "$*" ] || [ "$*" = "--choose" ]; then
  offer_agents
fi
if [ "${1-}" = "--favorite" ]; then
  if [ "$#" -eq 2 ]; then
    save_favorite "$2"
  else
    ask_favorite
  fi
elif [ -z "$*" ]; then
  offer_favorite
fi
if [ "$*" = "--install-command" ]; then
  install_command
else
  migrate_or_offer_command
fi

echo "Done. Check the workspace with ./scripts/doctor.sh"
