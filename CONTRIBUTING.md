# Contributing to fastmusic

Thanks for taking the time to improve fastmusic.

## Development setup

```bash
git clone https://github.com/vlad-abobus/FastMusicAPI.git
cd FastMusicAPI
python -m venv .venv
```

Activate the environment:

```bash
# Windows
.venv\Scripts\activate

# Linux / macOS
source .venv/bin/activate
```

Install the package with development dependencies:

```bash
pip install -e ".[dev]"
```

## Checks

Run the same checks as CI before opening a pull request:

```bash
pytest
pytest --cov=fastmusic --cov-report=term-missing
ruff check .
ruff format --check .
mypy
```

Tests must stay fully offline. Mock Deezer, HTTP sessions, `yt-dlp` and
tagging instead of making network calls.

## Pull requests

- Keep each pull request focused on one change.
- Add or update tests for behavior changes.
- Keep the public API fully typed.
- Update `CHANGELOG.md` under `[Unreleased]` for user-visible changes.
- Make sure the GitHub Actions CI is green.

## Reporting bugs

Open an issue at
https://github.com/vlad-abobus/FastMusicAPI/issues and include:

- operating system and Python version;
- package version;
- the command or code that failed;
- the full traceback or error message.

Do not include Deezer or PyPI secrets in issues.

## Security

Please report vulnerabilities privately as described in
[SECURITY.md](SECURITY.md).
