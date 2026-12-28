import os
import unittest

from test_doctor import DoctorFixture

MEMORY = "memories/knowledge/demo/MEMORY.md"
TODAY = "2026-01-31"


class DoctorMemoryTests(DoctorFixture):
    def setUp(self):
        super().setUp()
        self.add_project(files={"AGENTS.md": "# Demo\n"})

    def memory(self, lines):
        self.write(MEMORY, "line\n" * lines)

    def handoff(self, frontmatter, name="handoff-pay.md"):
        self.write(f"memories/knowledge/demo/{name}", f"---\n{frontmatter}---\n\n# Payments\n")

    def test_warns_when_a_memory_is_longer_than_the_limit(self):
        self.memory(81)

        self.assertIn(f"{MEMORY} has 81 lines: keep it to 80 or fewer", self.assert_healthy().stderr)

    def test_accepts_a_memory_as_long_as_the_limit(self):
        self.memory(80)

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_does_not_limit_the_other_notes(self):
        self.write("memories/knowledge/demo/pending.md", "line\n" * 200)

        self.assertEqual(self.assert_healthy().stderr, "")

    def set_today(self):
        tools = self.tmp / "clock"
        tools.mkdir()
        command = tools / "date"
        command.write_text(f'#!/bin/sh\n[ "$1" = "+%F" ] && echo {TODAY} || exec /bin/date "$@"\n')
        command.chmod(0o755)
        self.env["PATH"] = os.pathsep.join([str(tools), self.env["PATH"]])

    def test_a_note_lasts_through_the_day_that_it_names(self):
        self.set_today()
        self.handoff(f"expires: {TODAY}\n")

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_a_note_expires_the_day_after_the_one_that_it_names(self):
        self.set_today()
        self.handoff("expires: 2026-01-30\n")

        self.assertIn("handoff-pay.md expired on 2026-01-30", self.assert_healthy().stderr)

    def test_warns_when_a_note_has_expired(self):
        self.handoff("expires: 2000-01-01\n")

        self.assertIn(
            "memories/knowledge/demo/handoff-pay.md expired on 2000-01-01: delete it",
            self.assert_healthy().stderr,
        )

    def test_does_not_warn_before_the_date(self):
        self.handoff("expires: 2999-01-01\n")

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_does_not_warn_for_a_note_with_no_date(self):
        self.handoff("sources:\n")

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_warns_when_it_cannot_read_the_date(self):
        self.handoff("expires: next week\n")

        self.assertIn("handoff-pay.md: cannot read its expires date 'next week'", self.assert_healthy().stderr)


if __name__ == "__main__":
    unittest.main()
