import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from git_worklog.cli import main

class StdoutDestinationTests(unittest.TestCase):
    def test_dash_destination_prints_report_without_writing_a_file(self):
        output = io.StringIO()
        with patch('git_worklog.cli.read_commits', return_value=[]), patch('git_worklog.cli.write_report') as write, contextlib.redirect_stdout(output):
            self.assertEqual(main(['.', '--output', '-', '--json']), 0)
        write.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())['total'], 0)

    def test_explicit_relative_dash_path_writes_a_report_file(self):
        source_root = Path(__file__).resolve().parents[1]
        env = dict(os.environ, PYTHONPATH=str(source_root))
        with tempfile.TemporaryDirectory() as directory:
            subprocess.run(["git", "init", "-q", directory], check=True)
            result = subprocess.run(
                [sys.executable, "-m", "git_worklog", "--json", "--output", "./-"],
                cwd=directory, env=env, capture_output=True, text=True, check=True,
            )
            self.assertEqual(result.stdout, "")
            report = Path(directory) / "-"
            self.assertEqual(json.loads(report.read_text(encoding="utf-8"))["total"], 0)
