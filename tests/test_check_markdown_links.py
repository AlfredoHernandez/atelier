import unittest

from support import WorkspaceTestCase

SCRIPT = "check-markdown-links.py"


class CheckMarkdownLinksTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts/" + SCRIPT)
        self.project = self.tmp / "project"
        self.git("init", "-q", "-b", "main", str(self.project))

    def track(self, files):
        for path, content in files.items():
            target = self.project / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
            self.git("-C", str(self.project), "add", path)

    def check(self):
        return self.run_script(SCRIPT, str(self.project))

    def assert_clean(self, files):
        self.track(files)
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def assert_broken(self, files, *expected_lines):
        self.track(files)
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(), list(expected_lines))

    def test_accepts_links_to_files_folders_and_headings_that_exist(self):
        self.assert_clean({
            "README.md": "[a](docs/a.md) [folder](docs/) [there](docs/a.md#the-atelier-command) [here](#top)\n\n# Top\n",
            "docs/a.md": "# A\n\n## The `atelier` command\n\n[up](../README.md)\n",
        })

    def test_reports_the_file_and_line_of_a_link_to_a_missing_file(self):
        self.assert_broken(
            {"docs/a.md": "# A\n\nSee [b](b.md).\n"},
            "docs/a.md:3: missing file: b.md",
        )

    def test_reports_a_link_to_a_missing_heading(self):
        self.assert_broken(
            {"README.md": "[a](a.md#gone)\n[here](#nowhere)\n", "a.md": "# A\n"},
            "README.md:1: missing heading: a.md#gone",
            "README.md:2: missing heading: #nowhere",
        )

    def test_reports_a_link_to_a_file_that_git_does_not_track(self):
        self.track({"README.md": "[local](local.md)\n"})
        (self.project / "local.md").write_text("# Local\n")

        self.assertEqual(self.check().stdout, "README.md:1: missing file: local.md\n")

    def test_reports_a_broken_image(self):
        self.assert_broken({"README.md": "![shot](shot.png)\n"}, "README.md:1: missing file: shot.png")

    def test_reports_a_link_that_leaves_the_project(self):
        self.assert_broken({"README.md": "[out](../other.md)\n"}, "README.md:1: missing file: ../other.md")

    def test_ignores_links_to_other_sites(self):
        self.assert_clean({"README.md": "[web](https://example.com/a.md) [mail](mailto:a@example.com)\n"})

    def test_ignores_links_and_headings_inside_code(self):
        self.assert_broken(
            {"README.md": "`[x](gone.md)`\n\n```bash\n# Setup\n[y](gone.md)\n```\n\n[s](#setup)\n"},
            "README.md:8: missing heading: #setup",
        )

    def test_a_longer_fence_can_show_a_shorter_one(self):
        self.assert_clean({"README.md": "````markdown\n```\n[x](gone.md)\n```\n[y](gone.md)\n````\n"})

    def test_repeated_headings_get_a_number(self):
        self.assert_clean({"README.md": "# Run\n\n# Run\n\n[second](#run-1)\n"})

    def test_reads_names_with_spaces_and_link_titles(self):
        self.assert_clean({"README.md": '[a](my%20notes.md "Notes")\n[b](<my notes.md>)\n', "my notes.md": "# N\n"})

    def test_cannot_run_outside_a_git_repository(self):
        result = self.run_script(SCRIPT, str(self.home))

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
