#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"

DEFAULT_BRANCH=main
COMMAND=./update.sh
SYNOPSIS="$COMMAND [--check | --yes | --status] [--main] [--no-fetch]"

usage() {
  fail "usage: $SYNOPSIS. See $COMMAND --help"
}

print_help() {
  cat <<EOF
usage: $SYNOPSIS

Moves Atelier forward to a newer version, then runs ./setup.sh.
On $DEFAULT_BRANCH, it follows the newest release tag. On another branch that
exists on origin and has no / in its name, such as nightly, it follows that
branch.

  --check     show what is new; change nothing
  --yes       apply without asking, also with no terminal
  --status    say in one line when there is something new; never fail
  --main      on $DEFAULT_BRANCH, follow origin/$DEFAULT_BRANCH instead of the newest release
  --no-fetch  do not fetch from origin; use what git already has
  -h, --help  show this help
EOF
}

unset GIT_DIR GIT_WORK_TREE

repo() {
  git -C "$ATELIER_ROOT" "$@"
}

is_own_repo() {
  local top
  top="$(repo rev-parse --show-toplevel 2>/dev/null)" || return 1
  # -ef and not =: a disk that ignores case gives the same folder two spellings.
  [ -n "$top" ] && [ "$top" -ef "$ATELIER_ROOT" ]
}

short_name() {
  echo "${1#refs/remotes/}"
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
  local branch="$1" follow_main="$2"
  is_followed "$branch" || return 0
  if [ "$branch" != "$DEFAULT_BRANCH" ]; then
    echo "refs/remotes/origin/$branch"
  elif [ "$follow_main" = true ]; then
    echo "refs/remotes/origin/$DEFAULT_BRANCH"
  else
    latest_release
  fi
}

# Task and release branches, such as feature/x or release/1.0.0, are not versions to follow.
is_channel() {
  [[ $1 != */* ]]
}

is_followed() {
  is_channel "$1" && repo rev-parse --verify --quiet "refs/remotes/origin/$1" >/dev/null
}

command_for() {
  local follow_main="$1" mode_option="${2-}" command="$COMMAND"
  [ -z "$mode_option" ] || command="$command $mode_option"
  [ "$follow_main" != true ] || command="$command --main"
  echo "$command"
}

# Runs when a session starts: it must stay quiet and exit 0 in every case.
print_status() {
  local follow_main="$1" fetch="$2" branch target
  is_own_repo || return 0
  branch="$(repo branch --show-current 2>/dev/null)" || return 0
  [ -n "$branch" ] || return 0
  [ "$branch" = "$DEFAULT_BRANCH" ] || [ "$follow_main" = false ] || return 0
  [ "$fetch" = false ] || fetched_recently || fetch_without_prompts || true
  target="$(target_for "$branch" "$follow_main" 2>/dev/null)" || return 0
  [ -n "$target" ] || return 0
  ! repo merge-base --is-ancestor "$target" HEAD 2>/dev/null || return 0
  repo merge-base --is-ancestor HEAD "$target" 2>/dev/null || return 0
  echo "Atelier $(short_name "$target") is available. To see what is new and apply it, run $(command_for "$follow_main")"
}

latest_release() {
  repo -c versionsort.suffix=- for-each-ref --count=1 --sort=-v:refname \
    --merged "refs/remotes/origin/$DEFAULT_BRANCH" --format='%(refname:short)' 'refs/tags/v*'
}

current_branch() {
  local branch
  branch="$(repo branch --show-current)"
  [ -n "$branch" ] ||
    fail "Atelier is on a detached HEAD, not $DEFAULT_BRANCH. Run 'git switch $DEFAULT_BRANCH' and try again"
  echo "$branch"
}

require_main_channel_on_default_branch() {
  local branch="$1" follow_main="$2"
  [ "$follow_main" = false ] || [ "$branch" = "$DEFAULT_BRANCH" ] ||
    fail "--main works only on $DEFAULT_BRANCH, and Atelier is on '$branch'. Run 'git switch $DEFAULT_BRANCH' and try again"
}

require_target() {
  local target="$1" branch="$2" fetch="$3"
  [ -z "$target" ] || return 0
  is_channel "$branch" ||
    fail "Atelier is on '$branch'. Branches with a / in their name, such as task and release branches, are not followed. Run 'git switch $DEFAULT_BRANCH' and try again"
  if ! is_followed "$branch"; then
    [ "$fetch" = true ] || fail "git has no origin/$branch yet. Run it without --no-fetch"
    [ "$branch" = "$DEFAULT_BRANCH" ] ||
      fail "Atelier is on '$branch', which origin does not have. Run 'git switch $DEFAULT_BRANCH' and try again"
    fail "git has no origin/$DEFAULT_BRANCH, even after a fetch. Check that origin has a $DEFAULT_BRANCH branch and that git fetches it"
  fi
  fail "no release tag found. To follow the tip of $DEFAULT_BRANCH, add --main"
}

require_fast_forward() {
  local target="$1" branch="$2" shown
  shown="$(short_name "$target")"
  repo merge-base --is-ancestor HEAD "$target" ||
    fail "$branch has commits that $shown does not have, so it cannot move forward. Nothing was changed. See them with: git log --oneline $shown..$branch"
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
  echo "$(repo rev-list --count "HEAD..$target") new commit(s) up to $(short_name "$target")"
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
  local mode="$1" follow_main="$2" answer=""
  if [ "$mode" = yes ]; then
    return 0
  fi
  [ -t 0 ] || fail "no terminal to ask in. To apply it, run: $(command_for "$follow_main" --yes)"
  printf 'Update Atelier now? [y/N] '
  IFS= read -r answer || echo
  case "$answer" in
  [Yy] | [Yy][Ee][Ss]) return 0 ;;
  *) echo "Nothing was changed" && return 1 ;;
  esac
}

fast_forward() {
  local target="$1" branch="$2" shown
  shown="$(short_name "$target")"
  repo merge --ff-only --quiet "$target" || fail "could not move $branch to $shown. Nothing was changed"
  echo "Atelier updated to $shown"
}

run_setup() {
  "$ATELIER_ROOT/setup.sh" </dev/null || fail "Atelier was updated, but setup failed: run ./setup.sh"
}

main() {
  local mode=ask follow_main=false fetch=true branch target
  for arg in "$@"; do
    case "$arg" in
    -h | --help) print_help; return 0 ;;
    esac
  done
  for arg in "$@"; do
    case "$arg" in
    --check) [ "$mode" = ask ] || usage; mode=check ;;
    --yes) [ "$mode" = ask ] || usage; mode=yes ;;
    --status) [ "$mode" = ask ] || usage; mode=status ;;
    --main) follow_main=true ;;
    --no-fetch) fetch=false ;;
    *) usage ;;
    esac
  done

  if [ "$mode" = status ]; then
    print_status "$follow_main" "$fetch"
    return 0
  fi
  require_tool git
  is_own_repo ||
    fail "$ATELIER_ROOT is not a git clone of its own, so there is nothing to update. Nothing was changed"
  branch="$(current_branch)"
  require_main_channel_on_default_branch "$branch" "$follow_main"
  [ "$fetch" = false ] || fetch_releases
  target="$(target_for "$branch" "$follow_main")"
  require_target "$target" "$branch" "$fetch"

  if repo merge-base --is-ancestor "$target" HEAD; then
    echo "Atelier is up to date with $(short_name "$target")"
    return
  fi
  require_fast_forward "$target" "$branch"
  show_whats_new "$target"
  require_clean_tracked_files
  [ "$mode" != check ] || return 0
  confirmed "$mode" "$follow_main" || return 0
  fast_forward "$target" "$branch"
  run_setup
}

# The update can rewrite this file. Bash reads all of main before it runs it.
main "$@"; exit
