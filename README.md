# Git Worklog

Generate a concise work summary from a local Git repository. The tool groups
commits by UTC day, counts commits by author, and lists their subjects. It
reads local history only and has no third-party Python dependencies.

## Install

Python 3.10 or newer and Git must be installed, with `git` available on `PATH`.
Install directly from this repository in a virtual environment.

On Linux or macOS:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install git+https://github.com/kalidatuna/git-worklog.git
git-worklog --version
```

On Windows (PowerShell), activation is optional when using the full executable paths:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install git+https://github.com/kalidatuna/git-worklog.git
.\.venv\Scripts\git-worklog.exe --version
```

The examples below use `git-worklog` from the activated environment. On Windows,
substitute `.\.venv\Scripts\git-worklog.exe`, or activate the environment first.
The installed command can read repositories outside its installation directory.

To run without installing, open a checkout of this repository and run this from
its root instead:

```sh
python3 -m git_worklog /path/to/repo --days 14
```

On Windows, use `py -3 -m git_worklog` for that checkout command. Running the
module outside the checkout requires installing it in the Python environment
being used. See [development](docs/development.md) to install a local checkout
and run its checks.

## Usage

```sh
git-worklog /path/to/repo --days 14
git-worklog /path/to/repo --days 30 --author Datuna --json
git-worklog /path/to/repo --days 7 --output weekly.md
git-worklog /path/to/repo --exclude-author 'dependabot[bot]'
git-worklog /path/to/repo --exclude-subject 'chore(release)' --exclude-subject 'Update lockfile'
git-worklog /path/to/repo --mailmap --summary-only
git-worklog /path/to/repo --first-parent --include-merges
git-worklog /path/to/repo --path src/ --path tests/
git-worklog /path/to/repo --path src/app.py --follow
git-worklog /path/to/repo --revision v1.0..HEAD --days 30
git-worklog /path/to/repo --since 2026-09-01T00:00:00Z --until 2026-10-01T00:00:00Z
```

`--days` selects commits with an author timestamp in the last N days. Merge
commits are skipped by default; use `--include-merges` to include them. The
command exits 0 on success and 2 for invalid input or Git errors. See
[behavior](docs/behavior.md) for timezone and history details.

Report controls:

```sh
git-worklog --version
git-worklog /path/to/repo --name "Weekly engineering" --limit 20
git-worklog /path/to/repo --summary-only --json
```

`--limit N` caps the individual changes shown while keeping all aggregate
counts. Use `--limit 0` to hide entries and retain an omission count, or
`--summary-only` to omit the changes section entirely. See
[development](docs/development.md) for local checks.

The repository path now defaults to the current directory. Use `--all` for all
local refs, `--until` for historical periods, `--grep` for subject matching,
`--oldest-first` for chronological entries, and `--output -` for stdout. See
[history selection](docs/history-selection.md) for examples and exact behavior.

To embed the reader, filters, and report generation in a script, see the
[Python API guide](docs/python-api.md).
