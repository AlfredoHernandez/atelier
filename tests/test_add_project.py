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

    def test_writes_a_draft_agents_file_for_a_project_without_one(self):
        result = self.add(self.make_remote(files={"Package.swift": "// swift-tools-version:6.0\n"}))

        self.assertEqual(result.returncode, 0, result.stderr)
        draft = (self.root / "repositories/demo/AGENTS.md").read_text()
        self.assertIn("## Project commands\n\n- Platform: ios\n- Build: `swift build`\n", draft)
        self.assertEqual(
            result.stderr,
            "warning: the project has no AGENTS.md. A draft is in repositories/demo/AGENTS.md: its commands are "
            "guesses, so review each line, then commit it in the project. Its format is in docs/project-commands.md, "
            "and 'atelier check-project demo' checks it\n",
        )

    def test_leaves_the_draft_out_of_the_commits_of_the_project(self):
        self.add(self.make_remote())

        status = self.git("-C", str(self.root / "repositories/demo"), "status", "--porcelain")

        self.assertEqual(status, "?? AGENTS.md")

    def test_keeps_the_agents_file_that_a_project_has(self):
        self.add(self.make_remote(files={"AGENTS.md": "# Demo\n", "Package.swift": ""}))

        self.assertEqual((self.root / "repositories/demo/AGENTS.md").read_text(), "# Demo\n")

    def test_still_adds_the_project_when_the_draft_cannot_be_written(self):
        (self.root / "scripts/draft-agents.py").write_text("#!/bin/sh\nexit 2\n")

        result = self.add(self.make_remote())

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.root / "repositories/demo/AGENTS.md").exists())
        self.assertIn("the project has no AGENTS.md; create it before editing code", result.stderr)
        self.assertEqual([entry["name"] for entry in self.read_registry()], ["demo"])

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

    def test_rejects_a_registered_remote_written_in_another_form(self):
        local = "https://127.0.0.1:443/Org/App.git"
        for registered, added in (
            ("git@127.0.0.1:Org/App.git", local),
            ("ssh://git@127.0.0.1/Org/App.git", local),
            ("ssh://git@127.0.0.1:22/Org/App", local),
            ("https://user@127.0.0.1/Org/App/", local),
            ("http://127.0.0.1:80/Org/App", "http://127.0.0.1/Org/App.git"),
            ("https://127.0.0.1:1/Org/App", "https://127.0.0.1:1/Org/App.git"),
            ("git@EXAMPLE.INVALID:Org/App.git", "https://example.invalid/Org/App"),
        ):
            with self.subTest(registered=registered):
                entry = {"name": "app", "remote": registered, "path": "repositories/app", "default_branch": "main"}
                self.write_registry([entry])

                result = self.add(added, "--name", "copy")

                self.assertNotEqual(result.returncode, 0)
                self.assertIn("already has this remote as 'app'", result.stderr)
                self.assertEqual(self.read_registry(), [entry])

    def test_rejects_a_registered_local_remote_written_as_a_file_url(self):
        remote = self.make_remote("demo")
        self.add(remote)

        result = self.add("file://" + remote, "--name", "copy")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("already has this remote as 'demo'", result.stderr)
        self.assertFalse((self.root / "repositories/copy").exists())

    def test_adds_another_project_of_the_same_host(self):
        entry = {"name": "app", "remote": "git@127.0.0.1:Org/App.git", "path": "repositories/app", "default_branch": "main"}
        self.write_registry([entry])

        result = self.add("https://127.0.0.1:1/Org/Other.git")

        self.assertIn("could not clone", result.stderr)

    def test_rejects_a_registered_remote_with_a_port_that_is_not_of_the_web(self):
        for registered, added in (
            ("ssh://git@127.0.0.1:2222/o/app.git", "https://127.0.0.1/o/app.git"),
            ("ssh://git@127.0.0.1:2222/o/app.git", "http://127.0.0.1:1/o/app.git"),
            ("https://127.0.0.1:1/o/app.git", "ssh://git@127.0.0.1:2222/o/app"),
        ):
            with self.subTest(registered=registered, added=added):
                entry = {"name": "app", "remote": registered, "path": "repositories/app", "default_branch": "main"}
                self.write_registry([entry])

                result = self.add(added, "--name", "copy")

                self.assertIn("already has this remote as 'app'", result.stderr)

    def test_adds_the_same_path_on_another_port_of_the_host(self):
        for registered in ("http://127.0.0.1:2/o/app.git", "http://127.0.0.1/o/app.git", "https://127.0.0.1:8443/o/app"):
            with self.subTest(registered=registered):
                entry = {"name": "app", "remote": registered, "path": "repositories/app", "default_branch": "main"}
                self.write_registry([entry])

                result = self.add("http://127.0.0.1:1/o/app.git", "--name", "copy")

                self.assertIn("could not clone", result.stderr)

    def test_refuses_a_remote_with_a_token_as_its_user_and_never_prints_it(self):
        for prefix in ("ghp_", "gho_", "ghu_", "ghs_", "github_pat_", "glpat-"):
            with self.subTest(prefix=prefix):
                result = self.add(f"https://{prefix}SECRETTOKEN@127.0.0.1:1/org/app.git")

                self.assertNotEqual(result.returncode, 0)
                self.assertIn("token", result.stderr)
                self.assertNotIn("SECRETTOKEN", result.stdout + result.stderr)
                self.assertEqual(self.read_registry(), [])

    def test_accepts_a_remote_with_a_user_and_does_not_print_the_user(self):
        result = self.add("https://SOMEUSER@127.0.0.1:1/org/app.git")

        self.assertIn("could not clone 'https://127.0.0.1:1/org/app.git'", result.stderr)
        self.assertNotIn("SOMEUSER", result.stdout + result.stderr)

    def test_refuses_a_remote_with_a_password_and_never_prints_it(self):
        for remote in ("https://user:SECRET@127.0.0.1:1/org/app.git", "ssh://user:SECRET@127.0.0.1:1/org/app.git"):
            with self.subTest(remote=remote):
                result = self.add(remote)

                self.assertNotEqual(result.returncode, 0)
                self.assertIn("password", result.stderr)
                self.assertNotIn("SECRET", result.stdout + result.stderr)
                self.assertEqual(self.read_registry(), [])

    def test_resolves_a_relative_local_remote_from_this_folder_with_cdpath_set(self):
        remote = self.make_remote("demo")
        (self.tmp / "elsewhere/remotes/demo.git").mkdir(parents=True)
        self.env["CDPATH"] = str(self.tmp / "elsewhere")

        result = self.add("remotes/demo.git")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.read_registry()[0]["remote"], remote)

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
