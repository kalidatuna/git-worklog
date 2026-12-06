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
from git_worklog.git import read_commits


class ShallowEnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / "source"
        self.git("init", "-q", str(self.repo))
        for subject in ("Base change", "Latest change"):
            self.git("-C", str(self.repo), "-c", "user.name=Test Author",
                     "-c", "user.email=test@example.test", "-c", "commit.gpgSign=false",
                     "commit", "-q", "--allow-empty", "-m", subject)
        self.tip = self.git("-C", str(self.repo), "rev-parse", "HEAD").stdout.strip()
        self.inherited = self.root / "inherited.shallow"
        self.inherited.write_bytes(self.tip + b"\n")

    def git(self, *args):
        return subprocess.run(["git", *args], check=True, capture_output=True)

    def test_inherited_shallow_file_cannot_truncate_selected_history(self):
        with patch.dict(os.environ, {"GIT_SHALLOW_FILE": str(self.inherited)}):
            self.assertEqual({c.subject for c in read_commits(self.repo)},
                             {"Base change", "Latest change"})
            self.assertEqual(os.environ["GIT_SHALLOW_FILE"], str(self.inherited))

    def test_cli_summary_counts_are_not_limited_by_inherited_boundary(self):
        output = io.StringIO()
        with patch.dict(os.environ, {"GIT_SHALLOW_FILE": str(self.inherited)}), \
                contextlib.redirect_stdout(output):
            self.assertEqual(main([str(self.repo), "--json"]), 0)
        self.assertEqual(json.loads(output.getvalue())["total"], 2)

    def test_selected_shallow_clone_keeps_its_own_boundary(self):
        shallow = self.root / "shallow"
        self.git("clone", "-q", "--depth", "1", self.repo.as_uri(), str(shallow))
        self.assertTrue((shallow / ".git" / "shallow").is_file())
        # An empty inherited file would incorrectly disable the clone's boundary.
        self.inherited.write_text("", encoding="ascii")
        with patch.dict(os.environ, {"GIT_SHALLOW_FILE": str(self.inherited)}):
            self.assertEqual([c.subject for c in read_commits(shallow)], ["Latest change"])
