# shellcheck shell=bash

# Each line: "<tool config file> <template>"
hook_configs() {
  echo ".claude/settings.json config/hooks/claude-settings.template.json"
  echo ".cursor/hooks.json config/hooks/cursor-hooks.template.json"
}

is_safe_hook_root() {
  case "$ATELIER_ROOT" in
    *[\'\"\\\$\`]*) return 1 ;;
  esac
}

# If Atelier moves, this must not fail with exit code 2, which blocks the tool.
hook_command() {
  local script="$ATELIER_ROOT/hooks/run.py"
  printf "test ! -f '%s' || python3 '%s'" "$script" "$script"
}

render_hook_config() {
  jq --arg command "$(hook_command)" \
    'walk(if . == "@HOOK_COMMAND@" then $command else . end)' "$ATELIER_ROOT/$1"
}

# Like jq's contains, but a text must be equal: contains also accepts "true || <command>".
# A matcher may have more names than the template's, in any order.
has_hook_config() {
  render_hook_config "$2" | jq -e --slurpfile installed "$ATELIER_ROOT/$1" '
    def has_names_of($expected):
      type == "string" and (($expected | split("|")) - split("|") | length == 0);
    def has_all_of($expected):
      . as $found
      | if ($expected | type) == "object" then
          type == "object" and all($expected | keys[]; . as $key
            | ($found | has($key)) and ($found[$key]
              | if $key == "matcher" then has_names_of($expected[$key]) else has_all_of($expected[$key]) end))
        elif ($expected | type) == "array" then
          type == "array" and all($expected[]; . as $item | any($found[]; has_all_of($item)))
        else . == $expected end;
    . as $expected | $installed[0] | has_all_of($expected)' >/dev/null 2>&1
}

disables_all_hooks() {
  [ -f "$ATELIER_ROOT/$1" ] && jq -e '.disableAllHooks == true' "$ATELIER_ROOT/$1" >/dev/null 2>&1
}
