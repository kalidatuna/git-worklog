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
from git_worklog.git import GitError, read_commits


class RevisionHistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.env = dict(os.environ, GIT_AUTHOR_NAME="Ada", GIT_AUTHOR_EMAIL="ada@example.test",
                        GIT_COMMITTER_NAME="Ada", GIT_COMMITTER_EMAIL="ada@example.test",
                        GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")
        self.change("src/app.py", "Base")
        self.git("tag", "v1")
        self.git("checkout", "-qb", "feature")
        self.change("src/app.py", "Feature change")
        self.git("checkout", "-q", "main")
        self.change("feature", "Document main")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo), "-c", "commit.gpgSign=false", *args],
                              check=True, capture_output=True, env=self.env)

    def change(self, name, subject):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(subject, encoding="utf-8")
        self.git("add", "--", name)
        self.git("commit", "-q", "-m", subject)

    def test_branch_with_same_named_file_is_read_without_checkout(self):
        self.assertEqual({c.subject for c in read_commits(self.repo, revision="feature")},
                         {"Base", "Feature change"})
        self.assertEqual(self.git("symbolic-ref", "--short", "HEAD").stdout.strip(), b"main")
        self.assertEqual({c.subject for c in read_commits(self.repo)}, {"Base", "Document main"})

    def test_range_excludes_commits_reachable_from_start(self):
        self.assertEqual([c.subject for c in read_commits(self.repo, revision="v1..feature")],
                         ["Feature change"])
        self.assertEqual(read_commits(self.repo, revision="v1..v1"), [])

    def test_revision_combines_with_path_filters(self):
        self.assertEqual(len(read_commits(self.repo, revision="feature", paths=["src/"])), 2)
        self.assertEqual(read_commits(self.repo, revision="feature", paths=["feature"]), [])

    def test_invalid_and_option_like_revisions_are_errors(self):
        for revision in ("missing-ref", "--all", "--", "", " ", "bad\0ref"):
            with self.subTest(revision=revision), self.assertRaises(GitError):
                read_commits(self.repo, revision=revision)
        with self.assertRaises(GitError):
            read_commits(self.repo, revision="main", all_refs=True)

    def test_invalid_revision_in_unborn_repository_is_not_an_empty_report(self):
        empty = self.repo / "empty"
        self.git("init", "-q", str(empty))
        with self.assertRaises(GitError):
            read_commits(empty, revision="missing-ref")
        self.assertEqual(read_commits(empty), [])

    def test_cli_range_applies_before_summary_and_limit(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([str(self.repo), "--revision", "v1..feature", "--path", "src/",
                                   "--json", "--limit", "0"]), 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["total"], 1)
        self.assertEqual(report["by_author"], {"Ada": 1})
        self.assertEqual(report["commits"], [])
        self.assertEqual(report["omitted_commits"], 1)

    def test_cli_rejects_empty_revision_and_all_conflict_before_reading(self):
        for options in (["--revision", ""], ["--revision", "main", "--all"]):
            with self.subTest(options=options), patch("git_worklog.cli.read_commits") as read:
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                    main([str(self.repo), *options])
                self.assertEqual(error.exception.code, 2)
                read.assert_not_called()
