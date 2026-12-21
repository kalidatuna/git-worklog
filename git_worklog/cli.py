"""Command line interface for local worklogs."""

import argparse
import json
import sys
from pathlib import Path
from datetime import datetime, timezone

from . import __version__
from .filtering import recent_commits
from .git import GitError, read_commits
from .output import write_report
from .render import render_markdown
from .summary import summarize


def positive_days(value: str) -> int:
    try:
        days = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("days must be an integer") from error
    if days < 1:
        raise argparse.ArgumentTypeError("days must be at least 1")
    return days


def nonnegative_limit(value: str) -> int:
    try:
        limit = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("limit must be an integer") from error
    if limit < 0:
        raise argparse.ArgumentTypeError("limit must be at least 0")
    return limit


def utc_timestamp(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.removesuffix("Z") + "+00:00" if value.endswith("Z") else value)
        if parsed.tzinfo is None:
            raise ValueError("timezone required")
        return parsed.astimezone(timezone.utc)
    except (ValueError, OverflowError) as error:
        raise argparse.ArgumentTypeError("timestamp must be an ISO 8601 timestamp with a timezone and a representable UTC date") from error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Summarize local Git history", allow_abbrev=False)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("repository", type=Path, nargs="?", default=Path("."),
                        help="repository directory (default: current directory)")
    parser.add_argument("--name", help="override the Markdown report repository name")
    start = parser.add_mutually_exclusive_group()
    start.add_argument("--days", type=positive_days, help="number of days to include (default: 7)")
    start.add_argument("--since", type=utc_timestamp, help="start the period at this ISO 8601 timestamp instead of using --days")
    parser.add_argument("--until", type=utc_timestamp, help="end the rolling window at this ISO 8601 timestamp")
    parser.add_argument("--grep", help="case-insensitive literal substring of the commit subject")
    parser.add_argument("--exclude-subject", action="append", default=[], metavar="TEXT",
                        help="exclude a case-insensitive subject substring; repeat for multiple patterns")
    parser.add_argument("--author", action="append", metavar="NAME",
                        help="match a case-insensitive author name substring; repeat to match any")
    parser.add_argument("--exclude-author", action="append", default=[], metavar="NAME",
                        help="exclude a case-insensitive author name substring; repeat for multiple names")
    parser.add_argument("--include-merges", action="store_true")
    parser.add_argument("--first-parent", action="store_true", help="follow only the first parent at merges")
    parser.add_argument("--mailmap", action="store_true", help="map author aliases using Git mailmap rules")
    history = parser.add_mutually_exclusive_group()
    history.add_argument("--all", dest="all_refs", action="store_true", help="include commits reachable from all refs")
    history.add_argument("--revision", metavar="REV", help="read a Git revision or range instead of HEAD")
    parser.add_argument("--path", action="append", default=[], metavar="PATHSPEC",
                        help="restrict history to this Git pathspec; repeat for multiple paths")
    parser.add_argument("--follow", action="store_true",
                        help="follow renames for a single file; requires exactly one --path")
    parser.add_argument("--oldest-first", action="store_true", help="display matching commits in chronological order")
    parser.add_argument("--limit", type=nonnegative_limit, help="maximum individual commits to display; totals remain complete")
    parser.add_argument("--summary-only", action="store_true", help="omit individual commits from the report")
    parser.add_argument("--json", action="store_true", help="output JSON instead of Markdown")
    parser.add_argument("--output", help="write report to this file; use - for stdout")
    args = parser.parse_args(argv)
    # Defaulting here, not in add_argument: Python 3.10 misses the --since conflict
    # when an explicit --days equals the argparse default.
    if args.days is None:
        args.days = 7
    period_end = args.until
    if args.since is not None:
        period_end = period_end or datetime.now(timezone.utc)
        if args.since > period_end:
            parser.error("--since must not be later than the period end")
    if any(not value.strip() for value in args.exclude_author):
        parser.error("--exclude-author requires a nonempty name")
    if any(not value.strip() for value in args.exclude_subject):
        parser.error("--exclude-subject requires nonempty text")
    if args.follow and (len(args.path) != 1 or not args.path[0]):
        parser.error("--follow requires exactly one nonempty --path")
    if args.follow and args.all_refs:
        parser.error("--follow cannot be combined with --all")
    if any(not value for value in args.path):
        parser.error("--path requires a nonempty pathspec")
    if args.revision is not None and not args.revision.strip():
        parser.error("--revision requires a nonempty revision or range")
    try:
        is_directory = args.repository.is_dir()
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if not is_directory:
        parser.error("repository must be a directory")
    try:
        commits = read_commits(args.repository, include_merges=args.include_merges,
                               all_refs=args.all_refs, use_mailmap=args.mailmap,
                               first_parent=args.first_parent, paths=args.path,
                               revision=args.revision, follow=args.follow)
    except GitError as error:
        parser.error(str(error))
    selected = recent_commits(commits, args.days, args.author, now=period_end,
                              subject=args.grep, exclude_authors=args.exclude_author,
                              exclude_subjects=args.exclude_subject,
                              since=args.since)
    if args.oldest_first:
        selected = list(reversed(selected))
    summary = summarize(selected)
    if period_end is not None:
        summary["period_end_utc"] = period_end.isoformat()
    if args.since is not None:
        summary["period_start_utc"] = args.since.isoformat()
    if args.limit is not None and not args.summary_only:
        omitted = max(0, summary["total"] - args.limit)
        summary["commits"] = summary["commits"][:args.limit]
        if omitted:
            summary["omitted_commits"] = omitted
    if args.summary_only:
        summary.pop("commits")
    result = (
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n" if args.json
        else render_markdown(summary, args.name if args.name is not None else args.repository.resolve().name, args.days, include_changes=not args.summary_only, until=period_end, since=args.since)
    )
    # Compare the raw argument so a file path like "./-" stays a file path.
    if args.output is not None and args.output != "-":
        try:
            write_report(Path(args.output), result)
        except (OSError, ValueError) as error:
            parser.error(str(error))
    else:
        # Check before writing, so a restrictive console cannot produce a
        # partial report or silently replace characters in JSON field values.
        encoding = getattr(sys.stdout, "encoding", None)
        if encoding:
            try:
                result.encode(encoding)
            except UnicodeEncodeError:
                if args.json:
                    result = json.dumps(summary, indent=2, ensure_ascii=True) + "\n"
                else:
                    parser.error("stdout encoding cannot represent report text; use --output to write UTF-8")
        print(result, end="")
    return 0
