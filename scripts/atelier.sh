#!/usr/bin/env bash
set -euo pipefail
unset CDPATH

# This script runs as the `atelier` link, so find its real folder.
script="$0"
while [ -L "$script" ]; do
  target="$(readlink "$script")"
  case "$target" in
  /*) script="$target" ;;
  *) script="$(dirname "$script")/$target" ;;
  esac
done
scripts="$(cd "$(dirname "$script")" && pwd -P)"
# shellcheck source=scripts/lib.sh
. "$scripts/lib.sh"
# shellcheck source=scripts/favorite.sh
. "$scripts/favorite.sh"

usage() {
  cat <<EOF
usage: atelier [<command> [<arguments>]]

  atelier                         open a session with your favorite tool
  atelier open [${OPENERS// /|}]
                                  open a session with that tool
  atelier add-project <remote> [--name <name>]
                                  clone a project and add it to the registry
  atelier update [<options>]      update Atelier (atelier update --help)
  atelier doctor                  check the workspace
  atelier setup [<options>]       run the setup again, or change one setting
  atelier friction [<options>]    show what stopped the agent (atelier friction --help)
  atelier backup <folder>         copy your notes and local config to that folder
  atelier check-project <name>    check the ## Project commands of a project
  atelier help                    show this help
EOF
}

run() {
  local target="$ATELIER_ROOT/$1"
  shift
  exec "$target" "$@"
}

command="${1-}"
case "$command" in
"") run scripts/open.sh ;;
open) shift && run scripts/open.sh "$@" ;;
add-project) shift && run scripts/add-project.sh "$@" ;;
update) shift && run update.sh "$@" ;;
doctor) shift && run scripts/doctor.sh "$@" ;;
setup) shift && run setup.sh "$@" ;;
friction) shift && run scripts/friction-report.py "$@" ;;
backup) shift && run scripts/backup.py "$@" ;;
check-project) shift && run scripts/check-project-commands.py "$@" ;;
help | -h | --help) usage ;;
*)
  if is_opener "$command"; then
    run scripts/open.sh "$@"
  fi
  printf "error: unknown command '%s'\n" "$command" >&2
  usage >&2
  exit 1
  ;;
esac
