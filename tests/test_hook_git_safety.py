import unittest

import hooks_support  # noqa: F401
from atelier_hooks import git_safety
from atelier_hooks.shell import program_calls


class RepositoryWithWork:
    def loses_work_in_reset(self, target):
        return True

    def loses_files_in_clean(self, arguments):
        return True


def check_git_safety(command, **options):
    return git_safety.check_git_safety(command, repository_in=lambda directories: RepositoryWithWork(), **options)


class GitSafetyTests(unittest.TestCase):
    def assert_action(self, action, commands):
        for command in commands:
            with self.subTest(command=command):
                decision = check_git_safety(command)

                self.assertIsNotNone(decision)
                self.assertEqual(decision.action, action)

    def assert_asks(self, *commands):
        self.assert_action("ask", commands)

    def assert_stops(self, *commands):
        for command in commands:
            with self.subTest(command=command):
                decision = check_git_safety(command)

                self.assertIsNotNone(decision)
                self.assertEqual(decision.action, "deny" if " push " in command + " " else "ask")

    def assert_rejects(self, *commands):
        self.assert_action("deny", commands)

    def assert_allows(self, *commands):
        for command in commands:
            with self.subTest(command=command):
                self.assertIsNone(check_git_safety(command))

    def test_rejects_a_forced_push_that_a_word_hides(self):
        self.assert_rejects("git {push,--force} origin main")

    def test_rejects_a_forced_push(self):
        self.assert_rejects(
            "git push --force",
            "git push -f origin main",
            "git push origin main --force-with-lease",
            "git push --force-with-lease=main:abc origin",
            "git push -uf origin x",
            "git push origin +main",
            "git push origin feature/x#x +main",
            "git status#x; git push --force origin main",
        )

    def test_the_rejection_of_a_forced_push_says_who_can_run_it(self):
        reason = check_git_safety("git push --force").reason

        self.assertIn("lose work", reason)
        self.assertIn("terminal", reason)

    def test_asks_before_a_hard_reset(self):
        self.assert_asks("git reset --hard", "git reset --hard HEAD~1")

    def test_asks_before_a_forced_clean(self):
        self.assert_asks("git clean -f", "git clean -fdx", "git clean -xdf", "git clean -d --force")

    def test_the_pattern_of_an_exclude_option_is_not_read_as_flags(self):
        self.assert_asks(
            "git clean -fdx -evendor",
            "git clean -fd -ebin",
            "git clean -fde'*.log'",
            "git clean -f -e -n",
            "git clean -fe -n",
        )
        self.assert_allows("git clean -nfe vendor", "git clean -fe vendor -n")

    def test_the_pattern_of_a_long_exclude_option_is_not_read_as_flags(self):
        self.assert_asks("git clean -f -d --exclude -n", "git clean -fdx --exclude -n", "git clean -e -- -f -d")
        self.assert_allows("git clean -n --exclude -f", "git clean --exclude=-f -n", "git clean -- -f")

    def test_a_dry_run_that_another_option_undoes_is_not_a_dry_run(self):
        self.assert_rejects("git clean -n --no-dry-run -f", "git clean -fn --no-dry", "git clean --dry-run --no-d -f")

    def test_reads_a_digit_among_the_short_options(self):
        self.assert_rejects("git push -4f origin main")
        self.assert_asks("git clean -f0")

    def test_allows_a_dry_run_of_a_clean_with_its_pattern_in_a_variable(self):
        self.assert_allows('git clean -n -e "$PATTERN"', 'git clean -n --exclude "$PATTERN"', "git clean -ne$PATTERN")

    def test_a_pattern_with_an_x_does_not_make_a_clean_delete_ignored_files(self):
        for command in ("git clean -fd -ex", "git clean -fdeX"):
            with self.subTest(command=command):
                decision = check_git_safety(command, in_workspace=lambda directories: True)

                self.assertEqual(decision.action, "ask")

    def test_the_value_of_a_push_option_is_not_read_as_a_forced_push(self):
        self.assert_allows(
            "git push -ofast origin main",
            "git push -o -f origin main",
            "git push -uo f origin main",
            "git push --push-option -f origin main",
        )
        self.assert_rejects("git push -fo ci.skip origin main", "git push -o ci.skip -f origin main")

    def test_rejects_a_clean_of_ignored_files_in_the_workspace(self):
        for command in ("git clean -fdx", "git clean -xdf", "git clean -f -X", "git -C config clean -fx"):
            with self.subTest(command=command):
                decision = check_git_safety(command, in_workspace=lambda directories: True)

                self.assertEqual(decision.action, "deny")
                self.assertIn("projects", decision.reason)

    def test_asks_before_a_clean_of_ignored_files_outside_the_workspace(self):
        decision = check_git_safety("git clean -fdx", in_workspace=lambda directories: False)

        self.assertEqual(decision.action, "ask")

    def test_asks_before_a_clean_in_the_workspace_that_keeps_ignored_files(self):
        for command in ("git clean -fd", "git clean -f -e x"):
            with self.subTest(command=command):
                decision = check_git_safety(command, in_workspace=lambda directories: True)

                self.assertEqual(decision.action, "ask")

    def test_allows_a_dry_run_of_a_clean_in_the_workspace(self):
        self.assertIsNone(check_git_safety("git clean -fdx --dry-run", in_workspace=lambda directories: True))

    def test_rejects_a_clean_when_a_cd_before_it_may_not_count(self):
        def only_the_start_folder(directories):
            return directories == []

        for command in (
            "(cd repositories/demo && ls); git clean -fdx",
            "cd repositories/demo && cd - && git clean -fdx",
            "cd repositories/missing; git clean -fdx",
            'cd "$TMPDIR/x" && git clean -fdx',
        ):
            with self.subTest(command=command):
                self.assertEqual(check_git_safety(command, in_workspace=only_the_start_folder).action, "deny")

    def test_the_rejection_of_a_clean_gives_the_form_for_a_project(self):
        reason = check_git_safety("git clean -fdx", in_workspace=lambda directories: True).reason

        self.assertIn("git -C repositories/<name> clean", reason)

    def test_asks_before_a_clean_in_a_folder_that_git_takes_from_the_command(self):
        def only_the_start_folder(directories):
            return directories == []

        decision = check_git_safety("cd config && git -C ../repositories/demo clean -fdx", in_workspace=only_the_start_folder)

        self.assertEqual(decision.action, "ask")

    def test_asks_before_a_clean_in_a_folder_that_only_the_shell_knows(self):
        for command in (
            'D=repositories/demo; git -C "$D" clean -fdx',
            'for p in repositories/*; do git -C "$p" clean -fdx; done',
            "git -C $(mktemp -d) clean -fdx",
            "git -C `pwd` clean -fdx",
        ):
            with self.subTest(command=command):
                decision = check_git_safety(command, in_workspace=lambda directories: True)

                self.assertEqual(decision.action, "ask")

    def test_rejects_adding_everything(self):
        self.assert_rejects(
            "git add -A",
            "git add --all",
            "git add -Av",
            "git add --no-ignore-removal .",
            "/usr/bin/git add -A",
            "env A=1 command git add -A",
            "(cd x && git add -A)",
            "echo hi | xargs git add -A",
            "git ls-files -z | xargs -0 git add -A --",
            "git -C $(dirname $(pwd)) add -A",
            "&>/tmp/log git add -A",
        )

    def test_the_rejection_gives_the_form_that_also_stages_deleted_files(self):
        reason = check_git_safety("git add -A").reason

        self.assertIn("`git add -- <path>...`", reason)
        self.assertIn("deleted", reason)

    def test_the_rejection_wins_over_a_question_in_the_same_command(self):
        self.assert_rejects("git reset --hard && git add -A", "git add -A && git reset --hard")

    def test_rejects_adding_everything_when_it_cannot_be_parsed(self):
        self.assert_rejects(
            'git add -A "unclosed',
            "git add -A src/{a,b}",
            "mkdir {a,b} && git add -Av",
            "mkdir {a,b} && git add --no-ignore-removal .",
        )

    def test_keeps_what_it_found_before_a_part_that_cannot_be_parsed(self):
        self.assert_asks("git clean --force && mkdir {a,b}", "git reset --hard; touch x{1,2}")
        self.assert_rejects("git add -Av && mkdir {a,b}", "git add --no-ignore-removal . && mkdir {a,b}")

    def test_asks_before_a_forced_clean_after_a_part_that_cannot_be_parsed(self):
        self.assert_asks("mkdir {a,b} && git clean --force", "mkdir {a,b} && git clean -xdf")

    def test_finds_git_behind_global_options_and_wrappers(self):
        self.assert_stops(
            "git -C repositories/demo push --force",
            "git -c core.x=1 --no-pager reset --hard",
            "/usr/bin/git reset --hard",
            "GIT_TRACE=1 git push -f",
            "sudo git clean -f",
            "env A=1 command git reset --hard",
        )

    def test_checks_every_command_in_a_chain(self):
        self.assert_stops(
            "ls && git push --force",
            "ls; git reset --hard",
            "ls\ngit clean -f",
            "(cd x && git reset --hard)",
            "if true; then git push -f; fi",
            'bash -c "git push --force"',
            "zsh -lc 'ls && git reset --hard'",
        )
        self.assert_rejects('echo "$(git clean -f)"')

    def test_joins_lines_continued_with_a_backslash(self):
        self.assert_stops(
            "git push \\\n  --force-with-lease origin x",
            "git reset \\\n  --hard origin/main",
            "git clean \\\n  -fdx",
        )

    def test_finds_git_behind_prefixes_that_take_arguments(self):
        self.assert_stops("timeout 60 git push -f", "timeout -s KILL 5m git clean -f", "sudo -u me git push -f")

    def test_reads_an_option_written_as_an_ansi_c_quote(self):
        self.assert_asks("git reset $'--hard'", "git reset --ha$'rd'", "git reset $'\\x2d-hard'", "git clean $'-f\\x64'")
        self.assert_rejects("git add $'-A'", "git push $'--force' origin main", "git add $'\\055A'")
        self.assert_allows("git add $'it\\'s here.txt'", "git commit -m $'Fix\\n\\nNo more git add -A'")

    def test_an_ansi_c_quote_ends_at_its_first_null_character(self):
        self.assert_asks("git reset $'--hard\\0x'", "git reset $'--hard\\x00 and more'")

    def test_an_escape_without_its_digits_does_not_stop_the_check(self):
        self.assert_rejects("echo $'\\x'; git reset \"$MODE\"", "echo $'\\u'; git reset \"$MODE\"", "echo $'\\U'; git add -A")
        self.assertEqual(list(program_calls("echo $'\\x' $'\\u41'"))[0].arguments, ["\\x", "A"])

    def test_a_character_that_the_hook_uses_as_a_mark_is_not_read_as_a_brace(self):
        self.assertEqual(list(program_calls("echo $'\\001a,b}'"))[0].arguments, ["a,b}"])

    def test_reads_an_option_in_a_quote_for_translation(self):
        self.assert_rejects('git add $"-A"', 'git push $"--force" origin main')
        self.assert_asks('git reset $"--hard"')

    def test_rejects_a_reset_with_a_variable_that_adds_a_word(self):
        commands = (
            "X=' --hard'; git reset HEAD$X",
            'X=" --hard" && git reset HEAD${X}',
            "git reset HEAD${X:+ --hard}",
            "F=' -f'; git clean -n$F",
        )
        self.assert_rejects(*commands)
        for command in commands:
            with self.subTest(command=command):
                self.assertIn("literally", check_git_safety(command).reason)

    def test_rejects_a_reset_or_a_clean_with_a_word_that_could_be_an_option(self):
        commands = (
            "git reset ${MODE:---hard}",
            'MODE=--hard; git reset "$MODE"',
            "git reset $(echo --hard)",
            "git reset `echo --hard`",
            "git reset --$MODE",
            "git clean $FLAGS",
            "git clean -${LETTERS}",
        )
        self.assert_rejects(*commands)
        for command in commands:
            with self.subTest(command=command):
                self.assertIn("literally", check_git_safety(command).reason)

    def test_allows_a_reset_or_a_clean_with_a_variable_that_cannot_be_an_option(self):
        self.assert_allows(
            "git reset --soft HEAD~$COUNT",
            "git reset origin/$BRANCH",
            'git reset -- "$FILE"',
            'git clean -n -- "$FOLDER"',
            "git reset --pathspec-from-file=$LIST",
        )

    def test_rejects_adding_with_a_variable_that_holds_an_option(self):
        commands = (
            "git add ${FLAG:--A}",
            "git add ${FLAG-'--all'}",
            "FLAG=-A; git add $FLAG",
            'FLAG="--all" && git add "${FLAG}"',
            "export FLAG=-A; git add $FLAG .",
        )
        self.assert_rejects(*commands)
        for command in commands:
            with self.subTest(command=command):
                self.assertIn("literally", check_git_safety(command).reason)

    def test_allows_adding_the_files_in_a_variable(self):
        self.assert_allows(
            'git add "$file"',
            "git add $FILES",
            'file=a.swift; git add "$file"',
            "git add ${FILE:-a.swift}",
            "FLAG=-A; git add -- $FLAG",
            "LEVEL=-1; git add $FILE",
            'tar -cf x --file=- a; git add "$file"',
        )

    def test_finds_git_behind_long_options_of_a_prefix(self):
        self.assert_stops("sudo --user me git push -f", "sudo -D /x -p pass git reset --hard")
        self.assert_rejects("ls | xargs --max-args 1 git add -A", "ls | xargs --max-procs 2 --delimiter , git add -A")

    def test_finds_git_behind_a_prefix_option_with_its_value_attached(self):
        self.assert_rejects(
            "sudo -uroot git add -A",
            "sudo -uroot git push --force origin main",
            "sudo -hhost git add -A",
            "sudo -nuroot git add -A",
            "env -uAPP git add -A",
            "env -iuAPP git add -A",
            "ls | xargs -n1 -IL git add -A",
            "ls | xargs -0P4 git add -A",
            "nice -n5 git add -A",
            "timeout -sKILL 5 git add -A",
            "timeout -k5 10 git add -A",
            "caffeinate -t60 git add -A",
            "exec -ax git add -A",
        )
        self.assert_asks("sudo -ugit git reset --hard")

    def test_finds_git_after_the_value_of_the_last_option_of_a_group(self):
        self.assert_rejects(
            "env -iu APP git add -A",
            "nice -n 5 git add -A",
            "timeout -k 5 10 git add -A",
            "caffeinate -dt 60 git add -A",
            "exec -la x git add -A",
            "ls | xargs -0I {} git add -A",
        )

    def test_finds_the_text_after_a_shell_option_with_its_name_attached(self):
        self.assert_rejects("zsh -opipefail -c 'git add -A'", "ksh -oerrexit -c 'git add -A'", "bash -eo pipefail -c 'git add -A'")
        self.assert_rejects(
            "zsh -c -opipefail 'git add -A'",
            "ksh -c -oerrexit 'git add -A'",
            "zsh -euo pipefail -c 'git add -A'",
            "bash -oe pipefail -c 'git add -A'",
        )

    def test_finds_the_text_of_a_shell_behind_a_variable_among_its_options(self):
        self.assert_rejects(
            "bash $OPTS -c 'git add -A'",
            "bash ${DEBUG:+-x} -c 'git add -A'",
            "bash -e $OPTS -c 'git add -A'",
            "zsh --emulate sh -c 'git add -A'",
        )

    def test_a_variable_set_from_a_substitution_does_not_add_an_option(self):
        self.assert_allows(
            'b="$(git rev-parse --abbrev-ref HEAD)"; git reset --soft "origin/$b"',
            "b=\"`git rev-parse --abbrev-ref HEAD`\"; git reset --soft origin/$b",
        )

    def test_finds_git_behind_grouped_options_of_a_prefix(self):
        self.assert_rejects("sudo -nu me git add -A", "ls | xargs -0n 1 git add -A", "exec -a x git add -A")
        self.assert_allows("ls | xargs -0n1 git add", "sudo -n git add a.swift")

    def test_finds_git_in_a_function_or_a_coprocess(self):
        self.assert_stops(
            "function f { git reset --hard; }; f",
            "function f() { git push --force; }; f",
            "f() { git clean -f; }; f",
            "coproc git reset --hard",
            "coproc { git push --force; }",
        )

    def test_finds_git_in_the_text_that_any_shell_runs(self):
        self.assert_stops(
            "bash -c -- 'git push --force'",
            "bash -c -x 'git reset --hard'",
            "bash -o pipefail -c 'git reset --hard'",
            "bash --norc -ec 'git clean -f'",
            "dash -c 'git reset --hard'",
            "ksh -c 'git push --force'",
            "bash -eo pipefail -c 'git reset --hard'",
            "bash -euo pipefail -c 'git reset --hard'",
            "bash -euxo pipefail -c 'git push --force'",
            "bash -ceuo pipefail 'git reset --hard'",
            "bash +o posix -c 'git clean -f'",
        )

    def test_does_not_read_the_arguments_of_a_script_as_commands(self):
        self.assert_allows("bash run.sh -c 'git reset --hard'", "bash -x run.sh 'git push --force'")

    def test_ignores_the_body_of_a_heredoc_with_an_unusual_delimiter(self):
        self.assert_allows(
            "cat <<'END-1'\ngit reset --hard\nEND-1",
            "cat <<'1E'\ngit push --force\n1E",
            "cat <<\\E.O.F\ngit clean -f\nE.O.F",
            "cat <<'END OF'\ngit reset --hard\nEND OF\nls",
            "cat <<-'_E-2'\n\tgit add -A\n\t_E-2\nls",
        )

    def test_still_checks_what_follows_a_heredoc_with_an_unusual_delimiter(self):
        self.assert_stops("cat <<'END-1'\ntext\nEND-1\ngit push --force", "cat <<1E >notes\ntext\n1E\ngit reset --hard")
        self.assert_rejects("cat <<END-1\n$(git reset --hard)\nEND-1")

    def test_finds_git_with_a_substitution_among_its_words(self):
        self.assert_stops(
            "git -C $(pwd) reset --hard",
            "git -C $(git rev-parse --show-toplevel) push --force origin main",
            "git -C `pwd` clean -f",
            "git -C $(dirname $(pwd)) reset --hard",
            "git -C $(echo ')') reset --hard",
            "bash -c 'git -C $(pwd) reset --hard'",
            "$(true) git reset --hard",
        )

    def test_finds_git_inside_nested_substitutions(self):
        self.assert_rejects(
            'echo "$(git -C $(pwd) reset --hard)"',
            'echo "$(echo "$(git clean -f)")"',
            'echo "it\'s $(git reset --hard) isn\'t"',
        )

    def test_finds_git_with_a_redirection_among_its_words(self):
        self.assert_stops(
            "2>/dev/null git reset --hard",
            "git 2>/dev/null clean -f",
            "git reset > /tmp/log --hard",
            "git push origin x 2>&1 --force",
            "&>/tmp/log git reset --hard",
            'git clean 2> "/tmp/my log" -f',
        )

    def test_does_not_take_the_target_of_a_redirection_as_an_argument(self):
        self.assert_allows("git add a.swift > -A", "git status > +main")

    def test_ignores_text_with_unmatched_characters_in_a_message(self):
        self.assert_allows(
            "git commit -m \"$(cat <<'EOF'\nDon't push here :)\n1) git reset --hard is risky\nEOF\n)\"",
            'git commit -m "a > b" && git status',
            "git commit -m \"$(cat <<'EOF'\nKeep git push --force with a ( in quotes\nEOF\n)\"",
            "git commit -m \"$(cat <<'EOF'\nDon't block\nEOF\n)\"\ngit log -1 && echo 'never git push --force'",
        )

    def test_finds_git_that_an_unquoted_heredoc_runs(self):
        self.assert_rejects(
            "cat <<EOF\nUse `git reset --hard`\nEOF",
            'git commit -m "$(cat <<EOF\nAsk before `git reset --hard` (it loses work)\nEOF\n)"',
            'git commit -m "$(cat <<EOF\nAt $(git clean -f)\nEOF\n)"',
        )

    def test_ignores_what_a_quoted_heredoc_does_not_run(self):
        self.assert_allows(
            "cat <<'EOF'\nUse `git reset --hard`\nEOF",
            "cat <<\\EOF\nUse $(git reset --hard)\nEOF",
            "git commit -m \"$(cat <<'EOF'\nAsk before `git reset --hard` (it loses work)\nEOF\n)\"",
        )

    def test_finds_git_between_two_messages_with_unmatched_characters(self):
        message = "git commit -m \"$(cat <<'EOF'\n{}\nEOF\n)\""

        self.assert_asks(
            "{}\ngit reset --hard && {}".format(message.format("A missing ( here"), message.format("the hook's word\n2) item"))
        )

    def test_finds_git_between_comments_with_apostrophes(self):
        self.assert_asks(
            "# Don't keep it\ngit reset --hard origin/main\n# It's clean now",
            "ls # don't stop\ngit clean -f # it's fine",
        )

    def test_finds_git_after_a_hash_that_does_not_start_a_comment(self):
        self.assert_asks(
            "echo $(pwd)#frag && git reset --hard",
            "echo $((1+2))#x && git reset --hard",
            "echo ${line%% #*} && git reset --hard",
            "echo a\\ #b && git reset --hard",
            "echo ${#x} $# x#y && git reset --hard",
        )

    def test_finds_git_after_text_that_only_looks_like_a_heredoc(self):
        self.assert_asks(
            "git commit -m 'Handle \"$(cat <<EOF\" in messages'\ngit reset --hard",
            "grep -n '$(cat <<EOF' a.py\ngit reset --hard",
            "# see <<EOF\ngit reset --hard",
        )

    def test_reads_quotes_in_the_substitutions_of_an_unquoted_heredoc(self):
        self.assert_rejects(
            'cat <<EOF\n$(git -C "/a b" reset --hard)\nEOF',
            'cat <<EOF\n{\\"a\\": \\"$(git reset --hard)\\"}\nEOF',
            'cat <<EOF\nan "open quote $(git reset --hard)\nEOF',
        )
        self.assert_allows('cat <<EOF\n$(git log --grep "x; git reset --hard")\nEOF')

    def test_ignores_a_command_in_a_comment(self):
        self.assert_allows("ls # then; git reset --hard", "ls;# $(git reset --hard)")

    def test_finds_git_behind_xargs_options_with_a_value(self):
        self.assert_rejects("ls | xargs -n 1 git reset --hard", "ls | xargs -I {} git -C {} reset --hard")

    def test_ignores_escaped_substitutions(self):
        self.assert_allows(
            'git commit -m "Document \\`git add -A\\` hook"',
            'git commit -m "Explain \\$(git reset --hard)"',
        )

    def test_allows_safe_git_commands(self):
        self.assert_allows(
            "git push",
            "git push -u origin feature/x",
            "git push --follow-tags",
            "git reset HEAD file",
            "git reset --soft HEAD~1",
            "git clean -n",
            "git clean -nfd",
            "git clean --dry-run -f",
            "git add -- a.swift b.swift",
            "git add -- -A",
            "git commit -a -m x",
            "git status",
            "rm -f file",
        )

    def test_ignores_text_that_only_mentions_a_command(self):
        self.assert_allows(
            'echo "git push --force"',
            "grep 'git reset --hard' docs/plan.md",
            'git commit -m "Block git add -A"',
            "git commit -F - <<'EOF'\nBlock git push --force\n\ngit reset --hard is risky\nEOF",
            "cat <<-END > notes\n\tgit clean -f\n\tEND\nls",
            "ls # git push --force",
        )

    def test_still_checks_what_follows_a_heredoc(self):
        self.assert_stops(
            "cat <<EOF\ntext\nEOF\ngit push --force",
            "cat <<'END OF'\ntext\nEND OF\ngit push --force",
        )

    def test_rejects_a_risky_command_that_cannot_be_parsed(self):
        self.assert_rejects('git push --force "unclosed', 'git reset \\\n --hard "unclosed', 'git clean -fd "unclosed')

    def test_explains_which_command_needs_permission(self):
        self.assertIn("git reset --hard", check_git_safety("git reset --hard").reason)


if __name__ == "__main__":
    unittest.main()
