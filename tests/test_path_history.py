import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from git_worklog.cli import main
from git_worklog.git import read_commits


class PathHistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.env = dict(os.environ, GIT_AUTHOR_NAME="Ada", GIT_AUTHOR_EMAIL="ada@example.test",
                        GIT_COMMITTER_NAME="Ada", GIT_COMMITTER_EMAIL="ada@example.test",
                        GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
        self.git("init", "-q")
        self.change("src/app.py", "Add application")
        self.change("docs/guide.md", "Document application")
        self.change("src/app.py", "Fix application")
        self.change("-notes.txt", "Add notes")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), "-c", "commit.gpgSign=false", *args],
                              check=True, capture_output=True, env=self.env)

    def change(self, name, subject):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(subject, encoding="utf-8")
        self.git("add", "--", name)
        self.git("commit", "-q", "-m", subject)

    def test_file_and_directory_pathspecs_filter_history(self):
        expected = {"Add application", "Fix application"}
        for pathspec in ("src/app.py", "src/", ":(glob)src/*.py"):
            with self.subTest(pathspec=pathspec):
                self.assertEqual({c.subject for c in read_commits(self.repo, paths=[pathspec])}, expected)
        self.assertEqual(len(read_commits(self.repo)), 4)

    def test_repeated_paths_include_each_commit_once(self):
        commits = read_commits(self.repo, paths=["src/", "src/app.py", "docs/"])
        self.assertEqual({c.subject for c in commits},
                         {"Add application", "Fix application", "Document application"})
        self.assertEqual(len(commits), 3)

    def test_option_like_path_is_treated_as_a_filename(self):
        self.assertEqual([c.subject for c in read_commits(self.repo, paths=["-notes.txt"])],
                         ["Add notes"])

    def test_single_string_pathspec_is_not_split_into_characters(self):
        for pathspec in ("src/app.py", "src/", ":(glob)src/*.py", "-notes.txt"):
            with self.subTest(pathspec=pathspec):
                expected = read_commits(self.repo, paths=[pathspec])
                self.assertTrue(expected)
                self.assertEqual(read_commits(self.repo, paths=pathspec), expected)

    def test_cli_applies_paths_before_aggregation_and_limit(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main([str(self.repo), "--path", "src/", "--path", "docs/",
                         "--json", "--limit", "1"])
        self.assertEqual(code, 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["total"], 3)
        self.assertEqual(report["by_author"], {"Ada": 3})
        self.assertEqual(sum(report["by_day"].values()), 3)
        self.assertEqual(len(report["commits"]), 1)
        self.assertEqual(report["omitted_commits"], 2)

    def test_unmatched_path_produces_empty_report(self):
        self.assertEqual(read_commits(self.repo, paths=["missing/"]), [])

    def test_empty_cli_path_is_rejected_before_git_runs(self):
        with patch("git_worklog.cli.read_commits") as read:
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                main([str(self.repo), "--path", ""])
        self.assertEqual(error.exception.code, 2)
        read.assert_not_called()
