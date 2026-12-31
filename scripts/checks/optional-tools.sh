# shellcheck shell=bash

GH_SIGNED_OUT=4

missing_command() {
  command -v "$1" >/dev/null 2>&1 || echo "$1 not installed; needed to $2"
}

has_artifact_extension() {
  awk -F '\t' '$2 == "github/gh-pr-artifact" { found = 1 } END { exit !found }' <<<"$1"
}

missing_artifact_extension() {
  local extensions status=0 missing="gh-pr-artifact not installed; needed to publish screenshots in a pull request"
  if ! command -v gh >/dev/null 2>&1; then
    echo "$missing"
    return
  fi
  extensions="$(gh extension list 2>/dev/null)" || status=$?
  case "$status" in
    0) has_artifact_extension "$extensions" || echo "$missing" ;;
    "$GH_SIGNED_OUT") echo "gh is not signed in; run: gh auth login" ;;
    *) echo "cannot check gh-pr-artifact; gh extension list failed" ;;
  esac
}

missing_optional_tools() {
  missing_command gh "open pull requests and read CI"
  missing_artifact_extension
  missing_command ffmpeg "check a video before it is published, or turn it into a GIF"
  missing_command android "see a Compose preview without an emulator"
}

check_optional_tools() {
  local missing line
  missing="$(missing_optional_tools)"
  while IFS= read -r line; do
    echo "Optional tools: $line"
  done <<<"${missing:-gh, gh-pr-artifact, ffmpeg and android are installed}"
}
