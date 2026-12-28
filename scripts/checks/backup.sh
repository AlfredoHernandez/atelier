# shellcheck shell=bash

check_backup() {
  local line
  while IFS= read -r line; do
    warn "$line"
  done < <(python3 "$ATELIER_ROOT/scripts/backup.py" --status 2>/dev/null || true)
}
