# Using Git Worklog from Python

Install the package in the Python environment running your script, or run from
a source checkout. Git must be available on `PATH`, just as for the CLI.

The pipeline has separate steps: read local Git history, select commits,
summarize the selection, and render or save the report. This example reads the
repository in the current directory and prints a seven-day Markdown worklog:

```python
from datetime import datetime, timezone
from pathlib import Path

from git_worklog.filtering import recent_commits
from git_worklog.git import GitError, read_commits
from git_worklog.render import render_markdown
from git_worklog.summary import summarize

repository = Path(".")
days = 7
period_end = datetime.now(timezone.utc)

try:
    commits = read_commits(repository)
    selected = recent_commits(
        commits, days, now=period_end, exclude_authors=["[bot]"],
    )
except (GitError, ValueError) as error:
    raise SystemExit(str(error)) from error

summary = summarize(selected)
markdown = render_markdown(
    summary, repository.resolve().name, days, until=period_end,
)
print(markdown, end="")
```

Capture the period endpoint once, as above, so filtering and the report heading
describe the same interval. `days` and `until` in `render_markdown` describe the
heading; rendering does not perform date filtering.

## Data and selection

`read_commits` returns a list of frozen `git_worklog.model.Commit` records:

| Field | Meaning |
| --- | --- |
| `sha` | Full Git commit ID |
| `authored_at` | Timezone-aware author timestamp |
| `author` | Author name, optionally mapped with mailmap |
| `subject` | Commit subject, including an empty string for an empty subject |

By default, history is reachable from HEAD and excludes merge commits.
`read_commits` accepts keyword options `all_refs`, `first_parent`, `use_mailmap`,
`paths`, `follow`, and `revision`; `include_merges` enables merge commits.
`paths` accepts one pathspec string, such as `paths="src/app.py"`, or a sequence
of strings, such as `paths=["src/", "tests/"]`.
Use `follow=True` with exactly one nonempty file path in `paths` to include
history under previous names; `follow` cannot be combined with `all_refs=True`.
A revision cannot be combined with `all_refs=True`. Bare repositories are supported. Reading does
not fetch remote history or inspect uncommitted changes. See
[history selection](history-selection.md) for range and pathspec semantics.

`recent_commits` returns matching records in newest author-timestamp order.
`days` must be at least 1. Reference times and commit timestamps must be timezone
aware; comparisons use UTC instants and both endpoints are inclusive. Future
commits are excluded. To use an exact start, pass `since` as well as `now`;
`since` replaces the rolling cutoff, while `days` must still be positive.

The `author` and `subject` filters match case-insensitive literal substrings.
Pass `author=["Ada", "Bob"]` to include commits that match either author name.
`exclude_authors` and `exclude_subjects` accept one substring or a sequence,
for example `exclude_authors="bot"` or `exclude_subjects=["release", "merge"]`.
They trim surrounding whitespace, reject blank entries, and take precedence over
positive filters. Pass the same `since` and endpoint to `render_markdown` when
labeling an exact range.

## Summary and output

`summarize(selected)` returns `total`, `by_day`, `by_author`, and `commits`.
Day keys are UTC dates. Each commit dictionary contains `sha`, `date_utc`,
`author`, and `subject`. The function counts every supplied record and preserves
their list order; it does not apply filters or display limits itself.

The summary can be serialized with the standard library's `json.dumps`.
Unlike the CLI's report assembly, `summarize` does not add period metadata or
omission counts. The Markdown renderer escapes repository text for display;
the summary retains the original author names and subjects.

To save the Markdown from the first example, continue with:

```python
from git_worklog.output import write_report

write_report(Path("weekly.md"), markdown)
```

`write_report` writes UTF-8 using an atomic replacement and preserves an existing
file's permissions. Its parent directory must exist. It rejects symbolic links
and other non-regular destinations; file-output failures raise exceptions such
as `OSError` or `ValueError` for the calling application to handle. See
[behavior](behavior.md) for output details. The CLI converts its input and
file-output failures to exit status 2; these Python functions do not return CLI
exit codes.
