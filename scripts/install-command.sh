# shellcheck shell=bash

COMMAND_LINK="$HOME/.local/bin/atelier"
COMMAND_TARGET="$ATELIER_ROOT/scripts/atelier.sh"
# Before the subcommands, the link pointed to the opener itself.
OLD_COMMAND_TARGET="$ATELIER_ROOT/scripts/open.sh"
# shellcheck disable=SC2088 # shown to the user, not used as a path
COMMAND_LABEL="~/.local/bin/atelier"

is_command_installed() {
  link_points_to "$COMMAND_LINK" "$COMMAND_TARGET"
}

is_old_command_installed() {
  link_points_to "$COMMAND_LINK" "$OLD_COMMAND_TARGET"
}

warn_if_not_in_path() {
  case ":$PATH:" in
  *":$(dirname "$COMMAND_LINK"):"*) ;;
  *) warn "the folder of $COMMAND_LABEL is not in your PATH; add it in your shell settings" ;;
  esac
}

update_old_command() {
  rm "$COMMAND_LINK"
  ln -s "$COMMAND_TARGET" "$COMMAND_LINK"
  echo "Command updated: $COMMAND_LABEL"
}

install_command() {
  if is_old_command_installed; then
    update_old_command
  elif ! is_command_installed; then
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
  if is_old_command_installed; then
    update_old_command
  elif ! is_command_installed; then
    echo "To run Atelier from any folder with 'atelier': ./setup.sh --install-command"
  fi
}

uninstall_command() {
  if is_command_installed || is_old_command_installed; then
    rm "$COMMAND_LINK"
    echo "Command removed: $COMMAND_LABEL"
  elif [ -e "$COMMAND_LINK" ] || [ -L "$COMMAND_LINK" ]; then
    warn "$COMMAND_LABEL is not a link to this Atelier; not removing it"
  fi
}
