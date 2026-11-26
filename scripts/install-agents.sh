# shellcheck shell=bash

HOME_AGENTS="$HOME/.claude/agents"
INSTALL_RECORD="$ATELIER_ROOT/config/installed-agents.local.json"
AGENT_NAME='[a-z0-9][a-z0-9-]*'

has_install_record() {
  [ -e "$INSTALL_RECORD" ] || [ -L "$INSTALL_RECORD" ]
}

is_valid_install_record() {
  [ ! -L "$INSTALL_RECORD" ] && jq -es --arg name "\\A$AGENT_NAME\\z" 'length == 1
    and (.[0].root | type == "string" and startswith("/"))
    and (.[0].agents | type == "array" and all(.[]; type == "string" and test($name)))' \
    "$INSTALL_RECORD" >/dev/null 2>&1
}

require_usable_install_record() {
  ! has_install_record || is_valid_install_record ||
    fail "config/installed-agents.local.json is not valid; fix it or delete it first"
}

recorded_agents() {
  [ ! -f "$INSTALL_RECORD" ] || jq -r '.agents[]' "$INSTALL_RECORD"
}

is_recorded() {
  recorded_agents | grep -qxF -- "$1"
}

recorded_root() {
  [ ! -f "$INSTALL_RECORD" ] || jq -r '.root' "$INSTALL_RECORD"
}

is_agent_name() {
  local LC_ALL=C
  [[ $1 =~ ^$AGENT_NAME$ ]]
}

# Only these names are safe to split into words in a `for` loop.
atelier_agents() {
  local file name
  for file in "$ATELIER_ROOT"/agents/*.md; do
    name="$(basename "$file" .md)"
    if [ -f "$file" ] && is_agent_name "$name"; then
      echo "$name"
    fi
  done
}

agent_source() {
  echo "$ATELIER_ROOT/agents/$1.md"
}

home_agent() {
  echo "$HOME_AGENTS/$1.md"
}

home_label() {
  # shellcheck disable=SC2088 # shown to the user, not used as a path
  echo "~/.claude/agents/$1.md"
}

is_installed() {
  link_points_to "$(home_agent "$1")" "$(agent_source "$1")"
}

all_agents_installed() {
  local name
  for name in $(atelier_agents); do
    is_installed "$name" || return 1
  done
}

# A link this install created that broke, for example because Atelier moved.
is_own_broken_link() {
  local link
  link="$(home_agent "$1")"
  [ -L "$link" ] && [ ! -e "$link" ] && is_recorded "$1" &&
    [ "$(readlink "$link")" = "$(recorded_root)/agents/$1.md" ]
}

install_agent() {
  local link
  link="$(home_agent "$1")"
  ! is_installed "$1" || return 0
  ! is_own_broken_link "$1" || rm "$link"
  if [ -e "$link" ] || [ -L "$link" ]; then
    warn "$(home_label "$1") already exists; not replacing it. To use Atelier's, move it out of that folder and run ./setup.sh --install-agents"
    return 1
  fi
  # `set -e` does not apply here: the caller runs this function in an `if`.
  if ! { mkdir -p "$HOME_AGENTS" && ln -s "$(agent_source "$1")" "$link"; }; then
    warn "could not create $(home_label "$1")"
    return 1
  fi
  echo "Agent installed: $(home_label "$1")"
}

agents_to_remember() {
  local name link
  for name in $(recorded_agents); do
    link="$(home_agent "$name")"
    if [ -f "$(agent_source "$name")" ] || [ -e "$link" ] || [ -L "$link" ]; then
      echo "$name"
    fi
  done
}

record_agents() {
  local temporary
  temporary="$(mktemp "$INSTALL_RECORD.XXXXXX")"
  chmod 644 "$temporary"
  { agents_to_remember; printf '%s\n' "$@"; } | jq -R . |
    jq -s --arg root "$ATELIER_ROOT" '{root: $root, agents: (map(select(. != "")) | unique)}' >"$temporary"
  mv "$temporary" "$INSTALL_RECORD"
}

install_agents() {
  local name installed=()
  for name in $(atelier_agents); do
    if install_agent "$name"; then
      installed+=("$name")
    fi
  done
  [ "${#installed[@]}" -eq 0 ] || record_agents "${installed[@]}"
}

ask_to_install() {
  local answer=""
  printf "Install Atelier's agents for all your projects? It creates links in ~/.claude/agents [y/N] "
  IFS= read -r answer || echo
  case "$answer" in
  [Yy] | [Yy][Ee][Ss]) install_agents ;;
  *) echo "Agents not installed for other projects" ;;
  esac
}

# Asks only in a terminal: anywhere else, reading could wait forever.
offer_agents() {
  [ -n "$(atelier_agents)" ] || return 0
  if all_agents_installed; then
    echo "Atelier's agents are installed for all your projects"
  elif [ -t 0 ]; then
    ask_to_install
  else
    echo "To install Atelier's agents for all your projects: ./setup.sh --install-agents"
  fi
}

remove_agent_link() {
  rm "$1"
  echo "Agent removed: $(home_label "$(basename "$1" .md)")"
}

uninstall_agents() {
  local link name
  for name in $(recorded_agents); do
    ! is_own_broken_link "$name" || remove_agent_link "$(home_agent "$name")"
  done
  for link in "$HOME_AGENTS"/*.md; do
    [ -L "$link" ] || continue
    [[ $(readlink "$link") != "$ATELIER_ROOT"/agents/* ]] || remove_agent_link "$link"
  done
  rm -f "$INSTALL_RECORD"
}
