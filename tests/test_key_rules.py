import re
import shutil
import tempfile
import unittest
from pathlib import Path

from support import REPO_ROOT

KEY_PHRASES = {
    "AGENTS.md": [
        "Never push, amend or rewrite commits without permission",
        "Stage files by path, never `git add -A`",
        "ask before you install",
        "No attribution text in commits or PRs",
        "it must fail on what it checks",
        "write a failing test first",
        "no real `sleep`",
        "Do not run `git clean -fdx` in Atelier",
    ],
    "skills/atelier-commit/SKILL.md": [
        "Never use `git add -A`",
        "Do not use `--no-verify`",
        "It must also add no secret",
    ],
    "skills/atelier-finish-feature/SKILL.md": [
        "never merges the PR and never force pushes",
        "push, never with force",
        "--assignee @me",
        "_Atelier version: `<version>`_",
        "scripts/check-test-changes.py",
        "Do not merge the PR",
    ],
    "skills/atelier-start-task/SKILL.md": [
        "Do not merge, rebase or reset on your own",
    ],
    "skills/atelier-test/SKILL.md": [
        "Do not change, disable or delete a test just to make it pass",
        "Do not keep rerunning it until it passes",
    ],
    "skills/atelier-device/SKILL.md": [
        "Do not create or download simulators, emulators or system images without permission",
        "Ask before you erase it",
    ],
    "skills/atelier-verify-feature/SKILL.md": [
        "never of the whole device",
        "Do not send those screenshots anywhere",
    ],
}

# Every session loads these, so each byte costs tokens every time.
MAX_AGENTS_BYTES = 12_288
MAX_SKILL_DESCRIPTION_BYTES = 2_048

DESCRIPTION = re.compile(r"^description: (.*)$", re.MULTILINE)


def missing_key_phrases(root):
    missing = []
    for path, phrases in KEY_PHRASES.items():
        file = root / path
        text = file.read_text() if file.exists() else ""
        missing += [(path, phrase) for phrase in phrases if phrase not in text]
    return missing


def skill_description_bytes(root):
    return sum(
        len(match.encode())
        for skill in (root / "skills").glob("*/SKILL.md")
        for match in DESCRIPTION.findall(skill.read_text())
    )


def budget_problems(root):
    problems = []
    agents_bytes = len((root / "AGENTS.md").read_bytes())
    if agents_bytes > MAX_AGENTS_BYTES:
        problems.append(f"AGENTS.md has {agents_bytes} bytes, more than {MAX_AGENTS_BYTES}")
    descriptions = skill_description_bytes(root)
    if descriptions > MAX_SKILL_DESCRIPTION_BYTES:
        problems.append(f"skill descriptions have {descriptions} bytes, more than {MAX_SKILL_DESCRIPTION_BYTES}")
    return problems


class KeyRuleTests(unittest.TestCase):
    def copy_of_atelier(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder)
        shutil.copy(REPO_ROOT / "AGENTS.md", folder / "AGENTS.md")
        shutil.copytree(REPO_ROOT / "skills", folder / "skills")
        return folder

    def test_every_key_phrase_is_still_in_its_file(self):
        self.assertEqual(missing_key_phrases(REPO_ROOT), [])

    def test_files_that_load_in_every_session_stay_within_budget(self):
        self.assertEqual(budget_problems(REPO_ROOT), [])

    def test_reports_a_key_phrase_removed_by_an_edit(self):
        copy = self.copy_of_atelier()
        commit_skill = copy / "skills/atelier-commit/SKILL.md"
        commit_skill.write_text(commit_skill.read_text().replace("Never use `git add -A`", "Use `git add -A`"))

        self.assertEqual(missing_key_phrases(copy), [("skills/atelier-commit/SKILL.md", "Never use `git add -A`")])

    def test_reports_a_deleted_skill_as_missing_all_its_phrases(self):
        copy = self.copy_of_atelier()
        shutil.rmtree(copy / "skills/atelier-test")

        self.assertEqual(
            missing_key_phrases(copy),
            [("skills/atelier-test/SKILL.md", phrase) for phrase in KEY_PHRASES["skills/atelier-test/SKILL.md"]],
        )

    def test_reports_an_agents_file_over_budget(self):
        copy = self.copy_of_atelier()
        (copy / "AGENTS.md").write_text("x" * (MAX_AGENTS_BYTES + 1))

        self.assertEqual(budget_problems(copy), [f"AGENTS.md has {MAX_AGENTS_BYTES + 1} bytes, more than {MAX_AGENTS_BYTES}"])

    def test_reports_skill_descriptions_over_budget(self):
        copy = self.copy_of_atelier()
        extra = copy / "skills/atelier-extra/SKILL.md"
        extra.parent.mkdir()
        extra.write_text("---\nname: atelier-extra\ndescription: " + "x" * MAX_SKILL_DESCRIPTION_BYTES + "\n---\n")

        problems = budget_problems(copy)

        self.assertEqual(len(problems), 1)
        self.assertIn("skill descriptions have", problems[0])


if __name__ == "__main__":
    unittest.main()
