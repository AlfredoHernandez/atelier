# shellcheck shell=bash
# Runs SwiftFormat from the root of a project, with the settings that apply to it.

SHARED_SETTINGS="$ATELIER_ROOT/config/swift"
LOCAL_CONFIG="$ATELIER_ROOT/config/swift.local.swiftformat"

require_swiftformat() {
  command -v swiftformat >/dev/null 2>&1 ||
    fail "missing tool 'swiftformat', needed for Swift files. Install it: brew install swiftformat"
}

project_has() {
  [ -e "$1" ] || [ -n "$(git ls-files -- ":(glob)**/$1")" ]
}

# The project's own files win over Atelier's. The argument is a folder for temporary files.
choose_options() {
  options=()
  if ! project_has .swiftformat; then
    # SwiftFormat takes one config file, so the two are joined.
    cat "$SHARED_SETTINGS/.swiftformat" >"$1/config"
    if [ -f "$LOCAL_CONFIG" ]; then
      echo >>"$1/config"
      cat "$LOCAL_CONFIG" >>"$1/config"
    fi
    options+=(--config "$1/config")
  fi
  if ! project_has .swift-version; then
    options+=(--swift-version "$(tr -d '[:space:]' <"$SHARED_SETTINGS/.swift-version")")
  fi
}

run_swiftformat() {
  swiftformat "$@" ${options[@]+"${options[@]}"}
}
