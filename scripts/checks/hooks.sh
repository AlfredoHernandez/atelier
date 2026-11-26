# shellcheck shell=bash

check_hook_configs() {
  local file template
  while read -r file template; do
    if [ ! -f "$ATELIER_ROOT/$file" ]; then
      report "no existe $file; ejecuta ./setup.sh"
    elif ! has_hook_config "$file" "$template"; then
      report "$file no tiene los hooks de Atelier; compáralo con $template"
    elif jq -e '.disableAllHooks == true' "$ATELIER_ROOT/$file" >/dev/null; then
      report "$file tiene disableAllHooks: los hooks están apagados"
    fi
  done < <(hook_configs)
}

check_hook_runner() {
  local probe='{"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"git add -A"}}'
  case "$(echo "$probe" | python3 "$ATELIER_ROOT/hooks/run.py" 2>/dev/null || true)" in
    *'"ask"'*) ;;
    *) report "hooks/run.py no responde como se espera" ;;
  esac
}
