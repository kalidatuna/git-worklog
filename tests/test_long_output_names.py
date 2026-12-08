import os
import tempfile
import unittest
from pathlib import Path

from git_worklog.output import write_report


@unittest.skipUnless(hasattr(os, "pathconf"), "requires a filesystem filename-length query")
class LongOutputNameTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.name_limit = os.pathconf(self.directory, "PC_NAME_MAX")
        if self.name_limit < 64 or self.name_limit > 1024:
            self.skipTest("requires a practical finite filename-length limit")

    def test_new_report_can_use_the_full_filename_length_limit(self):
        output = self.directory / ("r" * (self.name_limit - 3) + ".md")
        # Establish that the destination itself is a valid filesystem path.
        output.touch()
        output.unlink()

        write_report(output, "New report\n")

        self.assertEqual(output.read_text(encoding="utf-8"), "New report\n")
        self.assertEqual(list(self.directory.iterdir()), [output])

    def test_replacing_long_unicode_filename_preserves_permissions(self):
        output = self.directory / ("é" * ((self.name_limit - 3) // 2) + ".md")
        self.assertLessEqual(len(os.fsencode(output.name)), self.name_limit)
        output.write_text("Previous report", encoding="utf-8")
        output.chmod(0o640)

        write_report(output, "Updated report\n")

        self.assertEqual(output.read_text(encoding="utf-8"), "Updated report\n")
        self.assertEqual(output.stat().st_mode & 0o777, 0o640)
        self.assertEqual(list(self.directory.iterdir()), [output])
