#!/usr/bin/env bash
set -euo pipefail
# shellcheck source=scripts/lib.sh
. "$(dirname "$0")/lib.sh"
# shellcheck source=scripts/hooks-config.sh
. "$(dirname "$0")/hooks-config.sh"
# shellcheck source=scripts/roles.sh
. "$(dirname "$0")/roles.sh"
# shellcheck source=scripts/checks/hooks.sh
. "$(dirname "$0")/checks/hooks.sh"
# shellcheck source=scripts/checks/instructions.sh
. "$(dirname "$0")/checks/instructions.sh"
# shellcheck source=scripts/checks/skills.sh
. "$(dirname "$0")/checks/skills.sh"
# shellcheck source=scripts/install-agents.sh
. "$(dirname "$0")/install-agents.sh"
# shellcheck source=scripts/checks/installed-agents.sh
. "$(dirname "$0")/checks/installed-agents.sh"
# shellcheck source=scripts/checks/agents.sh
. "$(dirname "$0")/checks/agents.sh"
# shellcheck source=scripts/checks/projects.sh
. "$(dirname "$0")/checks/projects.sh"
# shellcheck source=scripts/checks/codegraph.sh
. "$(dirname "$0")/checks/codegraph.sh"
# shellcheck source=scripts/checks/optional-tools.sh
. "$(dirname "$0")/checks/optional-tools.sh"
# shellcheck source=scripts/checks/notes.sh
. "$(dirname "$0")/checks/notes.sh"
# shellcheck source=scripts/checks/backup.sh
. "$(dirname "$0")/checks/backup.sh"
# shellcheck source=scripts/checks/roles.sh
. "$(dirname "$0")/checks/roles.sh"
# shellcheck source=scripts/swift-hook-install.sh
. "$(dirname "$0")/swift-hook-install.sh"
# shellcheck source=scripts/checks/swift-hook.sh
. "$(dirname "$0")/checks/swift-hook.sh"

errors=0

report() {
  printf 'error: %s\n' "$*" >&2
  errors=$((errors + 1))
}

require_tool git
require_tool jq
require_tool python3
check_instructions
check_links
check_rules
check_skills
check_projects
check_swift_hooks
check_roles
check_agents
check_installed_agents
check_hook_configs
check_hooks_are_on
check_hook_runner
check_codegraph
check_optional_tools
check_notes
check_backup

if [ "$errors" -gt 0 ]; then
  echo "Problems found: $errors" >&2
  exit 1
fi
echo "All good"
