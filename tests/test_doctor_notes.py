import unittest

from test_doctor import DoctorFixture


class DoctorNotesTests(DoctorFixture):
    def setUp(self):
        super().setUp()
        self.add_project(files={"AGENTS.md": "# Demo\n", "pay now.swift": "let a = 1\n", "other.txt": "a\n"})
        self.project = self.root / "repositories/demo"
        self.other_clone = self.tmp / "other-clone"
        self.git("clone", "-q", self.git("-C", str(self.project), "remote", "get-url", "origin"), str(self.other_clone))
        for path in ["app/[id]/p.ts", "app/i/p.ts"]:
            (self.other_clone / path).parent.mkdir(parents=True)
            self.change_on_origin(path, "first\n")
        self.read_commit = self.git("-C", str(self.project), "rev-parse", "origin/main")

    def note(self, *sources, path="parity-pay.md"):
        lines = "".join(f"  - {source}\n" for source in sources)
        self.write(f"memories/knowledge/demo/{path}", f"---\nsources:\n{lines}---\n\n# Payments\n")

    def push_change(self, path, text="changed\n", branch="main"):
        (self.other_clone / path).write_text(text)
        self.git("-C", str(self.other_clone), "--literal-pathspecs", "add", path)
        self.git("-C", str(self.other_clone), "commit", "-q", "--no-verify", "-m", "Change")
        self.git("-C", str(self.other_clone), "push", "-q", "origin", branch)

    def change_on_origin(self, path, text="changed\n"):
        self.push_change(path, text)
        self.git("-C", str(self.project), "fetch", "-q")

    def assert_cannot_check(self, source):
        self.note(source)
        self.assertIn(f"parity-pay.md: cannot check the source '{source}'", self.assert_healthy().stderr)

    def test_warns_when_a_file_that_a_note_read_has_changed(self):
        self.note(f"demo {self.read_commit} pay now.swift")
        self.change_on_origin("pay now.swift")

        self.assertIn(
            "memories/knowledge/demo/parity-pay.md may be out of date: "
            f"pay now.swift changed in demo since {self.read_commit}",
            self.assert_healthy().stderr,
        )

    def test_does_not_warn_when_only_other_files_changed(self):
        self.note(f"demo {self.read_commit} pay now.swift")
        self.change_on_origin("other.txt")

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_never_fetches(self):
        self.note(f"demo {self.read_commit} pay now.swift")
        self.push_change("pay now.swift")

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_a_folder_covers_the_files_inside_it(self):
        self.note(f"demo {self.read_commit} app")
        self.change_on_origin("app/i/p.ts")

        self.assertIn("parity-pay.md may be out of date", self.assert_healthy().stderr)

    def test_reads_notes_in_subfolders(self):
        self.note(f"demo {self.read_commit} other.txt", path="verify/report.md")
        self.change_on_origin("other.txt")

        self.assertIn("demo/verify/report.md may be out of date", self.assert_healthy().stderr)

    def test_a_path_is_not_a_pattern(self):
        self.note(f"demo {self.read_commit} app/[id]/p.ts")
        self.change_on_origin("app/i/p.ts")

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_ignores_what_is_not_in_sources(self):
        self.write("memories/knowledge/demo/free.md", "# Free text\n\nsources:\n  - demo gone x\n")
        self.write("memories/knowledge/demo/tags.md", f"---\nsources:\n  - demo {self.read_commit} other.txt\ntags:\n  - gone\n---\n")

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_skips_blank_lines_and_comments_in_the_list(self):
        self.write(
            "memories/knowledge/demo/spaced.md",
            f"---\nsources:\n\n  # iOS\n  - demo {self.read_commit} other.txt\n---\n",
        )
        self.change_on_origin("other.txt")

        self.assertIn("spaced.md may be out of date", self.assert_healthy().stderr)

    def test_warns_when_it_cannot_check_a_source(self):
        self.note("gone abc1234 a.swift", f"demo {'0' * 40} a.swift", "demo")

        errors = self.assert_healthy().stderr
        self.assertIn("parity-pay.md: cannot check the source 'gone abc1234 a.swift'", errors)
        self.assertIn(f"parity-pay.md: cannot check the source 'demo {'0' * 40} a.swift'", errors)
        self.assertIn("parity-pay.md: cannot check the source 'demo'", errors)

    def test_warns_when_the_path_was_not_there(self):
        self.assert_cannot_check(f"demo {self.read_commit} pay now.swift:12")

    def test_warns_when_the_commit_is_a_name_that_moves(self):
        self.assert_cannot_check("demo HEAD other.txt")

    def test_compares_with_the_default_branch_of_the_project(self):
        self.note(f"demo {self.read_commit} other.txt")
        self.git("-C", str(self.other_clone), "switch", "-q", "-c", "trunk")
        self.push_change("other.txt", branch="trunk")
        self.git("-C", str(self.project), "fetch", "-q")
        self.git("-C", str(self.project), "remote", "set-head", "origin", "trunk")
        self.write_registry([dict(entry, default_branch="trunk") for entry in self.read_registry()])

        self.assertIn("parity-pay.md may be out of date", self.assert_healthy().stderr)

    def test_never_passes_an_option_to_git(self):
        kept = self.tmp / "kept.txt"
        kept.write_text("keep me\n")

        self.assert_cannot_check(f"demo --output={kept} other.txt")

        self.assertEqual(kept.read_text(), "keep me\n")


if __name__ == "__main__":
    unittest.main()
