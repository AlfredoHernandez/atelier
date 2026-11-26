# shellcheck shell=bash

# Cada línea: "<archivo de la herramienta> <plantilla>"
hook_configs() {
  echo ".claude/settings.json config/hooks/claude-settings.template.json"
  echo ".cursor/hooks.json config/hooks/cursor-hooks.template.json"
}

is_safe_hook_root() {
  case "$ATELIER_ROOT" in
    *[\'\"\\\$\`]*) return 1 ;;
  esac
}

# Si Atelier cambia de carpeta no debe fallar con el código 2, que bloquea la herramienta.
hook_command() {
  local script="$ATELIER_ROOT/hooks/run.py"
  printf "test ! -f '%s' || python3 '%s'" "$script" "$script"
}

render_hook_config() {
  jq --arg command "$(hook_command)" \
    'walk(if . == "@HOOK_COMMAND@" then $command else . end)' "$ATELIER_ROOT/$1"
}

has_hook_config() {
  render_hook_config "$2" | jq -e --slurpfile installed "$ATELIER_ROOT/$1" \
    '. as $expected | $installed[0] | contains($expected)' >/dev/null 2>&1
}
