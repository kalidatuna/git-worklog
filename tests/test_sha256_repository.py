import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from git_worklog.cli import main
from git_worklog.git import read_commits


class Sha256RepositoryTests(unittest.TestCase):
    def test_full_ids_survive_history_selection_and_report_formats(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            env = dict(os.environ, LC_ALL="C",
                       GIT_AUTHOR_NAME="Ada", GIT_AUTHOR_EMAIL="ada@example.test",
                       GIT_COMMITTER_NAME="Ada", GIT_COMMITTER_EMAIL="ada@example.test",
                       GIT_AUTHOR_DATE="2026-01-08T12:00:00Z",
                       GIT_COMMITTER_DATE="2026-01-08T12:00:00Z")

            def git(*args):
                return subprocess.run(
                    ["git", "-C", directory, "-c", "commit.gpgSign=false", *args],
                    env=env, capture_output=True, text=True,
                )

            initialized = git("init", "-q", "--object-format=sha256")
            if initialized.returncode and any(message in initialized.stderr for message in
                                               ("unknown option", "unknown hash algorithm")):
                self.skipTest("installed Git does not support SHA-256 repositories")
            initialized.check_returncode()
            shas = []
            for subject in ("Create note", "Update note"):
                (repo / "note.txt").write_text(subject, encoding="utf-8")
                git("add", "note.txt").check_returncode()
                git("commit", "-qm", subject).check_returncode()
                head = git("rev-parse", "HEAD")
                head.check_returncode()
                shas.append(head.stdout.strip())

            self.assertEqual([len(sha) for sha in shas], [64, 64])
            self.assertEqual([commit.sha for commit in read_commits(repo)], shas[::-1])
            selected = read_commits(repo, revision=shas[0] + ".." + shas[1],
                                    paths=["note.txt"])
            self.assertEqual([commit.sha for commit in selected], [shas[1]])

            def report(*options):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    code = main([directory, "--days", "31",
                                 "--until", "2026-02-01T00:00:00Z", *options])
                self.assertEqual(code, 0)
                return output.getvalue()

            structured = json.loads(report("--json"))
            self.assertEqual(structured["total"], 2)
            self.assertEqual(structured["by_author"], {"Ada": 2})
            self.assertEqual([commit["sha"] for commit in structured["commits"]], shas[::-1])
            markdown = report()
            self.assertIn("2 commit(s)", markdown)
            for sha, subject in zip(shas, ("Create note", "Update note")):
                self.assertIn(f"`{sha[:7]}` {subject} (Ada)", markdown)
