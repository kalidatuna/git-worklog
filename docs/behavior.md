# Behavior

The report reads the current local repository history with `git log`. It
does not query GitHub, inspect uncommitted changes, or infer issue or pull
request activity. Merge commits are excluded unless requested.
Repositories using SHA-1 or SHA-256 object IDs are supported when the installed
Git supports their format. JSON and Python commit records retain the full ID
(40 or 64 hexadecimal characters). Markdown displays the first seven characters.
The selected repository path takes precedence over inherited `GIT_DIR`,
`GIT_WORK_TREE`, `GIT_COMMON_DIR`, `GIT_OBJECT_DIRECTORY`, and `GIT_SHALLOW_FILE`
settings, including when run from a Git hook. Object lookup uses the selected
repository's object store, including its common object store when the path is
a linked worktree.
These variables are removed only from the child Git processes, leaving the
caller's environment intact.
Shallow-history boundaries also come from the selected repository rather than
an inherited shallow-file override. A shallow clone reports only the history
available within its own boundary; the command does not fetch missing commits.
Commits with empty messages are counted and keep an empty subject in the output.
The default HEAD traversal produces an empty report if the current branch has
no commits. Use `--all` to include commits from other local refs in that case.
Directories outside a Git repository still produce an error.

Filtering uses author timestamps and a rolling interval of N 24-hour days.
The Python API converts timezone-aware reference times to UTC before calculating
the window. Ordering also uses UTC instants, so daylight-saving transitions and
repeated local hours do not change the window length or chronological order.
Dates in output are converted to UTC, so a commit near midnight may appear on
a different day than in your local timezone. Future-dated commits are omitted.
The author filter matches a case-insensitive substring of the author name.
A date window larger than the representable calendar includes all past commits
instead of overflowing; future-dated commits remain excluded.

The command reads HEAD-reachable commits, or all local refs with `--all`. Large repositories may take longer.
Markdown escapes report names, author names, and subjects as literal text and
collapses embedded whitespace onto a single line. Other ASCII and C1 control
characters are shown as literal `\xNN` escapes so they cannot act as terminal
commands when viewing the Markdown text. Ordinary Unicode text, including emoji
with joiners, is preserved. JSON preserves original text
and writes readable Unicode. Review repository content before publishing.

## Report options

- `--name TEXT` overrides the Markdown heading only; it does not change filtering.
- `--limit N` accepts a nonnegative integer. Aggregates cover the full selected
  period. JSON adds `omitted_commits` when entries are hidden; Markdown reports
  the omitted count. Entries remain in newest author-timestamp order.
- `--summary-only` removes the Markdown changes section and the JSON `commits`
  key. When combined with `--limit`, aggregate-only output takes precedence.
- `--version` prints the package version without reading a repository.
- Option names must be spelled out; abbreviated flags are rejected.

Reports written with `--output` use UTF-8 and an atomic replacement in the
destination directory. Existing file permissions are retained. A failed write
leaves the previous report intact and removes the temporary file. The parent
directory must already exist. Existing destinations must be regular files;
symbolic links, directories, named pipes, sockets, and device paths are rejected
before creating a temporary report. To send a report through a pipe, use stdout
(`--output -`) with shell redirection instead.
The command reports input, Git, and file-output failures with exit status 2.

JSON sent to stdout uses Unicode escapes when the report cannot be represented
by the stream's encoding. Decoding the JSON recovers the original names and
subjects. UTF-8 stdout and file reports keep readable Unicode. If Markdown does
not fit the stdout encoding, the command returns 2 before writing the report and
directs you to `--output`, which writes a UTF-8 file independently of the terminal.

Git notes and user-configured log output encodings do not alter parsed records.
Signature verification text is suppressed even when `log.showSignature` is enabled,
so signed commits retain their full commit IDs in reports. Worklog generation does
not verify signatures; use `git verify-commit` separately when verification is needed.
The Python filtering API requires timezone-aware reference and commit timestamps.
