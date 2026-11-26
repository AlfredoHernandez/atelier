# shellcheck shell=bash

MAX_AGENTS_LINES=100

check_instructions() {
  if [ ! -f "$ATELIER_ROOT/AGENTS.md" ]; then
    report "AGENTS.md is missing"
  elif [ "$(wc -l <"$ATELIER_ROOT/AGENTS.md")" -ge "$MAX_AGENTS_LINES" ]; then
    report "AGENTS.md must have fewer than $MAX_AGENTS_LINES lines"
  fi
  if [ "$(cat "$ATELIER_ROOT/CLAUDE.md" 2>/dev/null)" != "@AGENTS.md" ]; then
    report "CLAUDE.md must contain only @AGENTS.md"
  fi
}

check_links() {
  local link target
  while read -r link target; do
    link_points_to "$ATELIER_ROOT/$link" "$target" ||
      report "missing link $link -> $target (or it is something else)"
  done < <(expected_links)
  for link in "$ATELIER_ROOT"/.claude/rules/* "$ATELIER_ROOT"/.cursor/rules/*; do
    if [ -L "$link" ] && [ ! -e "$link" ]; then
      report "broken link: ${link#"$ATELIER_ROOT"/}"
    fi
  done
}

frontmatter() {
  awk 'NR == 1 { if ($0 != "---") exit; next } /^---$/ { exit } { print }' "$1"
}

frontmatter_value() {
  frontmatter "$1" | sed -n "s/^$2:[[:space:]]*//p" | tr -d "\"'"
}

paths_as_list() {
  frontmatter "$1" |
    awk '/^paths:/ { inside = 1; next } inside && /^[[:space:]]*- / { sub(/^[[:space:]]*- /, ""); print; next } { inside = 0 }' |
    tr -d "\"'" | paste -sd, -
}

# Claude Code reads `paths` and Cursor reads `globs`: they must match.
check_rules() {
  local rule
  for rule in "$ATELIER_ROOT"/rules/*.md; do
    [ -f "$rule" ] || continue
    [ "$(frontmatter_value "$rule" globs)" = "$(paths_as_list "$rule")" ] ||
      report "${rule#"$ATELIER_ROOT"/}: 'globs' and 'paths' do not match"
  done
}
