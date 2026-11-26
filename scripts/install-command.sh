# shellcheck shell=bash

COMMAND_LINK="$HOME/.local/bin/atelier"
COMMAND_TARGET="$ATELIER_ROOT/scripts/open.sh"
# shellcheck disable=SC2088 # shown to the user, not used as a path
COMMAND_LABEL="~/.local/bin/atelier"

is_command_installed() {
  link_points_to "$COMMAND_LINK" "$COMMAND_TARGET"
}

warn_if_not_in_path() {
  case ":$PATH:" in
  *":$(dirname "$COMMAND_LINK"):"*) ;;
  *) warn "the folder of $COMMAND_LABEL is not in your PATH; add it in your shell settings" ;;
  esac
}

install_command() {
  if ! is_command_installed; then
    if [ -e "$COMMAND_LINK" ] || [ -L "$COMMAND_LINK" ]; then
      fail "$COMMAND_LABEL already exists; not replacing it. If it is an old Atelier link, delete it and try again"
    fi
    mkdir -p "$(dirname "$COMMAND_LINK")"
    ln -s "$COMMAND_TARGET" "$COMMAND_LINK"
    echo "Command installed: $COMMAND_LABEL"
  fi
  warn_if_not_in_path
}

offer_command() {
  is_command_installed ||
    echo "To open Atelier from any folder with 'atelier': ./setup.sh --install-command"
}

uninstall_command() {
  if is_command_installed; then
    rm "$COMMAND_LINK"
    echo "Command removed: $COMMAND_LABEL"
  elif [ -e "$COMMAND_LINK" ] || [ -L "$COMMAND_LINK" ]; then
    warn "$COMMAND_LABEL is not a link to this Atelier; not removing it"
  fi
}
