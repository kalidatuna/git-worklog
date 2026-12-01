import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from git_worklog.cli import main
from git_worklog.output import write_report


class SpecialOutputTests(unittest.TestCase):
    @unittest.skipUnless(hasattr(os, "mkfifo"), "named pipes require POSIX")
    def test_fifo_is_rejected_without_replacing_it(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.pipe"
            os.mkfifo(output)
            before = output.stat()
            with self.assertRaisesRegex(OSError, "regular file"):
                write_report(output, "report")
            self.assertTrue(output.is_fifo())
            self.assertEqual(output.stat().st_ino, before.st_ino)
            self.assertEqual(list(output.parent.iterdir()), [output])

    def test_directory_is_rejected_before_creating_a_temporary_report(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "reports"
            output.mkdir()
            marker = output / "keep.txt"
            marker.write_text("keep", encoding="utf-8")
            with patch("git_worklog.output.tempfile.NamedTemporaryFile") as temporary:
                with self.assertRaisesRegex(OSError, "regular file"):
                    write_report(output, "report")
                temporary.assert_not_called()
            self.assertEqual(marker.read_text(encoding="utf-8"), "keep")
            self.assertEqual(list(output.parent.iterdir()), [output])

    @unittest.skipUnless(hasattr(os, "mkfifo"), "named pipes require POSIX")
    def test_cli_returns_two_and_preserves_fifo(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.pipe"
            os.mkfifo(output)
            errors, stdout = io.StringIO(), io.StringIO()
            with patch("git_worklog.cli.read_commits", return_value=[]), \
                    contextlib.redirect_stderr(errors), contextlib.redirect_stdout(stdout):
                with self.assertRaises(SystemExit) as error:
                    main([".", "--output", str(output)])
            self.assertEqual(error.exception.code, 2)
            self.assertIn("regular file", errors.getvalue())
            self.assertNotIn("Traceback", errors.getvalue())
            self.assertEqual(stdout.getvalue(), "")
            self.assertTrue(output.is_fifo())
