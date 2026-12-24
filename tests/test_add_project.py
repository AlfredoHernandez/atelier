import unittest

from support import WorkspaceTestCase


class AddProjectTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts")
        self.write_registry([])

    def add(self, *args):
        return self.run_script("add-project.sh", *args)

    def test_clones_and_registers_using_the_remote_name(self):
        remote = self.make_remote("demo")

        result = self.add(remote)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.root / "repositories/demo/README.md").is_file())
        self.assertEqual(
            self.read_registry(),
            [{"name": "demo", "remote": remote, "path": "repositories/demo", "default_branch": "main"}],
        )

    def test_accepts_a_custom_name(self):
        result = self.add(self.make_remote("demo"), "--name", "other")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.read_registry()[0]["path"], "repositories/other")

    def test_records_a_default_branch_that_is_not_main(self):
        result = self.add(self.make_remote(branch="develop"))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.read_registry()[0]["default_branch"], "develop")

    def test_records_a_relative_local_remote_as_an_absolute_path(self):
        remote = self.make_remote("demo")

        result = self.add("remotes/demo.git")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.read_registry()[0]["remote"], remote)
        origin = self.git("-C", str(self.root / "repositories/demo"), "remote", "get-url", "origin")
        self.assertEqual(origin, remote)

    def test_keeps_existing_entries(self):
        self.add(self.make_remote("first"))

        self.add(self.make_remote("second"))

        self.assertEqual([entry["name"] for entry in self.read_registry()], ["first", "second"])

    def test_warns_when_the_project_has_no_agents_file(self):
        result = self.add(self.make_remote())

        self.assertIn("AGENTS.md", result.stderr)

    def test_does_not_warn_when_the_project_has_an_agents_file(self):
        result = self.add(self.make_remote(files={"AGENTS.md": "# Demo\n"}))

        self.assertNotIn("AGENTS.md", result.stderr)

    def test_offers_to_index_the_project_when_codegraph_is_installed(self):
        self.set_codegraph_installed(True)

        result = self.add(self.make_remote("demo"))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("codegraph init repositories/demo", result.stdout)
        self.assertFalse((self.root / "repositories/demo/.codegraph").exists())

    def test_keeps_a_future_codegraph_index_out_of_git(self):
        self.set_codegraph_installed(True)

        self.add(self.make_remote("demo"))

        self.git("-C", str(self.root / "repositories/demo"), "check-ignore", "-q", ".codegraph/.gitignore")

    def test_does_not_mention_codegraph_when_it_is_not_installed(self):
        self.set_codegraph_installed(False)

        result = self.add(self.make_remote("demo"))

        self.assertNotIn("codegraph", result.stdout + result.stderr)

    def test_does_not_overwrite_an_existing_folder(self):
        existing = self.root / "repositories/demo"
        existing.mkdir(parents=True)
        (existing / "keep.txt").write_text("mine")

        result = self.add(self.make_remote("demo"))

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual([item.name for item in existing.iterdir()], ["keep.txt"])
        self.assertEqual(self.read_registry(), [])

    def test_does_not_replace_a_dangling_symlink(self):
        (self.root / "repositories").mkdir()
        (self.root / "repositories/demo").symlink_to(self.tmp / "outside")

        result = self.add(self.make_remote("demo"))

        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.tmp / "outside").exists())

    def test_rejects_a_registered_name(self):
        self.write_registry([{"name": "demo", "remote": "x", "path": "repositories/demo", "default_branch": "main"}])

        result = self.add(self.make_remote("demo"))

        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "repositories/demo").exists())

    def test_rejects_a_registered_remote(self):
        remote = self.make_remote("demo")
        self.add(remote)

        result = self.add(remote, "--name", "copy")

        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "repositories/copy").exists())

    def test_rejects_names_that_could_leave_the_repositories_folder(self):
        remote = self.make_remote()
        for name in ["..", ".", "../escape", "a/b", "-flag", ".hidden", "a b", "ok\n../escape"]:
            with self.subTest(name=name):
                result = self.add(remote, "--name", name)

                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.read_registry(), [])

    def test_requires_setup_to_have_created_the_registry(self):
        self.registry_path.unlink()

        result = self.add(self.make_remote())

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("setup.sh", result.stderr)
        self.assertFalse((self.root / "repositories/demo").exists())

    def test_does_not_clone_when_the_registry_is_invalid(self):
        empty_field = '{"repositories": [{"name": "a", "remote": "", "path": "p", "default_branch": "main"}]}'
        for content in ["not json", "{}", '{"repositories": {}}', "", empty_field]:
            with self.subTest(content=content):
                self.registry_path.write_text(content)

                result = self.add(self.make_remote("demo" + str(len(content))))

                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.registry_path.read_text(), content)
                self.assertFalse((self.root / "repositories").exists())

    def test_registers_nothing_when_the_clone_fails(self):
        result = self.add(str(self.tmp / "missing.git"))

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.read_registry(), [])

    def test_registers_nothing_when_the_remote_has_no_default_branch(self):
        remote = self.make_remote("demo")
        commit = self.git("-C", remote, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "On no branch")
        self.git("-C", remote, "update-ref", "--no-deref", "HEAD", commit)

        result = self.add(remote)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("default branch", result.stderr)
        self.assertEqual(self.read_registry(), [])
        self.assertFalse((self.root / "repositories/demo").exists())

    def test_registers_nothing_when_the_default_branch_of_the_remote_is_gone(self):
        remote = self.make_remote("demo", branch="develop")
        self.git("-C", remote, "symbolic-ref", "HEAD", "refs/heads/gone")

        result = self.add(remote)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("default branch", result.stderr)
        self.assertEqual(self.read_registry(), [])
        self.assertFalse((self.root / "repositories/demo").exists())

    def test_registers_an_empty_remote_with_the_branch_that_it_names(self):
        remote = self.tmp / "remotes" / "empty.git"
        self.git("init", "-q", "--bare", "-b", "trunk", str(remote))

        result = self.add(str(remote))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.read_registry()[0]["default_branch"], "trunk")

    def test_fails_with_usage_without_a_remote(self):
        for args in [[], ["--name", "demo"], ["one", "two"], ["one", "--name"]]:
            with self.subTest(args=args):
                result = self.add(*args)

                self.assertEqual(result.returncode, 2)
                self.assertIn("Usage:", result.stderr)


if __name__ == "__main__":
    unittest.main()
