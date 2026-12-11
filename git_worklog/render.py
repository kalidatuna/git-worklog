"""Render a human-readable Markdown worklog."""


import html
import re
from datetime import datetime


def _text(value: str) -> str:
    value = " ".join(value.split())
    # Keep terminal controls visible without changing Unicode format characters.
    value = "".join(
        f"\\x{ord(char):02x}" if ord(char) < 0x20 or 0x7f <= ord(char) <= 0x9f else char
        for char in value
    )
    value = html.escape(value, quote=False)
    return re.sub(r"([\\\x60*_{}\[\]()#+.!|>~-])", r"\\\1", value)


def render_markdown(summary: dict, repository_name: str, days: int, include_changes: bool = True, *, until: datetime | None = None, since: datetime | None = None) -> str:
    period = f"{days} day(s) ending {until.isoformat()}" if until is not None else f"Last {days} day(s)"
    if since is not None:
        period = f"From {since.isoformat()} to {until.isoformat()}" if until is not None else f"Since {since.isoformat()}"
    lines = [
        f"# Worklog: {_text(repository_name)}", "",
        f"{period}, UTC · {summary['total']} commit(s)", "",
        "## Commits by day", "",
    ]
    if summary["by_day"]:
        lines.extend(f"- {day}: {count}" for day, count in summary["by_day"].items())
    else:
        lines.append("- No commits in this period.")
    lines.extend(["", "## Authors", ""])
    if summary["by_author"]:
        lines.extend(f"- {_text(author)}: {count}" for author, count in summary["by_author"].items())
    else:
        lines.append("- No authors in this period.")
    if not include_changes:
        return "\n".join(lines) + "\n"
    lines.extend(["", "## Changes", ""])
    for commit in summary["commits"]:
        day = commit["date_utc"][:10]
        subject = _text(commit["subject"])
        lines.append(f"- {day} `{commit['sha'][:7]}` {subject} ({_text(commit['author'])})")
    if summary.get("omitted_commits"):
        lines.append(f"- {summary['omitted_commits']} additional commit(s) omitted.")
    if not summary["commits"] and not summary.get("omitted_commits"):
        lines.append("- No changes in this period.")
    return "\n".join(lines) + "\n"
