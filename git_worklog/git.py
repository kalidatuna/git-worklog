"""Run Git without a shell and parse NUL-separated log fields."""

import os
import subprocess
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from .model import Commit


class GitError(Exception):
    """Git could not return a usable commit log."""


def read_commits(repository: Path, include_merges: bool = False, *, all_refs: bool = False,
                 use_mailmap: bool = False, first_parent: bool = False,
                 paths: str | Sequence[str] = (), revision: str | None = None,
                 follow: bool = False) -> list[Commit]:
    if isinstance(paths, str):
        paths = (paths,)
    if follow and (len(paths) != 1 or not paths[0]):
        raise GitError("follow requires exactly one nonempty pathspec")
    if follow and all_refs:
        raise GitError("follow cannot be combined with all_refs")
    if revision is not None and (not revision.strip() or "\0" in revision):
        raise GitError("revision must be nonempty and contain no NUL characters")
    if revision is not None and revision.startswith("-"):
        raise GitError("revision must not begin with a hyphen")
    if revision is not None and all_refs:
        raise GitError("revision cannot be combined with all_refs")
    # Git hooks and shells can export paths that otherwise override `git -C`.
    environment = os.environ.copy()
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
                 "GIT_SHALLOW_FILE"):
        environment.pop(name, None)
    author_field = "%aN" if use_mailmap else "%an"
    command = [
        "git", "-c", "i18n.logOutputEncoding=UTF-8", "-C", str(repository), "log",
        "--no-notes", "--no-show-signature", "-z",
        f"--format=%H%x00%aI%x00{author_field}%x00%s",
        # Make rename traversal explicit even when log.follow is configured.
        "--follow" if follow else "--no-follow",
    ]
    if all_refs:
        command.append("--all")
    if first_parent:
        command.append("--first-parent")
    if not include_merges:
        command.append("--no-merges")
    if revision is not None:
        command.extend(["--end-of-options", revision])
    if paths or revision is not None:
        # Pathspecs must never be interpreted as revisions or Git options.
        command.extend(["--", *paths])
    try:
        result = subprocess.run(command, capture_output=True, check=False, env=environment)
    except OSError as error:
        raise GitError(str(error)) from error
    if result.returncode:
        # Only the default HEAD traversal needs the unborn-branch fallback.
        if revision is not None or all_refs:
            raise GitError(result.stderr.decode("utf-8", errors="replace").strip())
        head = subprocess.run(
            ["git", "-C", str(repository), "symbolic-ref", "--quiet", "HEAD"],
            capture_output=True, check=False, env=environment,
        )
        if head.returncode == 0:
            reference = head.stdout.decode("utf-8", errors="replace").strip()
            exists = subprocess.run(
                ["git", "-C", str(repository), "show-ref", "--verify", "--quiet", reference],
                capture_output=True, check=False, env=environment,
            )
            if exists.returncode == 1:
                return []
        raise GitError(result.stderr.decode("utf-8", errors="replace").strip())
    if not result.stdout:
        return []
    # Remove the record terminator, preserving an empty final subject field.
    fields = result.stdout.removesuffix(b"\0").split(b"\0")
    if len(fields) % 4:
        raise GitError("unexpected Git log format")
    commits: list[Commit] = []
    try:
        for index in range(0, len(fields), 4):
            sha, authored, author, subject = (
                field.decode("utf-8", errors="replace") for field in fields[index:index + 4]
            )
            iso_date = authored.removesuffix("Z") + "+00:00" if authored.endswith("Z") else authored
            commits.append(Commit(sha, datetime.fromisoformat(iso_date), author, subject))
    except ValueError as error:
        raise GitError(f"invalid Git date: {error}") from error
    return commits
