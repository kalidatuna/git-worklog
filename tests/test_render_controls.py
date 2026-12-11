import contextlib
import io
import json
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from git_worklog.cli import main
from git_worklog.model import Commit
from git_worklog.render import render_markdown
from git_worklog.summary import summarize


class RenderControlTests(unittest.TestCase):
    def setUp(self):
        self.author = "Ada\x07"
        self.subject = "Fix \x1b[31mparser\x7f\x9b"
        self.commits = [Commit("a" * 40, datetime.now(timezone.utc), self.author, self.subject)]

    def test_markdown_escapes_controls_in_all_repository_text_fields(self):
        summary = summarize(self.commits)
        report = render_markdown(summary, "project\x1b[2J", 7)
        for control in ("\x07", "\x1b", "\x7f", "\x9b"):
            self.assertNotIn(control, report)
            self.assertIn(r"\\x" + format(ord(control), "02x"), report)
        self.assertEqual(summary["commits"][0]["subject"], self.subject)
        self.assertIn(self.author, summary["by_author"])

    def test_unicode_emoji_and_whitespace_normalization_are_preserved(self):
        name = "Zoë 👩\u200d💻"
        commits = [Commit("a" * 40, datetime.now(timezone.utc), name, "Fix\tparser\nnow")]
        report = render_markdown(summarize(commits), "ქართული", 7)
        self.assertIn(name, report)
        self.assertIn("ქართული", report)
        self.assertIn("Fix parser now", report)

    def test_cli_markdown_has_visible_control_escapes(self):
        output = io.StringIO()
        with patch("git_worklog.cli.read_commits", return_value=self.commits), \
                contextlib.redirect_stdout(output):
            self.assertEqual(main([".", "--name", "project\x1b[2J"]), 0)
        report = output.getvalue()
        self.assertNotIn("\x1b", report)
        self.assertNotIn("\x07", report)
        self.assertIn(r"\\x1b", report)

    def test_cli_json_preserves_original_author_and_subject(self):
        output = io.StringIO()
        with patch("git_worklog.cli.read_commits", return_value=self.commits), \
                contextlib.redirect_stdout(output):
            self.assertEqual(main([".", "--json"]), 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["commits"][0]["subject"], self.subject)
        self.assertEqual(report["commits"][0]["author"], self.author)
        self.assertEqual(report["by_author"], {self.author: 1})
