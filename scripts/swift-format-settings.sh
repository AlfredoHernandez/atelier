# shellcheck shell=bash
# Runs SwiftFormat from the root of a project, with the settings that apply to it.

SHARED_SETTINGS="$ATELIER_ROOT/config/swift"
LOCAL_CONFIG="$ATELIER_ROOT/config/swift.local.swiftformat"

require_swiftformat() {
  command -v swiftformat >/dev/null 2>&1 ||
    fail "missing tool 'swiftformat', needed for Swift files. Install it: brew install swiftformat"
}

# SwiftFormat reads the excludes of a config file from that file's folder, which here is
# temporary. On the command line it reads them from the project.
excluded_paths() {
  sed -n 's/^--exclude[[:space:]]\{1,\}//p' "$1" | sed 's/[[:space:]]*$//' | paste -sd, -
}

# The files at the project root win over Atelier's. The argument is a folder for temporary files.
choose_options() {
  local excluded
  options=()
  if [ ! -e .swiftformat ]; then
    # SwiftFormat takes one config file, so the two are joined.
    cat "$SHARED_SETTINGS/.swiftformat" >"$1/config"
    if [ -f "$LOCAL_CONFIG" ]; then
      echo >>"$1/config"
      cat "$LOCAL_CONFIG" >>"$1/config"
    fi
    options+=(--config "$1/config")
    excluded="$(excluded_paths "$1/config")"
    [ -z "$excluded" ] || options+=(--exclude "$excluded")
  fi
  if [ ! -e .swift-version ]; then
    options+=(--swift-version "$(tr -d '[:space:]' <"$SHARED_SETTINGS/.swift-version")")
  fi
}

run_swiftformat() {
  swiftformat "$@" ${options[@]+"${options[@]}"}
}
