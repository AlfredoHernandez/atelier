#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"

DEFAULT_BRANCH=main

usage() {
  fail "usage: ./scripts/update.sh [--check | --yes] [--main]"
}

repo() {
  git -C "$ATELIER_ROOT" "$@"
}

latest_release() {
  repo tag --list 'v*' --sort=-v:refname | head -n 1
}

require_default_branch() {
  local branch
  branch="$(repo branch --show-current)"
  [ "$branch" = "$DEFAULT_BRANCH" ] ||
    fail "Atelier is on '${branch:-a detached HEAD}', not $DEFAULT_BRANCH. Run 'git switch $DEFAULT_BRANCH' and try again"
}

require_clean_tracked_files() {
  local changes
  changes="$(repo status --porcelain --untracked-files=no)"
  [ -z "$changes" ] ||
    fail "Atelier has uncommitted changes; commit or undo them, then try again. Nothing was changed:
$changes"
}

show_whats_new() {
  local target="$1" changelog
  echo "$(repo rev-list --count "HEAD..$target") new commit(s) up to $target"
  changelog="$(repo diff "HEAD..$target" -- CHANGELOG.md | sed -n 's/^+\([^+]\)/\1/p')"
  if [ -n "$changelog" ]; then
    echo "What's new (CHANGELOG.md):"
    printf '%s\n' "$changelog" | sed 's/^/  /'
  else
    echo "Commits:"
    repo log --oneline "HEAD..$target" | sed 's/^/  /'
  fi
  echo "Changed areas:"
  repo diff --name-only "HEAD..$target" | awk -F/ '{ print (NF > 1 ? $1 "/" : $1) }' | sort -u | sed 's/^/  /'
}

confirmed() {
  local answer=""
  if [ "$1" = yes ]; then
    return 0
  fi
  if [ ! -t 0 ]; then
    echo "To apply it, run: ./scripts/update.sh --yes"
    return 1
  fi
  printf 'Update Atelier now? [y/N] '
  IFS= read -r answer || echo
  case "$answer" in
  [Yy] | [Yy][Ee][Ss]) return 0 ;;
  *) echo "Nothing was changed" && return 1 ;;
  esac
}

fast_forward() {
  local target="$1"
  repo merge --ff-only --quiet "$target" 2>/dev/null ||
    fail "$DEFAULT_BRANCH has commits that $target does not have, so it cannot move forward. Nothing was changed. See them with: git log --oneline $target..$DEFAULT_BRANCH"
  echo "Atelier updated to $target"
}

main() {
  local mode=ask channel=releases target
  for arg in "$@"; do
    case "$arg" in
    --check) [ "$mode" = ask ] || usage; mode=check ;;
    --yes) [ "$mode" = ask ] || usage; mode=yes ;;
    --main) channel=main ;;
    *) usage ;;
    esac
  done

  require_tool git
  require_default_branch
  repo fetch --quiet --tags origin || fail "could not fetch from origin"
  if [ "$channel" = main ]; then
    target="origin/$DEFAULT_BRANCH"
  else
    target="$(latest_release)"
    [ -n "$target" ] || fail "no release tag found. To follow the tip of $DEFAULT_BRANCH, add --main"
  fi

  if repo merge-base --is-ancestor "$target" HEAD; then
    echo "Atelier is up to date with $target"
    return
  fi
  show_whats_new "$target"
  [ "$mode" != check ] || return 0
  confirmed "$mode" || return 0
  require_clean_tracked_files
  fast_forward "$target"
  "$ATELIER_ROOT/setup.sh" </dev/null
}

# The update can rewrite this file. Bash reads all of main before it runs it.
main "$@"
exit
