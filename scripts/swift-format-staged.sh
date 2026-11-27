#!/usr/bin/env bash
# Formats the Swift files of the commit in progress. Git runs it as a pre-commit hook.
set -euo pipefail
# `git --literal-pathspecs commit` and similar options reach the hook and change what '*.swift' matches.
unset GIT_LITERAL_PATHSPECS GIT_GLOB_PATHSPECS GIT_NOGLOB_PATHSPECS GIT_ICASE_PATHSPECS
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"
# shellcheck source=scripts/swift-format-settings.sh
. "$(dirname "$0")/swift-format-settings.sh"

temporary="$(mktemp -d)"
trap 'rm -rf -- "$temporary"' EXIT

read_staged_swift_files() {
  local file
  git diff --cached --name-only --no-renames --diff-filter=ACMT -z -- '*.swift' >"$temporary/staged"
  files=()
  while IFS= read -r -d '' file; do
    # Formatting a link would write to the file it points to.
    [ -L "$file" ] || files+=("./$file")
  done <"$temporary/staged"
}

# `git commit <paths>` builds the commit in a temporary index, so adding there leaves the real one stale.
require_whole_index() {
  case "$(basename "${GIT_INDEX_FILE:-index}")" in
  next-index-*) fail "cannot format with 'git commit <paths>'. Stage the files, then run 'git commit' without paths" ;;
  esac
}

is_staged_content_formatted() {
  git cat-file blob ":${1#./}" >"$temporary/blob"
  # For an excluded path, SwiftFormat prints the input back. Lint messages go to stderr.
  run_swiftformat stdin --stdin-path "$PWD/${1#./}" --lint <"$temporary/blob" >/dev/null
}

# Adding a formatted file would also add the changes left out of the commit, so a file
# with such changes is only checked.
split_by_staging() {
  local file unformatted=""
  complete=()
  for file in "${files[@]}"; do
    if git --literal-pathspecs diff --quiet -- "$file"; then
      complete+=("$file")
    elif ! is_staged_content_formatted "$file"; then
      unformatted="$unformatted ${file#./}"
    fi
  done
  [ -z "$unformatted" ] ||
    fail "these files are partly staged and the staged part is not formatted:$unformatted. Format the files, then stage the parts again"
}

format_and_stage() {
  [ "${#complete[@]}" -gt 0 ] || return 0
  # -f only matters for tracked files in ignored folders: every path comes from the index.
  if ! run_swiftformat "${complete[@]}" || ! git --literal-pathspecs add -f -- "${complete[@]}"; then
    # These files matched the index before the format, so restoring them loses nothing.
    git --literal-pathspecs checkout -q -- "${complete[@]}"
    fail "could not format; nothing was committed and the files are as they were"
  fi
}

cd "$(git rev-parse --show-toplevel)"
if [ -e "$(git rev-parse --git-path MERGE_HEAD)" ]; then
  warn "merge commit: Atelier does not format it, so that other people's changes stay as they are"
  exit 0
fi
read_staged_swift_files
[ "${#files[@]}" -gt 0 ] || exit 0
require_whole_index
require_swiftformat
choose_options "$temporary"
split_by_staging
format_and_stage
