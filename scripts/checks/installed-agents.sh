# shellcheck shell=bash

check_installed_agent() {
  local link label
  link="$(home_agent "$1")"
  label="$(home_label "$1")"
  if is_installed "$1"; then
    [ -e "$link" ] ||
      report "$label is a broken link: Atelier no longer has this agent. Run ./setup.sh --uninstall-agents, then ./setup.sh --install-agents"
  elif [ -L "$link" ]; then
    report "$label does not point to this Atelier. If Atelier moved, run ./setup.sh --install-agents"
  elif [ -e "$link" ]; then
    report "$label is a copy, not the installed link. Move it out of that folder and run ./setup.sh --install-agents"
  else
    report "$label is missing. Run ./setup.sh --install-agents, or ./setup.sh --uninstall-agents"
  fi
}

check_installed_agents() {
  local name
  has_install_record || return 0
  if ! is_valid_install_record; then
    report "config/installed-agents.local.json is not valid"
    return
  fi
  for name in $(recorded_agents); do
    check_installed_agent "$name"
  done
}
