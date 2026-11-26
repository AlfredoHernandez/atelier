# shellcheck shell=bash

FAVORITE_FILE="$ATELIER_ROOT/config/open.local.json"
OPENERS="claude claude-desktop cursor cursor-agent"

is_opener() {
  case "$1" in
  claude | claude-desktop | cursor | cursor-agent) ;;
  *) return 1 ;;
  esac
}

has_favorite() {
  [ -e "$FAVORITE_FILE" ] || [ -L "$FAVORITE_FILE" ]
}

favorite() {
  local name
  name="$(jq -ers 'if length == 1 then .[0].favorite | strings else empty end' "$FAVORITE_FILE" 2>/dev/null)" &&
    is_opener "$name" && echo "$name"
}

# Writes to a new file and moves it, so a link in its place is not followed.
save_favorite() {
  local temporary
  temporary="$(mktemp "$FAVORITE_FILE.XXXXXX")"
  chmod 644 "$temporary"
  jq -n --arg name "$1" '{favorite: $name}' >"$temporary"
  mv "$temporary" "$FAVORITE_FILE"
  echo "Favorite saved: $1"
}

ask_favorite() {
  local answer=""
  printf "Which one should open Atelier by default? %s (Enter to skip) " "[${OPENERS// /, }]"
  IFS= read -r answer || echo
  if is_opener "$answer"; then
    save_favorite "$answer"
  elif [ -n "$answer" ]; then
    warn "'$answer' is not one of: $OPENERS. No favorite saved"
  else
    echo "No favorite saved"
  fi
}

require_terminal_to_choose() {
  [ -t 0 ] || fail "no terminal to ask in; use ./setup.sh --favorite <${OPENERS// /|}>"
}

# Asks only in a terminal: anywhere else, reading could wait forever.
offer_favorite() {
  ! has_favorite || return 0
  if [ -t 0 ]; then
    ask_favorite
  else
    echo "To choose what opens Atelier by default: ./setup.sh --favorite <${OPENERS// /|}>"
  fi
}
