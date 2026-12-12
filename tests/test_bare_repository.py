import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from git_worklog.cli import main
from git_worklog.git import read_commits


class BareRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source"
        self.bare = self.root / "project.git"
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.env = dict(os.environ, GIT_AUTHOR_NAME="Ada", GIT_AUTHOR_EMAIL="ada@example.test",
                        GIT_COMMITTER_NAME="Ada", GIT_COMMITTER_EMAIL="ada@example.test",
                        GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
        self.git("init", "-q", str(self.source))
        self.git("-C", str(self.source), "symbolic-ref", "HEAD", "refs/heads/main")
        self.change("src/app.py", "Base")
        self.git("-C", str(self.source), "checkout", "-qb", "topic")
        self.change("src/app.py", "Topic change")
        self.git("-C", str(self.source), "checkout", "-q", "main")
        self.change("docs/guide.md", "Main documentation")
        self.git("clone", "-q", "--bare", str(self.source), str(self.bare))

    def git(self, *args):
        return subprocess.run(["git", "-c", "commit.gpgSign=false", *args],
                              check=True, capture_output=True, env=self.env)

    def change(self, name, subject):
        path = self.source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(subject, encoding="utf-8")
        self.git("-C", str(self.source), "add", "--", name)
        self.git("-C", str(self.source), "commit", "-q", "-m", subject)

    def test_default_and_all_ref_history_work_without_a_worktree(self):
        self.assertEqual(self.git("-C", str(self.bare), "rev-parse", "--is-bare-repository").stdout.strip(),
                         b"true")
        self.assertEqual({c.subject for c in read_commits(self.bare)}, {"Base", "Main documentation"})
        commits = read_commits(self.bare, all_refs=True)
        self.assertEqual({c.subject for c in commits}, {"Base", "Main documentation", "Topic change"})
        self.assertEqual(len(commits), 3)

    def test_cli_range_and_path_filter_preserve_bare_refs_and_head(self):
        before = self.git("-C", str(self.bare), "show-ref").stdout
        head = (self.bare / "HEAD").read_bytes()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([str(self.bare), "--revision", "main..topic", "--path", "src/",
                                   "--json", "--limit", "0"]), 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["total"], 1)
        self.assertEqual(report["by_author"], {"Ada": 1})
        self.assertEqual(report["commits"], [])
        self.assertEqual(report["omitted_commits"], 1)
        self.assertEqual(self.git("-C", str(self.bare), "show-ref").stdout, before)
        self.assertEqual((self.bare / "HEAD").read_bytes(), head)
        self.assertFalse((self.bare / "src").exists())

    def test_module_defaults_to_current_bare_repository(self):
        project = str(Path(__file__).resolve().parents[1])
        environment = dict(self.env)
        environment["PYTHONPATH"] = project + os.pathsep + environment.get("PYTHONPATH", "")
        result = subprocess.run([sys.executable, "-m", "git_worklog", "--json"],
                                cwd=self.bare, env=environment, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout)["total"], 2)

    def test_empty_bare_repository_produces_empty_json_report(self):
        empty = self.root / "empty.git"
        self.git("init", "-q", "--bare", str(empty))
        self.assertEqual(read_commits(empty), [])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(main([str(empty), "--json"]), 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["total"], 0)
        self.assertEqual(report["commits"], [])
