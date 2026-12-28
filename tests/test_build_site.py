from support import WorkspaceTestCase

SCRIPT = "build-site.py"
CHANGELOG_PAGE = "<main><!-- atelier:changelog --></main>"


class BuildSiteTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts/" + SCRIPT)
        self.site = self.root / "site"
        self.site.mkdir()
        self.output = self.tmp / "out"
        self.write_page("changelog.html", CHANGELOG_PAGE)

    def write_page(self, name, text):
        page = self.site / name
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(text)

    def build(self, changelog="## 0.2.0 - 2030-01-02\n\n- Second.\n\n## 0.1.0 - 2030-01-01\n\nFirst version.\n"):
        (self.root / "CHANGELOG.md").write_text(changelog)
        return self.run_script(SCRIPT, str(self.output))

    def built(self, name="changelog.html", **build_arguments):
        result = self.build(**build_arguments)
        self.assertEqual(result.returncode, 0, result.stderr)
        return (self.output / name).read_text()

    def assert_refused(self, result, reason):
        self.assertEqual(result.returncode, 2)
        self.assertIn(reason, result.stderr)

    def test_writes_a_section_for_each_version_with_its_number_and_date(self):
        page = self.built()

        self.assertIn('<section class="release" id="v0-2-0">', page)
        self.assertIn('<h2><a href="#v0-2-0">0.2.0</a></h2>', page)
        self.assertIn('<time datetime="2030-01-02">2030-01-02</time>', page)
        self.assertLess(page.index('id="v0-2-0"'), page.index('id="v0-1-0"'))

    def test_keeps_the_rest_of_the_page_around_the_changelog(self):
        page = self.built()

        self.assertTrue(page.startswith("<main>"), page)
        self.assertTrue(page.endswith("</main>"), page)
        self.assertNotIn("atelier:changelog", page)

    def test_writes_the_entries_of_a_version_as_a_list(self):
        page = self.built(changelog="## 0.1.0 - 2030-01-01\n\n- One.\n- Two.\n")

        self.assertIn("<ul>\n<li>One.</li>\n<li>Two.</li>\n</ul>", page)

    def test_writes_text_that_is_not_a_list_as_a_paragraph(self):
        page = self.built(changelog="## 0.1.0 - 2030-01-01\n\nFirst version.\n\n- One.\n")

        self.assertIn("<p>First version.</p>\n<ul>\n<li>One.</li>\n</ul>", page)

    def test_leaves_out_the_text_before_the_first_version(self):
        page = self.built(changelog="# Changelog\n\nWhat changed.\n\n## 0.1.0 - 2030-01-01\n\n- One.\n")

        self.assertNotIn("What changed.", page)

    def test_leaves_out_an_unreleased_section_with_no_entries(self):
        page = self.built(changelog="## Unreleased\n\n## 0.1.0 - 2030-01-01\n\n- One.\n")

        self.assertNotIn("Unreleased", page)

    def test_shows_an_unreleased_section_that_has_entries_with_no_date(self):
        page = self.built(changelog="## Unreleased\n\n- Soon.\n\n## 0.1.0 - 2030-01-01\n\n- One.\n")

        self.assertIn('<section class="release" id="unreleased">', page)
        self.assertIn("<li>Soon.</li>", page)
        self.assertEqual(page.count("<time"), 1)

    def test_escapes_text_that_a_browser_would_read_as_html(self):
        page = self.built(changelog="## 0.1.0 - 2030-01-01\n\n- Put <module> & `<path>` there.\n")

        self.assertIn("<li>Put &lt;module&gt; &amp; <code>&lt;path&gt;</code> there.</li>", page)

    def test_writes_bold_text(self):
        page = self.built(changelog="## 0.1.0 - 2030-01-01\n\n- **Say where.** Add it.\n")

        self.assertIn("<li><strong>Say where.</strong> Add it.</li>", page)

    def test_points_a_link_to_a_file_of_the_repository_at_github(self):
        page = self.built(changelog="## 0.1.0 - 2030-01-01\n\n- See [Backup](docs/setup.md#backup).\n")

        self.assertIn(
            '<a href="https://github.com/AlfredoHernandez/atelier/blob/main/docs/setup.md#backup">Backup</a>', page
        )

    def test_keeps_a_link_to_another_site(self):
        page = self.built(changelog="## 0.1.0 - 2030-01-01\n\n- See [the tool](https://example.invalid/a?b=1&c=2).\n")

        self.assertIn('<a href="https://example.invalid/a?b=1&amp;c=2">the tool</a>', page)

    def test_does_not_read_a_link_or_bold_text_inside_code(self):
        page = self.built(changelog="## 0.1.0 - 2030-01-01\n\n- Written as `[text](path)` or `**x**`.\n")

        self.assertIn("<code>[text](path)</code> or <code>**x**</code>", page)

    def test_lists_a_link_to_each_version(self):
        self.write_page("versions.html", "<nav><!-- atelier:versions --></nav>")

        page = self.built("versions.html")

        self.assertEqual(page, '<nav><a href="#v0-2-0">0.2.0</a>\n<a href="#v0-1-0">0.1.0</a></nav>')

    def test_writes_the_latest_version_in_any_page(self):
        self.write_page("index.html", "<p>v<!-- atelier:version --></p>")

        page = self.built("index.html", changelog="## Unreleased\n\n- Soon.\n\n## 0.2.0 - 2030-01-02\n\n- Second.\n")

        self.assertEqual(page, "<p>v0.2.0</p>")

    def test_copies_the_other_files_as_they_are(self):
        self.write_page("assets/styles.css", "body { color: red; } /* <!-- atelier:version --> */")

        self.assertEqual(self.built("assets/styles.css"), "body { color: red; } /* <!-- atelier:version --> */")

    def test_replaces_the_files_of_an_earlier_build(self):
        self.write_page("index.html", "<main>old</main>")
        self.build()
        self.write_page("index.html", "<main>new</main>")

        self.assertEqual(self.built("index.html"), "<main>new</main>")

    def test_leaves_a_page_of_the_output_folder_that_is_not_in_the_site_as_it_is(self):
        self.output.mkdir()
        (self.output / "other.html").write_text("<p><!-- atelier:version --></p>")

        self.assertEqual(self.built("other.html"), "<p><!-- atelier:version --></p>")

    def test_refuses_a_site_where_no_page_shows_the_changelog(self):
        self.write_page("changelog.html", "<main>no placeholder</main>")

        self.assert_refused(self.build(), "<!-- atelier:changelog -->")

    def test_refuses_an_output_folder_that_contains_the_site(self):
        (self.root / "CHANGELOG.md").write_text("## 0.1.0 - 2030-01-01\n\n- One.\n")

        self.assert_refused(self.run_script(SCRIPT, str(self.root)), "contains")
        self.assertEqual((self.site / "changelog.html").read_text(), CHANGELOG_PAGE)

    def test_refuses_a_changelog_with_no_version(self):
        self.assert_refused(self.build(changelog="# Changelog\n\n## Unreleased\n"), "no version")

    def test_refuses_a_version_heading_that_it_cannot_read(self):
        result = self.build(changelog="## 0.1.0 - 2030-01-01\n\n- One.\n\n## Version two\n\n- Two.\n")

        self.assert_refused(result, "## Version two")

    def test_refuses_an_output_folder_inside_the_site(self):
        (self.root / "CHANGELOG.md").write_text("## 0.1.0 - 2030-01-01\n\n- One.\n")

        self.assert_refused(self.run_script(SCRIPT, str(self.site / "out")), "inside")

    def test_refuses_to_run_without_an_output_folder(self):
        self.assert_refused(self.run_script(SCRIPT), "usage: build-site.py <output-folder>")
