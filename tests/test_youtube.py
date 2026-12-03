from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from fastmusic.exceptions import FFmpegNotFoundError, InvalidQueryError, YouTubeError
from fastmusic.models import Artist, Track
from fastmusic.youtube import YouTubeDownloader, find_ffmpeg


class FakeYDL:
    def __init__(
        self,
        options: dict[str, Any],
        *,
        info: Any = None,
        error: Exception | None = None,
        on_download: Any = None,
    ) -> None:
        self.options = options
        self.info = info
        self.error = error
        self.on_download = on_download
        self.calls: list[tuple[str, bool]] = []
        self.closed = False

    def extract_info(self, query: str, *, download: bool = False) -> Any:
        self.calls.append((query, download))
        if self.error is not None:
            raise self.error
        if download and self.on_download is not None:
            self.on_download(self.options, query)
        return self.info

    def close(self) -> None:
        self.closed = True


def make_track() -> Track:
    return Track(
        title="Get Lucky",
        artist=Artist(name="Daft Punk"),
        album=None,
    )


def test_download_builds_mp3_with_expected_options(tmp_path: Path) -> None:
    ffmpeg = tmp_path / "ffmpeg.exe"
    ffmpeg.write_bytes(b"ffmpeg")
    target = tmp_path / "output.mp3"
    holders: list[FakeYDL] = []

    def on_download(options: dict[str, Any], query: str) -> None:
        target.write_bytes(b"mp3-data")

    def factory(options: dict[str, Any]) -> FakeYDL:
        ydl = FakeYDL(options, on_download=on_download)
        holders.append(ydl)
        return ydl

    downloader = YouTubeDownloader(ffmpeg_path=ffmpeg, ydl_factory=factory)
    result = downloader.download(make_track(), destination=target)

    assert result == target
    assert target.read_bytes() == b"mp3-data"
    options = holders[0].options
    assert options["format"] == "bestaudio/best"
    assert options["postprocessors"][0]["preferredcodec"] == "mp3"
    assert options["ffmpeg_location"] == str(ffmpeg)
    assert holders[0].closed is True
    assert holders[0].calls == [("Daft Punk - Get Lucky", True)]


def test_download_reuses_existing_file_without_ffmpeg(tmp_path: Path) -> None:
    target = tmp_path / "already.mp3"
    target.write_bytes(b"existing")
    downloader = YouTubeDownloader(
        ffmpeg_path=tmp_path / "missing-ffmpeg",
        ydl_factory=lambda options: pytest.fail("yt-dlp must not be called"),
    )

    assert downloader.download(make_track(), destination=target) == target


def test_download_requires_ffmpeg(tmp_path: Path) -> None:
    downloader = YouTubeDownloader(
        ffmpeg_path=tmp_path / "missing-ffmpeg",
        ydl_factory=lambda options: pytest.fail("yt-dlp must not be called"),
    )
    with pytest.raises(FFmpegNotFoundError):
        downloader.download(make_track(), destination=tmp_path / "new.mp3")


def test_download_failure_raises_youtube_error(tmp_path: Path) -> None:
    ffmpeg = tmp_path / "ffmpeg.exe"
    ffmpeg.write_bytes(b"ffmpeg")
    factory = lambda options: FakeYDL(options, error=RuntimeError("network"))  # noqa: E731
    downloader = YouTubeDownloader(ffmpeg_path=ffmpeg, ydl_factory=factory)

    with pytest.raises(YouTubeError) as info:
        downloader.download(make_track(), destination=tmp_path / "new.mp3")

    assert isinstance(info.value.__cause__, RuntimeError)


def test_search_returns_videos(tmp_path: Path) -> None:
    info = {
        "entries": [
            {
                "id": "abc",
                "title": "Daft Punk - Get Lucky",
                "webpage_url": "https://www.youtube.com/watch?v=abc",
                "duration": 248,
                "uploader": "Daft Punk",
            },
            {"id": "def", "title": "Second"},
            "not-a-dict",
        ]
    }
    holder: list[FakeYDL] = []

    def factory(options: dict[str, Any]) -> FakeYDL:
        ydl = FakeYDL(options, info=info)
        holder.append(ydl)
        return ydl

    downloader = YouTubeDownloader(ydl_factory=factory)
    videos = downloader.search("Daft Punk", limit=2)

    assert len(videos) == 2
    assert videos[0].id == "abc"
    assert videos[0].duration == 248
    assert videos[0].uploader == "Daft Punk"
    assert videos[1].url == "https://www.youtube.com/watch?v=def"
    assert holder[0].calls == [("ytsearch2:Daft Punk", False)]


def test_search_rejects_empty_query() -> None:
    downloader = YouTubeDownloader(ydl_factory=lambda options: pytest.fail("unexpected call"))
    with pytest.raises(InvalidQueryError):
        downloader.search("   ")
    assert downloader.search("query", limit=0) == []


def test_search_wraps_errors() -> None:
    downloader = YouTubeDownloader(
        ydl_factory=lambda options: FakeYDL(options, error=RuntimeError("offline"))
    )
    with pytest.raises(YouTubeError):
        downloader.search("query")


def test_find_ffmpeg_from_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    executable = tmp_path / "ffmpeg.exe"
    executable.write_bytes(b"ffmpeg")
    monkeypatch.setenv("FASTMUSIC_FFMPEG", str(executable))
    assert find_ffmpeg() == executable


def test_find_ffmpeg_from_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    directory = tmp_path / "bin"
    directory.mkdir()
    executable = directory / "ffmpeg.exe"
    executable.write_bytes(b"ffmpeg")
    monkeypatch.setenv("FASTMUSIC_FFMPEG", str(directory))
    assert find_ffmpeg() == executable
