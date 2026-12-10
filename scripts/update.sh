#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"

DEFAULT_BRANCH=main

usage() {
  fail "usage: ./scripts/update.sh [--check | --yes | --status] [--main]"
}

repo() {
  git -C "$ATELIER_ROOT" "$@"
}

fetch_releases() {
  local output
  output="$(repo fetch --tags origin 2>&1)" ||
    fail "could not fetch from origin. If git says a tag would be clobbered, delete your tag with: git tag -d <tag>
$output"
}

ssh_is_customized() {
  [ -n "${GIT_SSH_COMMAND-}${GIT_SSH-}" ] || repo config core.sshCommand >/dev/null 2>&1
}

fetched_recently() {
  local fetch_head
  fetch_head="$(repo rev-parse --absolute-git-dir)/FETCH_HEAD"
  [ -n "$(find "$fetch_head" -mmin -360 2>/dev/null)" ]
}

fetch_without_prompts() {
  ssh_is_customized ||
    export GIT_SSH_COMMAND="ssh -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=5 -o ServerAliveCountMax=1"
  GIT_TERMINAL_PROMPT=0 GIT_ASKPASS='' SSH_ASKPASS_REQUIRE=never GCM_INTERACTIVE=never \
    GIT_HTTP_LOW_SPEED_LIMIT=1000 GIT_HTTP_LOW_SPEED_TIME=5 \
    repo fetch --quiet --tags origin >/dev/null 2>&1
}

target_for() {
  if [ "$1" = main ]; then
    echo "origin/$DEFAULT_BRANCH"
  else
    latest_release
  fi
}

command_for() {
  local channel="$1" mode_option="${2-}" command=./scripts/update.sh
  [ -z "$mode_option" ] || command="$command $mode_option"
  [ "$channel" != main ] || command="$command --main"
  echo "$command"
}

# Runs when a session starts: it must stay quiet and exit 0 in every case.
print_status() {
  local target
  [ "$(repo branch --show-current 2>/dev/null)" = "$DEFAULT_BRANCH" ] || return 0
  fetched_recently || fetch_without_prompts || true
  target="$(target_for "$1" 2>/dev/null)" || return 0
  [ -n "$target" ] || return 0
  ! repo merge-base --is-ancestor "$target" HEAD 2>/dev/null || return 0
  repo merge-base --is-ancestor HEAD "$target" 2>/dev/null || return 0
  echo "Atelier $target is available. To see what is new and apply it, run $(command_for "$1")"
}

latest_release() {
  repo -c versionsort.suffix=- for-each-ref --count=1 --sort=-v:refname \
    --merged "origin/$DEFAULT_BRANCH" --format='%(refname:short)' 'refs/tags/v*'
}

require_default_branch() {
  local branch
  branch="$(repo branch --show-current)"
  [ "$branch" = "$DEFAULT_BRANCH" ] ||
    fail "Atelier is on '${branch:-a detached HEAD}', not $DEFAULT_BRANCH. Run 'git switch $DEFAULT_BRANCH' and try again"
}

require_fast_forward() {
  repo merge-base --is-ancestor HEAD "$1" ||
    fail "$DEFAULT_BRANCH has commits that $1 does not have, so it cannot move forward. Nothing was changed. See them with: git log --oneline $1..$DEFAULT_BRANCH"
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
  changelog="$(repo diff --no-color --no-ext-diff "HEAD..$target" -- CHANGELOG.md | sed -n 's/^+\([^+]\)/\1/p')"
  if [ -n "$changelog" ]; then
    echo "What's new (CHANGELOG.md):"
    printf '%s\n' "$changelog" | sed 's/^/  /'
  else
    echo "Commits:"
    repo log --no-color --oneline "HEAD..$target" | sed 's/^/  /'
  fi
  echo "Changed areas:"
  repo diff --name-only "HEAD..$target" | awk -F/ '{ print (NF > 1 ? $1 "/" : $1) }' | sort -u | sed 's/^/  /'
}

confirmed() {
  local mode="$1" channel="$2" answer=""
  if [ "$mode" = yes ]; then
    return 0
  fi
  [ -t 0 ] || fail "no terminal to ask in. To apply it, run: $(command_for "$channel" --yes)"
  printf 'Update Atelier now? [y/N] '
  IFS= read -r answer || echo
  case "$answer" in
  [Yy] | [Yy][Ee][Ss]) return 0 ;;
  *) echo "Nothing was changed" && return 1 ;;
  esac
}

fast_forward() {
  local target="$1"
  repo merge --ff-only --quiet "$target" || fail "could not move $DEFAULT_BRANCH to $target. Nothing was changed"
  echo "Atelier updated to $target"
}

main() {
  local mode=ask channel=releases target
  for arg in "$@"; do
    case "$arg" in
    --check) [ "$mode" = ask ] || usage; mode=check ;;
    --yes) [ "$mode" = ask ] || usage; mode=yes ;;
    --status) [ "$mode" = ask ] || usage; mode=status ;;
    --main) channel=main ;;
    *) usage ;;
    esac
  done

  if [ "$mode" = status ]; then
    print_status "$channel"
    return 0
  fi
  require_tool git
  require_default_branch
  fetch_releases
  target="$(target_for "$channel")"
  [ -n "$target" ] || fail "no release tag found. To follow the tip of $DEFAULT_BRANCH, add --main"

  if repo merge-base --is-ancestor "$target" HEAD; then
    echo "Atelier is up to date with $target"
    return
  fi
  require_fast_forward "$target"
  show_whats_new "$target"
  require_clean_tracked_files
  [ "$mode" != check ] || return 0
  confirmed "$mode" "$channel" || return 0
  fast_forward "$target"
  "$ATELIER_ROOT/setup.sh" </dev/null
}

# The update can rewrite this file. Bash reads all of main before it runs it.
main "$@"; exit
