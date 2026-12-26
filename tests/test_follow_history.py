import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from git_worklog.cli import main
from git_worklog.git import GitError, read_commits


class FollowHistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.env = dict(os.environ, GIT_AUTHOR_NAME="Ada", GIT_AUTHOR_EMAIL="ada@example.test",
                        GIT_COMMITTER_NAME="Ada", GIT_COMMITTER_EMAIL="ada@example.test",
                        GIT_AUTHOR_DATE="2026-01-08T12:00:00Z",
                        GIT_COMMITTER_DATE="2026-01-08T12:00:00Z")
        self.git("init", "-q")
        self.change("old.txt", "Create file", "first line\n")
        self.change("old.txt", "Edit old name", "first line\nsecond line\n")
        self.git("tag", "before-rename")
        self.change("other.txt", "Unrelated work", "unrelated\n")
        self.git("mv", "old.txt", "new.txt")
        self.git("commit", "-qm", "Rename file")
        self.change("new.txt", "Edit new name", "first line\nsecond line\nthird line\n")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), "-c", "commit.gpgSign=false", *args],
                              check=True, capture_output=True, env=self.env)

    def change(self, name, subject, content):
        (self.repo / name).write_text(content, encoding="utf-8")
        self.git("add", "--", name)
        self.git("commit", "-qm", subject)

    def test_follow_includes_previous_names_without_unrelated_commits(self):
        self.assertEqual([c.subject for c in read_commits(self.repo, paths=["new.txt"])],
                         ["Edit new name", "Rename file"])
        commits = read_commits(self.repo, paths=["new.txt"], follow=True)
        self.assertEqual([c.subject for c in commits],
                         ["Edit new name", "Rename file", "Edit old name", "Create file"])
        self.assertEqual(len({c.sha for c in commits}), 4)
        self.assertEqual(self.git("status", "--porcelain").stdout, b"")

    def test_revision_range_still_bounds_followed_history(self):
        commits = read_commits(self.repo, paths=["new.txt"], follow=True,
                               revision="before-rename..HEAD")
        self.assertEqual([c.subject for c in commits], ["Edit new name", "Rename file"])
        self.assertEqual([c.subject for c in read_commits(
            self.repo, paths=["new.txt"], follow=True, revision="HEAD~1")],
            ["Rename file", "Edit old name", "Create file"])

    def test_follow_accepts_a_single_string_pathspec(self):
        self.assertEqual(
            read_commits(self.repo, paths="new.txt", follow=True, revision="HEAD~1"),
            read_commits(self.repo, paths=["new.txt"], follow=True, revision="HEAD~1"),
        )

    def test_cli_counts_followed_commits_before_display_limit(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main([str(self.repo), "--follow", "--path", "new.txt", "--json",
                         "--author", "ada", "--limit", "1",
                         "--since", "2026-01-01T00:00:00Z",
                         "--until", "2026-02-01T00:00:00Z"])
        self.assertEqual(code, 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["total"], 4)
        self.assertEqual(report["by_author"], {"Ada": 4})
        self.assertEqual(report["by_day"], {"2026-01-08": 4})
        self.assertEqual(report["omitted_commits"], 3)
        self.assertEqual([c["subject"] for c in report["commits"]], ["Edit new name"])

    def test_cli_markdown_includes_history_under_old_name(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([str(self.repo), "--follow", "--path", "new.txt",
                                   "--days", "31", "--until", "2026-02-01T00:00:00Z"]), 0)
        self.assertIn("4 commit(s)", output.getvalue())
        self.assertIn("Create file (Ada)", output.getvalue())
        self.assertNotIn("Unrelated work", output.getvalue())

    def test_api_requires_exactly_one_nonempty_path_before_running_git(self):
        for paths in ((), [""], ["new.txt", "old.txt"]):
            with self.subTest(paths=paths), patch("git_worklog.git.subprocess.run") as run:
                with self.assertRaisesRegex(GitError, "exactly one nonempty pathspec"):
                    read_commits(self.repo, paths=paths, follow=True)
                run.assert_not_called()

    def test_cli_requires_exactly_one_nonempty_path_before_reading(self):
        for options in ([], ["--path", ""], ["--path", "new.txt", "--path", "old.txt"]):
            with self.subTest(options=options), patch("git_worklog.cli.read_commits") as read:
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as error:
                    main([str(self.repo), "--follow", *options])
                self.assertEqual(error.exception.code, 2)
                self.assertIn("--follow requires exactly one nonempty --path", stderr.getvalue())
                read.assert_not_called()

    def test_configured_follow_does_not_change_default_path_history(self):
        self.git("config", "log.follow", "true")
        self.assertEqual([c.subject for c in read_commits(self.repo, paths=["new.txt"])],
                         ["Edit new name", "Rename file"])

    def test_all_refs_is_rejected_before_reading_ambiguous_rename_history(self):
        with patch("git_worklog.git.subprocess.run") as run:
            with self.assertRaisesRegex(GitError, "follow cannot be combined with all_refs"):
                read_commits(self.repo, paths=["new.txt"], follow=True, all_refs=True)
            run.assert_not_called()
        with patch("git_worklog.cli.read_commits") as read:
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as error:
                main([str(self.repo), "--follow", "--path", "new.txt", "--all"])
            self.assertEqual(error.exception.code, 2)
            self.assertIn("--follow cannot be combined with --all", stderr.getvalue())
            read.assert_not_called()
