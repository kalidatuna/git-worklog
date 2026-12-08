"""Write a report atomically without truncating an existing destination."""

import os
import stat
import tempfile
from pathlib import Path


def write_report(destination: Path, content: str) -> None:
    try:
        existing = destination.lstat()
    except FileNotFoundError:
        mode = None
    else:
        if stat.S_ISLNK(existing.st_mode):
            raise OSError("output must not be a symbolic link")
        if not stat.S_ISREG(existing.st_mode):
            raise OSError("output must be a regular file")
        mode = stat.S_IMODE(existing.st_mode)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=destination.parent,
            # Leave room for the random suffix even at the filename-length limit.
            prefix=".git-worklog-", suffix=".tmp", delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.write(content)
        if mode is not None:
            temporary.chmod(mode)
        os.replace(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
