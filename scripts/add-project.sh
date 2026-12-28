#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"
# shellcheck source=scripts/swift-hook-install.sh
. "$(dirname "$0")/swift-hook-install.sh"

usage() {
  echo "Usage: add-project.sh <remote> [--name <name>]" >&2
  exit 2
}

parse_arguments() {
  remote=""
  name=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --name)
        [ $# -ge 2 ] || usage
        name="$2"
        shift 2
        ;;
      -*) usage ;;
      *)
        [ -z "$remote" ] || usage
        remote="$1"
        shift
        ;;
    esac
  done
  [ -n "$remote" ] || usage
  ! has_secret "$remote" ||
    fail "the remote has a password or a token in it, and the registry would keep it. Use the URL without it, with SSH or a credential helper"
  # git stores the path it receives as origin; a relative one only works from this folder.
  if [ -d "$remote" ]; then
    remote="$(cd "$remote" && pwd -P)"
  fi
  if [ -z "$name" ]; then
    name="$(basename "${remote##*:}" .git)"
  fi
}

has_secret() {
  local password='^[A-Za-z][A-Za-z0-9+.-]*://[^/@]*:[^/@]*@'
  local token='^[A-Za-z][A-Za-z0-9+.-]*://(ghp_|gho_|ghu_|ghs_|github_pat_|glpat-)[^/@]*@'
  [[ $1 =~ $password ]] || [[ $1 =~ $token ]]
}

# A user part can be a token of a kind that has_secret does not know.
without_user() {
  local pattern='^([A-Za-z][A-Za-z0-9+.-]*://)[^/@]*@(.*)$'
  if [[ $1 =~ $pattern ]]; then
    echo "${BASH_REMATCH[1]}${BASH_REMATCH[2]}"
  else
    echo "$1"
  fi
}

lowercase() {
  printf '%s' "$1" | tr '[:upper:]' '[:lower:]'
}

# Prints the port of an http or https URL, "default" for the one of its scheme, and nothing for any other remote:
# an ssh port says nothing about the web port of the same host.
web_port() {
  local default host
  case "$(lowercase "$1")" in
    http://*) default=80 ;;
    https://*) default=443 ;;
    *) return ;;
  esac
  host="${1#*://}"
  host="${host%%/*}"
  host="${host##*@}"
  case "$host" in
    *:"$default" | *:) echo default ;;
    *:*) echo "${host##*:}" ;;
    *) echo default ;;
  esac
}

is_same_repo() {
  local port other_port
  [ "$(normal_remote "$1")" = "$(normal_remote "$2")" ] || return 1
  port="$(web_port "$1")"
  other_port="$(web_port "$2")"
  [ -z "$port" ] || [ -z "$other_port" ] || [ "$port" = "$other_port" ]
}

# Prints host and path, so that the ssh, https and file forms of one repo are equal.
normal_remote() {
  local remote="$1" host="" path rest
  case "$remote" in
    [Ff][Ii][Ll][Ee]://*) path="${remote#*://}" ;;
    *://*)
      rest="${remote#*://}"
      host="${rest%%/*}"
      path="${rest#"$host"}"
      host="${host##*@}"
      host="$(lowercase "${host%%:*}")"
      ;;
    /* | ./* | ../*) path="$remote" ;;
    *:*)
      host="${remote%%:*}"
      path="/${remote#*:}"
      # scp form, as in git@host:org/app. With a / before the colon it is a local path.
      case "$host" in
        */*) host="" path="$remote" ;;
        *) host="$(lowercase "${host##*@}")" ;;
      esac
      ;;
    *) path="$remote" ;;
  esac
  [ -n "$host" ] || [ ! -d "$path" ] || path="$(cd "$path" && pwd -P)"
  path="/${path#/}"
  path="${path%/}"
  path="${path%.git}"
  printf '%s%s\n' "$host" "${path%/}"
}

registered_name_of_remote() {
  local registered_name registered_remote
  while IFS=$'\t' read -r registered_name registered_remote; do
    if is_same_repo "$registered_remote" "$remote"; then
      echo "$registered_name"
      return
    fi
  done < <(jq -r '.repositories[] | [.name, .remote] | @tsv' "$REGISTRY")
}

check_can_add() {
  local registered
  is_valid_name "$name" || fail "invalid name: '$name'"
  [ -f "$REGISTRY" ] || fail "the registry does not exist; run ./setup.sh"
  is_valid_registry "$REGISTRY" || fail "the registry is not valid: $REGISTRY"
  if jq -e --arg name "$name" 'any(.repositories[]; .name == $name)' "$REGISTRY" >/dev/null; then
    fail "the registry already has a project named '$name'"
  fi
  registered="$(registered_name_of_remote)"
  [ -z "$registered" ] || fail "the registry already has this remote as '$registered'"
  if [ -e "$destination" ] || [ -L "$destination" ]; then
    fail "$destination already exists; not overwriting it"
  fi
}

default_branch_of() {
  local ref
  if ref="$(git -C "$1" symbolic-ref --quiet --short refs/remotes/origin/HEAD)"; then
    echo "${ref#origin/}"
  else
    git -C "$1" symbolic-ref --short HEAD
  fi
}

is_branch_of_remote() {
  [ -n "$2" ] || return 1
  # An empty remote has no branches yet: the one that its HEAD names is the default.
  [ -z "$(git -C "$1" for-each-ref refs/remotes/origin)" ] ||
    git -C "$1" show-ref --verify --quiet "refs/remotes/origin/$2"
}

register() {
  local updated
  updated="$(mktemp "$REGISTRY.XXXXXX")"
  jq --arg name "$name" --arg remote "$remote" --arg path "repositories/$name" --arg branch "$1" \
    '.repositories += [{name: $name, remote: $remote, path: $path, default_branch: $branch}]' \
    "$REGISTRY" >"$updated"
  mv "$updated" "$REGISTRY"
}

draft_agents_file() {
  command -v python3 >/dev/null 2>&1 &&
    python3 "$ATELIER_ROOT/scripts/draft-agents.py" "$destination" >/dev/null 2>&1
}

require_tool git
require_tool jq
parse_arguments "$@"
destination="$ATELIER_ROOT/repositories/$name"
check_can_add

mkdir -p "$ATELIER_ROOT/repositories"
git clone --quiet -- "$remote" "$destination" || fail "could not clone '$(without_user "$remote")'"
if ! branch="$(default_branch_of "$destination" 2>/dev/null)" || ! is_branch_of_remote "$destination" "$branch"; then
  rm -rf "$destination"
  fail "cannot tell the default branch of '$(without_user "$remote")': its HEAD points to no branch that it has"
fi
register "$branch"

echo "Project '$name' cloned and registered in repositories/$name"
if has_swift_files "$destination"; then
  # In a subshell, so that a hook that cannot be installed does not undo the add.
  (install_swift_hook "$destination") || warn "Swift files will not be formatted on commit"
fi
if command -v codegraph >/dev/null 2>&1; then
  mkdir -p "$destination/.git/info"
  echo ".codegraph/" >>"$destination/.git/info/exclude"
  echo "To index it with CodeGraph: codegraph init repositories/$name"
fi
if [ ! -e "$destination/AGENTS.md" ] && [ ! -L "$destination/AGENTS.md" ]; then
  if draft_agents_file; then
    warn "the project has no AGENTS.md. A draft is in repositories/$name/AGENTS.md: its commands are guesses, so review each line, then commit it in the project. Its format is in docs/project-commands.md, and 'atelier check-project $name' checks it"
  else
    warn "the project has no AGENTS.md; create it before editing code"
  fi
fi
