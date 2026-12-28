# shellcheck shell=bash

check_hook_configs() {
  local file template
  while read -r file template; do
    if [ ! -f "$ATELIER_ROOT/$file" ]; then
      report "$file does not exist; run ./setup.sh"
    elif ! has_hook_config "$file" "$template"; then
      report "$file is missing the Atelier hooks; compare it with $template"
    fi
  done < <(hook_configs)
}

check_hooks_are_on() {
  local file
  for file in .claude/settings.json .claude/settings.local.json; do
    ! disables_all_hooks "$file" || report "$file has disableAllHooks: the hooks are turned off"
  done
}

check_hook_runner() {
  local probe='{"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"git add -A"}}'
  case "$(echo "$probe" | python3 "$ATELIER_ROOT/hooks/run.py" 2>/dev/null || true)" in
    *'"deny"'*) ;;
    *) report "hooks/run.py does not respond as expected" ;;
  esac
}
