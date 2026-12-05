# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.1] - 2026-12-05

Maintenance release; no changes to the public API or library behavior.

### Fixed

- Release workflow now sets `GH_REPO`, so built distributions are attached to
  GitHub Releases.

### Changed

- Updated GitHub Actions used by the CI and release workflows.

## [0.1.0] - 2026-12-03

### Added

- Deezer search for tracks, albums and artists, plus combined search.
- Deezer charts, artist top tracks and related artists.
- Metadata lookups for tracks, albums and artists.
- Direct 30-second preview downloads with atomic writes.
- Full track downloads through `yt-dlp` with MP3 conversion via `ffmpeg`.
- ID3 tagging (`TIT2`, `TPE1`, `TALB`, `TPE2`) and high-quality Deezer
  cover art (`APIC`) through `mutagen`.
- `FastMusicClient` with configurable directories, timeouts, throttling and
  a custom downloader.
- Top-level convenience API with a lazily created shared client.
- CLI entry point `fastmusic` and `python -m fastmusic`.
- Fully typed public models and `py.typed` marker.
- Offline test suite, ruff, mypy and build configuration.
- Bilingual Russian/English README and `docs/index.html` site.

[Unreleased]: https://github.com/vlad-abobus/FastMusicAPI/compare/v0.1.1...HEAD
[0.1.1]: https://github.com/vlad-abobus/FastMusicAPI/releases/tag/v0.1.1
[0.1.0]: https://github.com/vlad-abobus/FastMusicAPI/releases/tag/v0.1.0
