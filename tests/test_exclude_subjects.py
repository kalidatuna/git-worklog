import contextlib
import io
import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from git_worklog.cli import main
from git_worklog.filtering import recent_commits
from git_worklog.model import Commit


class ExcludedSubjectTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.commits = [
            Commit("a", self.now, "Ada", "Fix [API]"),
            Commit("b", self.now, "Ada", "chore(release): publish version"),
            Commit("c", self.now, "Release Bot", "Update packages"),
            Commit("d", self.now, "Ada", "Write docs"),
        ]

    def test_exclusions_are_trimmed_case_insensitive_literal_substrings(self):
        selected = recent_commits(self.commits, 7, now=self.now,
                                  exclude_subjects=[" CHORE(RELEASE) ", "update packages"])
        self.assertEqual([c.sha for c in selected], ["a", "d"])

    def test_api_single_string_exclusions_match_whole_patterns(self):
        commits = self.commits + [Commit("e", self.now, "Bob", "Adjust timing")]
        cases = [
            ({"exclude_authors": "bot"}, ["a", "b", "d", "e"]),
            ({"exclude_authors": " BOT "}, ["a", "b", "d", "e"]),
            ({"exclude_subjects": "chore(release)"}, ["a", "c", "d", "e"]),
            ({"exclude_subjects": " CHORE(RELEASE) "}, ["a", "c", "d", "e"]),
        ]
        for options, expected in cases:
            with self.subTest(options=options):
                selected = recent_commits(commits, 7, now=self.now, **options)
                self.assertEqual([commit.sha for commit in selected], expected)

    def test_exclusion_wins_over_positive_filters_and_combines_with_author_exclusion(self):
        selected = recent_commits(self.commits, 7, author="ada", subject="fix",
                                  now=self.now, exclude_subjects=["[api]"])
        self.assertEqual(selected, [])
        selected = recent_commits(self.commits, 7, now=self.now,
                                  exclude_authors=["bot"], exclude_subjects=["chore(release)"])
        self.assertEqual([c.sha for c in selected], ["a", "d"])

    def test_cli_repeated_exclusions_apply_before_counts_and_limit(self):
        output = io.StringIO()
        with patch("git_worklog.cli.read_commits", return_value=self.commits), \
                contextlib.redirect_stdout(output):
            code = main([".", "--exclude-subject", "chore(release)", "--exclude-subject", "packages",
                         "--json", "--limit", "1"])
        self.assertEqual(code, 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["total"], 2)
        self.assertEqual(report["by_author"], {"Ada": 2})
        self.assertEqual(sum(report["by_day"].values()), 2)
        self.assertEqual(report["omitted_commits"], 1)
        self.assertEqual([c["sha"] for c in report["commits"]], ["a"])

    def test_cli_rejects_blank_exclusions_before_reading_history(self):
        for value in ("", " \t "):
            with self.subTest(value=value), patch("git_worklog.cli.read_commits") as read:
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                    main([".", "--exclude-subject", value])
                self.assertEqual(error.exception.code, 2)
                read.assert_not_called()

    def test_api_rejects_blank_exclusions(self):
        for option in ("exclude_authors", "exclude_subjects"):
            for value in ("", " \t", [" "]):
                with self.subTest(option=option, value=value), self.assertRaises(ValueError):
                    recent_commits(self.commits, 7, now=self.now, **{option: value})
