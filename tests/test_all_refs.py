import contextlib
import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from git_worklog.cli import main
from git_worklog.git import GitError, read_commits


class AllRefsTests(unittest.TestCase):
    def test_all_refs_includes_work_on_another_branch_once(self):
        with tempfile.TemporaryDirectory() as directory:
            env = dict(os.environ, GIT_AUTHOR_NAME='Ada', GIT_AUTHOR_EMAIL='a@example.test',
                       GIT_COMMITTER_NAME='Ada', GIT_COMMITTER_EMAIL='a@example.test')
            def git(*args):
                return subprocess.check_output(['git', '-C', directory, *args], env=env, text=True).strip()
            git('init', '-q')
            git('commit', '-q', '--allow-empty', '-m', 'Base')
            base = git('rev-parse', 'HEAD')
            git('checkout', '-qb', 'feature')
            git('commit', '-q', '--allow-empty', '-m', 'Feature')
            git('checkout', '-q', '--detach', base)
            self.assertEqual([c.subject for c in read_commits(Path(directory))], ['Base'])
            commits = read_commits(Path(directory), all_refs=True)
            self.assertEqual({c.subject for c in commits}, {'Base', 'Feature'})
            self.assertEqual(len(commits), 2)

    def test_all_refs_preserves_pathspec_errors_with_an_unborn_head(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            env = dict(os.environ, GIT_AUTHOR_NAME="Ada", GIT_AUTHOR_EMAIL="a@example.test",
                       GIT_COMMITTER_NAME="Ada", GIT_COMMITTER_EMAIL="a@example.test")

            def git(*args):
                subprocess.run(["git", "-C", directory, "-c", "commit.gpgSign=false", *args],
                               env=env, check=True, capture_output=True)

            git("init", "-q")
            self.assertEqual(read_commits(repo, all_refs=True), [])
            git("commit", "-q", "--allow-empty", "-m", "Existing branch")
            git("symbolic-ref", "HEAD", "refs/heads/unborn")
            self.assertEqual(read_commits(repo), [])
            self.assertEqual([c.subject for c in read_commits(repo, all_refs=True)],
                             ["Existing branch"])

            pathspec = ":(unknown-magic)note.txt"
            with self.assertRaisesRegex(GitError, "unknown-magic"):
                read_commits(repo, all_refs=True, paths=[pathspec])

            output, errors = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                with self.assertRaises(SystemExit) as raised:
                    main([directory, "--all", "--path", pathspec, "--json"])
            self.assertEqual(raised.exception.code, 2)
            self.assertEqual(output.getvalue(), "")
            self.assertIn("unknown-magic", errors.getvalue())
