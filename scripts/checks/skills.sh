# shellcheck shell=bash

relative_links_of() {
  { grep -oE '\]\([^) ]+\)' "$1" || true; } |
    sed -e 's/^](//' -e 's/)$//' -e 's/#.*//' |
    { grep -vE '^$|^[a-zA-Z][a-zA-Z+.-]*:' || true; }
}

check_skill() {
  local folder="${1%/}" skill label target
  skill="$folder/SKILL.md"
  label="skills/$(basename "$folder")"
  if [ ! -f "$skill" ]; then
    report "$label has no SKILL.md"
    return
  fi
  [ "$(frontmatter_value "$skill" name)" = "$(basename "$folder")" ] ||
    report "$label: 'name' must match the folder name"
  [ -n "$(frontmatter_value "$skill" description)" ] ||
    report "$label: 'description' is missing"
  while IFS= read -r target; do
    [ -e "$folder/$target" ] || report "$label: the link '$target' does not exist"
  done < <(relative_links_of "$skill")
}

check_skills() {
  local folder
  for folder in "$ATELIER_ROOT"/skills/*/; do
    [ -d "$folder" ] || continue
    check_skill "$folder"
  done
}
