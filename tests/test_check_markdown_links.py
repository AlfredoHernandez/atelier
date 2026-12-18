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

    def test_a_path_that_starts_with_a_slash_starts_at_the_root_of_the_project(self):
        self.assert_broken(
            {"docs/a.md": "[ok](/docs/b.md)\n[gone](/b.md)\n", "docs/b.md": "# B\n"},
            "docs/a.md:2: missing file: /b.md",
        )

    def test_ignores_the_query_of_a_link(self):
        self.assert_clean({"README.md": "![shot](shot.png?raw=true) [a](a.md?plain=1#a)\n", "shot.png": "", "a.md": "# A\n"})

    def test_an_escaped_hash_is_part_of_the_file_name(self):
        self.assert_clean({"README.md": "[c](C%23.md)\n", "C#.md": "# C\n"})

    def test_reads_a_path_with_parentheses(self):
        self.assert_clean({"README.md": "[a](a_(b).md)\n", "a_(b).md": "# A\n"})

    def test_heading_links_leave_out_emphasis_and_tags_but_keep_code(self):
        self.assert_clean({
            "README.md": "# A _Helpful_ one\n## New <sup>beta</sup>\n## `_private_` API\n## `List<String>` type\n## A snake_case name\n"
            "  ## Indented\n\n"
            "[1](#a-helpful-one) [2](#new-beta) [3](#_private_-api) [4](#liststring-type) [5](#a-snake_case-name) [6](#indented)\n"
        })

    def test_accepts_custom_anchors_and_the_top_of_the_page(self):
        self.assert_clean({"README.md": '<a name="one"></a>\n<a id="two"></a>\n\n[1](#one) [2](#two) [up](#top)\n'})

    def test_reads_what_follows_a_fence_in_a_list(self):
        self.assert_broken(
            {"README.md": "- ```bash\n  # no\n  ```\n\n## After\n\n[ok](#after)\n[x](gone.md)\n"},
            "README.md:8: missing file: gone.md",
        )

    def test_a_line_that_starts_with_inline_code_opens_no_fence(self):
        self.assert_broken({"README.md": "```code``` is inline\n\n[x](gone.md)\n"}, "README.md:3: missing file: gone.md")

    def test_ignores_links_inside_a_quoted_fence(self):
        self.assert_clean({"README.md": "> ```\n> [x](gone.md)\n> ```\n"})

    def test_ignores_links_in_html_comments_and_escaped_brackets(self):
        self.assert_broken(
            {"README.md": "<!-- [x](gone.md)\n[y](gone.md) -->\n\\[x\\](gone.md)\n[z](gone.md)\n"},
            "README.md:4: missing file: gone.md",
        )

    def test_a_comment_marker_inside_code_opens_no_comment(self):
        self.assert_broken(
            {"README.md": "`<!--` opens it.\n\n```\n<!--\n```\n\n## Middle\n\n[b](gone.md)\n\n`-->` closes it. [m](#middle)\n"},
            "README.md:9: missing file: gone.md",
        )

    def test_a_quoted_fence_does_not_close_the_fence_around_it(self):
        self.assert_broken(
            {"README.md": "```markdown\n> ```\n> [x](sample.md)\n> ```\n```\n\n## After\n\n[ok](#after) [b](gone.md)\n"},
            "README.md:9: missing file: gone.md",
        )

    def test_heading_links_keep_an_underscore_that_is_not_emphasis(self):
        self.assert_clean({"README.md": "## The _private field\n\n## TEST_ here\n\n[1](#the-_private-field) [2](#test_-here)\n"})

    def test_checks_a_linked_markdown_file_only_at_its_real_path(self):
        self.track({"docs/b.md": "# B\n", "rules/a.md": "[b](../docs/b.md)\n"})
        link = self.project / ".tool" / "rules" / "a.md"
        link.parent.mkdir(parents=True)
        link.symlink_to("../../rules/a.md")
        self.git("-C", str(self.project), "add", ".tool")

        self.assertEqual(self.check().returncode, 0)

    def test_reports_a_link_to_a_tracked_file_that_was_deleted(self):
        self.track({"README.md": "[a](a.md)\n", "a.md": "# A\n"})
        (self.project / "a.md").unlink()

        self.assertEqual(self.check().stdout, "README.md:1: missing file: a.md\n")

    def test_cannot_run_outside_a_git_repository(self):
        result = self.run_script(SCRIPT, str(self.home))

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_cannot_run_without_a_project(self):
        self.assertEqual(self.run_script(SCRIPT).returncode, 2)


if __name__ == "__main__":
    unittest.main()
