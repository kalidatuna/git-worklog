# Selecting history

The repository path is optional and defaults to the current directory. By
default, Git reads commits reachable from HEAD, excluding merge commits.

```sh
git-worklog
git-worklog /path/to/repo --all --include-merges
```

`--all` includes all refs visible in the local repository, including local
branches and remote-tracking refs. It does not fetch remote changes. Git notes
and other non-branch refs can also contribute reachable commits.

To read another branch, tag, commit, or a Git revision range without checking it out:

```sh
git-worklog --revision feature --days 30
git-worklog --revision v1.0..HEAD --path src/ --json
```

`--revision REV` replaces the default HEAD traversal and cannot be combined with
`--all`. In `A..B`, Git selects commits reachable from B but not from A. Names
are treated as revisions even if a file has the same name. Empty or invalid
revisions return exit status 2, including in an initialized repository with no
commits; a valid range containing no commits produces an empty report.
The current checkout and working files are unchanged.

Date filters still apply, including the default seven-day window. Increase
`--days` or use `--since` and `--until` when reporting older ranges. Path filters,
merge controls, author filters, counts, and display limits also retain their
usual behavior. The Python API accepts `read_commits(..., revision="v1.0..HEAD")`.

To summarize the main line of development through merges:

```sh
git-worklog --first-parent --include-merges
```

`--first-parent` follows only the first parent of each merge. Commits reachable
only through the other merge parents are omitted. Merge commits remain hidden
unless `--include-merges` is also supplied. Filters, counts, and display limits
apply after this history selection; entry ordering still uses author timestamps.
With `--all`, every ref remains a traversal root, so a topic branch can contribute
its own commits even when its merge's second-parent path is skipped.
The Python API accepts `read_commits(..., first_parent=True)`.

## Bare repositories

You can read a local bare repository directly, without creating a working tree:

```sh
git-worklog /path/to/project.git --all --json
git-worklog /path/to/project.git --revision main..topic --path src/
```

The default traversal starts at that repository's HEAD. `--all`, revision ranges,
path filters, date windows, and display limits work as with a normal checkout.
Pathspecs refer to paths in the committed trees. Running inside the bare
repository also works when the repository argument is omitted. An initialized
empty bare repository produces an empty report. Generating a report does not
check out files, change HEAD or branch refs, or fetch remote history.

## Files and directories

```sh
git-worklog /path/to/repo --path src/ --path tests/ --json
git-worklog /path/to/repo --path ':(glob)docs/*.md'
git-worklog /path/to/repo --path=-notes.txt
```

`--path PATHSPEC` restricts Git history to selected files or directories. Repeat
the option to include multiple paths; a commit matching more than one path is
counted once. Pathspecs are relative to the selected repository directory and
use Git's pathspec syntax. Quote patterns to prevent shell expansion. Use
`--path=VALUE` for a value beginning with a hyphen. Empty pathspecs are argument
errors; an unmatched path produces an empty report.

Git applies its normal path-history simplification. Renames are not followed
automatically, even when Git's `log.follow` configuration is enabled.
The restriction combines with `--all` and `--first-parent`, and
applies before author/date filters, summary counts, and display limits. Omitting
`--path` preserves the full selected history. The Python API accepts
`read_commits(..., paths=["src/", "tests/"])`.
For a single pathspec, `read_commits(..., paths="src/app.py")` is also accepted.

To include a file's history under its previous names:

```sh
git-worklog /path/to/repo --path src/app.py --follow
git-worklog /path/to/repo --revision v1.0..HEAD --path src/app.py --follow --json
```

`--follow` requires exactly one nonempty `--path` and cannot be combined with
`--all`, whose multiple traversal roots can interrupt rename tracking. Supply a
single file name as it appears at the selected revision; this is Git's single-file rename
traversal, rather than a way to follow every file in a directory or pattern.
Git detects renames from file similarity, and results can be limited in
nonlinear history. Revision ranges still bound the selected commits. Date and
author filters, summary counts, and display limits apply afterward, including
commits found under earlier names. The command does not rename or check out
working files. The Python API accepts
`read_commits(..., paths=["src/app.py"], follow=True)` and raises `GitError` if
there is not exactly one nonempty pathspec.

## Historical periods

```sh
git-worklog --days 7 --until 2026-10-01T00:00:00Z
```

`--until` requires a timezone-aware ISO 8601 timestamp. It ends the rolling
N-day interval at that instant. Both endpoints are inclusive. The Markdown
heading includes the requested endpoint; JSON adds `period_end_utc` in UTC.
Without `--until`, the endpoint is the current clock time.

For an exact range, supply `--since` instead of `--days`:

```sh
git-worklog --since 2026-09-01T00:00:00Z --until 2026-10-01T00:00:00Z
```

`--since` uses the same timezone-aware timestamp syntax as `--until`. Both
endpoints are inclusive. Omitting `--until` captures the current time once as
the endpoint. A start later than the endpoint, or combining `--since` with
`--days`, is an argument error. Markdown labels the exact range; JSON includes
`period_start_utc` and `period_end_utc`. Filters and summary counts use that range
before any display limit. The Python `recent_commits` API accepts `since` as a
keyword argument overriding the rolling `days` cutoff.

## Names, subjects, and order

```sh
git-worklog --author Ada --grep '[API]' --oldest-first --limit 10
```

`--author` and `--grep` are case-insensitive literal substring filters. Repeat
`--author` to include any matching name, for example `--author Ada --author Bob`.
A commit that matches several names is counted once. The author selection
combines with the subject filter and the date window.
`--grep` searches the commit subject, not the message body. It does not use
regular expressions. Counts cover only matching commits.

Use repeatable `--exclude-author NAME` options to omit unwanted authors:

```sh
git-worklog --exclude-author 'dependabot[bot]' --exclude-author 'Release Bot'
```

Each exclusion is a case-insensitive literal substring of the author name, with
surrounding whitespace trimmed. A match against any exclusion removes the commit,
even if `--author` and `--grep` match it. Empty or whitespace-only exclusions are
argument errors. Exclusions apply before summary counts and display limits, so
totals, day counts, and author counts describe only the remaining commits.
The Python filtering API accepts the same filters through `exclude_authors`.

To omit routine changes by their subject, use repeatable `--exclude-subject TEXT`
options:

```sh
git-worklog --exclude-subject 'chore(release)' --exclude-subject 'Update lockfile'
```

These are case-insensitive literal substrings, with surrounding whitespace
trimmed; parentheses and other punctuation have no special meaning. A match
against any exclusion removes the commit, even when `--grep` and `--author`
match it. Subject and author exclusions can be combined. Empty or whitespace-only
subject exclusions are argument errors. Exclusions apply before summary counts
and display limits, and search only the subject, not the message body.
The Python filtering API accepts `exclude_subjects` with the same behavior.

The default entry order is newest first. `--oldest-first` reverses matching
entries before `--limit` applies. Counts still cover all matching commits.
Aggregate day counts remain newest-day first, regardless of entry order.

## Author aliases

```sh
git-worklog --mailmap --author 'Canonical Name'
```

`--mailmap` applies Git's mailmap rules to author names before filtering and
aggregation. For example, this `.mailmap` entry groups an old email identity under
one canonical name:

```text
Canonical Name <canonical@example.test> <old@example.test>
```

Both `--author` and `--exclude-author` match the mapped name when this option is
enabled. JSON and Markdown reports use that name too. Without `--mailmap`, names
remain as recorded in each commit. Commit IDs, dates, and subjects are preserved.
The Python API provides the same option as `read_commits(..., use_mailmap=True)`.
Git reads its current mailmap rules, including configured mailmap sources; the
mapping is not selected from the historical `--until` date.

## Output destination

```sh
git-worklog --json --output -
git-worklog --output weekly.md
```

`--output -` prints to standard output. To write a file named `-` in the
current directory, use `--output ./-`. An absolute path such as
`--output /path/to/-` also works. File destinations use the atomic replacement
behavior described in [behavior](behavior.md).
