import json
import subprocess
import unittest

from support import REPO_ROOT, WorkspaceTestCase

ROLES = json.loads((REPO_ROOT / "config/roles.json").read_text())["roles"]


class ChooseRolesTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install(
            "scripts", "setup.sh", "config/repositories.template.json", "config/roles.json", "config/hooks", "hooks"
        )
        (self.root / "skills").mkdir()

    @property
    def roles_path(self):
        return self.root / "config/roles.local.json"

    def setup_with(self, *args, answers=""):
        return subprocess.run(
            [str(self.root / "setup.sh"), *args],
            cwd=str(self.tmp),
            env=self.env,
            input=answers,
            capture_output=True,
            text=True,
        )

    def choose(self, **chosen):
        answers = [chosen.get(role.replace("-", "_"), "") for role in ROLES]
        return self.setup_with("--choose", answers="".join(answer + "\n" for answer in answers))

    def write_roles(self, content):
        self.roles_path.parent.mkdir(parents=True, exist_ok=True)
        self.roles_path.write_text(content)

    def read_roles(self):
        return json.loads(self.roles_path.read_text())

    def define_agent(self, name):
        folder = self.home / ".claude/agents"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / (name + ".md")).write_text("---\nname: " + name + "\n---\n")

    def test_plain_setup_asks_nothing_and_creates_no_roles_file(self):
        result = self.setup_with(answers="my-reviewer\n")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("code-review", result.stdout)
        self.assertFalse(self.roles_path.exists())

    def test_asks_every_role_and_shows_the_default(self):
        result = self.choose()

        self.assertEqual(result.returncode, 0, result.stderr)
        for role in ROLES:
            with self.subTest(role=role):
                self.assertIn(role + " [atelier-" + role + "]", result.stdout)

    def test_also_does_the_normal_setup(self):
        self.choose()

        self.assertTrue((self.root / "config/repositories.local.json").is_file())

    def test_creates_no_file_when_every_default_is_kept(self):
        self.choose()

        self.assertFalse(self.roles_path.exists())

    def test_saves_only_the_replacements(self):
        self.define_agent("my-reviewer")

        result = self.choose(code_review="my-reviewer", babysit="my-plugin:babysit")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.read_roles(), {"roles": {"code-review": "my-reviewer", "babysit": "my-plugin:babysit"}}
        )

    def test_saves_a_normal_file_and_leaves_no_temporary_one(self):
        self.choose(code_review="my-reviewer")

        self.assertEqual(self.roles_path.stat().st_mode & 0o777, 0o644)
        self.assertEqual(list(self.roles_path.parent.glob("roles.local.json.*")), [])

    def test_warns_about_a_replacement_it_cannot_find(self):
        result = self.choose(swift_docs="nobody")

        self.assertIn("nobody", result.stderr)
        self.assertEqual(self.read_roles(), {"roles": {"swift-docs": "nobody"}})

    def test_offers_the_current_choice_and_keeps_it_on_enter(self):
        self.write_roles('{"roles": {"code-review": "my-reviewer"}}')

        result = self.choose()

        self.assertIn("code-review [my-reviewer]", result.stdout)
        self.assertEqual(self.read_roles(), {"roles": {"code-review": "my-reviewer"}})

    def test_goes_back_to_the_default_when_its_name_is_typed(self):
        self.write_roles('{"roles": {"code-review": "my-reviewer"}}')

        self.choose(code_review="atelier-code-review")

        self.assertEqual(self.read_roles(), {"roles": {}})

    def test_keeps_other_content_of_the_file(self):
        self.write_roles('{"roles": {"typo": "x"}, "note": "mine"}')

        self.choose(code_review="my-reviewer")

        self.assertEqual(
            self.read_roles(), {"roles": {"typo": "x", "code-review": "my-reviewer"}, "note": "mine"}
        )

    def test_asks_again_after_a_name_that_is_not_valid(self):
        answers = "two words\nmy-reviewer\n" + "\n" * (len(ROLES) - 1)

        result = self.setup_with("--choose", answers=answers)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("two words", result.stderr)
        self.assertEqual(self.read_roles(), {"roles": {"code-review": "my-reviewer"}})

    def test_changes_nothing_if_the_answers_stop_early(self):
        result = self.setup_with("--choose", answers="my-reviewer\n")

        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.roles_path.exists())

    def test_does_not_overwrite_a_file_that_is_not_valid(self):
        self.write_roles("not json")

        result = self.choose(code_review="my-reviewer")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.roles_path.read_text(), "not json")

    def test_does_not_replace_a_linked_roles_file(self):
        shared = self.tmp / "shared.json"
        shared.write_text('{"roles": {}}')
        self.roles_path.parent.mkdir(parents=True, exist_ok=True)
        self.roles_path.symlink_to(shared)

        result = self.choose(code_review="my-reviewer")

        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(self.roles_path.is_symlink())
        self.assertEqual(shared.read_text(), '{"roles": {}}')

    def test_rejects_an_unknown_option(self):
        result = self.setup_with("--chose")

        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "repositories").exists())


if __name__ == "__main__":
    unittest.main()
