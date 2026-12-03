"""YouTube audio search and MP3 download via yt-dlp and ffmpeg."""

from __future__ import annotations

import glob
import itertools
import logging
import os
import shutil
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .exceptions import FFmpegNotFoundError, InvalidQueryError, YouTubeError
from .models import Track
from .utils import build_track_filename, generate_search_queries

log = logging.getLogger(__name__)

_USER_AGENT = "fastmusic/0.1 (+https://pypi.org/project/fastmusic/)"


@dataclass(frozen=True, slots=True)
class YouTubeVideo:
    """A lightweight YouTube search result."""

    id: str
    title: str
    url: str
    duration: int | None = None
    uploader: str | None = None


class _YtDlpLogger:
    """Route yt-dlp output to the standard :mod:`logging` module."""

    def debug(self, message: str) -> None:
        text = str(message)
        if text.startswith("[debug] "):
            text = text[8:]
        log.debug(text)

    def info(self, message: str) -> None:
        self.debug(message)

    def warning(self, message: str) -> None:
        log.warning(str(message))

    def error(self, message: str) -> None:
        log.error(str(message))


def find_ffmpeg(*extra_paths: str | Path) -> Path | None:
    """Find an ffmpeg executable without depending on a particular OS."""
    candidates: list[str | Path | None] = [
        os.environ.get("FASTMUSIC_FFMPEG"),
        os.environ.get("FFMPEG_PATH"),
        *extra_paths,
        shutil.which("ffmpeg"),
        Path.cwd() / "ffmpeg.exe",
        Path.cwd() / "ffmpeg",
    ]

    for candidate in candidates:
        if not candidate:
            continue

        path = Path(candidate).expanduser()
        if path.is_file():
            return path
        if path.is_dir():
            for name in ("ffmpeg.exe", "ffmpeg"):
                nested = path / name
                if nested.is_file():
                    return nested
            continue

        located = shutil.which(str(candidate))
        if located:
            return Path(located)
    return None


def _escape_template(value: str) -> str:
    """Escape percent signs for yt-dlp's output template syntax."""
    return value.replace("%", "%%")


def _find_output(target: Path) -> Path | None:
    if target.is_file() and target.stat().st_size > 0:
        return target

    base = target.with_suffix("")
    pattern = f"{glob.escape(str(base))}.*"
    matches = [
        Path(item)
        for item in glob.glob(pattern)
        if Path(item).suffix.lower() == ".mp3" and Path(item).stat().st_size > 0
    ]
    if not matches:
        return None
    return max(matches, key=lambda item: item.stat().st_mtime)


class YouTubeDownloader:
    """Download the best available audio from YouTube and convert it to MP3.

    ``ydl_factory`` is an injection point for tests. It receives the yt-dlp
    options dictionary and must return an object with an ``extract_info``
    method and an optional ``close`` method.
    """

    def __init__(
        self,
        *,
        output_dir: str | Path | None = None,
        ffmpeg_path: str | Path | None = None,
        timeout: float = 30.0,
        retries: int = 3,
        audio_quality: str = "0",
        ydl_factory: Callable[[dict[str, Any]], Any] | None = None,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        if retries < 0:
            raise ValueError("retries must be non-negative")

        self.output_dir = Path(output_dir).expanduser() if output_dir is not None else Path.cwd()
        self._ffmpeg_path = Path(ffmpeg_path).expanduser() if ffmpeg_path is not None else None
        self._timeout = timeout
        self._retries = retries
        self._audio_quality = audio_quality
        self._ydl_factory = ydl_factory or self._default_ydl_factory

    @property
    def ffmpeg_path(self) -> Path | None:
        """The ffmpeg path configured for this downloader, if any."""
        return self._ffmpeg_path

    @staticmethod
    def _default_ydl_factory(options: dict[str, Any]) -> Any:
        try:
            import yt_dlp
        except ImportError as exc:  # pragma: no cover - dependency is required
            raise YouTubeError("yt-dlp is not installed; run 'pip install yt-dlp'") from exc
        return yt_dlp.YoutubeDL(options)

    def _require_ffmpeg(self) -> Path:
        path = self._ffmpeg_path or find_ffmpeg()
        if path is None or not path.is_file():
            raise FFmpegNotFoundError(
                "ffmpeg executable was not found. Install ffmpeg or pass ffmpeg_path=..."
            )
        return path

    def download(
        self,
        track: Track,
        *,
        destination: str | Path | None = None,
        overwrite: bool = False,
        queries: Sequence[str] | None = None,
    ) -> Path:
        """Download *track* and return the resulting MP3 path."""
        if destination is None:
            target = self.output_dir / build_track_filename(track.artist.name, track.title)
        else:
            target = Path(destination).expanduser()
            if target.exists() and target.is_dir():
                target = target / build_track_filename(track.artist.name, track.title)

        if target.suffix.lower() != ".mp3":
            target = target.with_suffix(".mp3")
        target.parent.mkdir(parents=True, exist_ok=True)

        if not overwrite:
            existing = _find_output(target)
            if existing is not None:
                return existing

        previous_mtime = target.stat().st_mtime_ns if target.exists() else None
        ffmpeg = self._require_ffmpeg()
        search_queries = (
            list(queries)
            if queries is not None
            else generate_search_queries(track.artist.name, track.title)
        )
        if not search_queries:
            raise InvalidQueryError("no search queries were generated")

        base = target.with_suffix("")
        outtmpl = f"{_escape_template(str(base))}.%(ext)s"
        options: dict[str, Any] = {
            "format": "bestaudio/best",
            "outtmpl": outtmpl,
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": self._audio_quality,
                }
            ],
            "ffmpeg_location": str(ffmpeg),
            "prefer_ffmpeg": True,
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "noplaylist": True,
            "playlist_items": "1",
            "default_search": "ytsearch1",
            "overwrites": overwrite,
            "retries": self._retries,
            "fragment_retries": self._retries,
            "socket_timeout": self._timeout,
            "logger": _YtDlpLogger(),
            "http_headers": {"User-Agent": _USER_AGENT},
        }

        downloader = self._ydl_factory(options)
        last_error: Exception | None = None
        try:
            for query in search_queries:
                log.info("Searching YouTube: %s", query)
                try:
                    downloader.extract_info(query, download=True)
                except Exception as exc:
                    last_error = exc
                    log.warning("yt-dlp failed for %r: %s", query, exc)

                found = _find_output(target)
                if found is not None and (
                    previous_mtime is None or found.stat().st_mtime_ns != previous_mtime
                ):
                    log.info("Downloaded %s", found)
                    return found
        finally:
            close = getattr(downloader, "close", None)
            if callable(close):
                close()

        message = f"could not download {track.display_name!r} from YouTube"
        if last_error is not None:
            raise YouTubeError(message) from last_error
        raise YouTubeError(message)

    def search(self, query: str, limit: int = 5) -> list[YouTubeVideo]:
        """Search YouTube without downloading."""
        normalized = (query or "").strip()
        if not normalized:
            raise InvalidQueryError("search query cannot be empty")
        if limit < 1:
            return []

        options: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "skip_download": True,
            "noplaylist": True,
            "extract_flat": "in_playlist",
            "default_search": "ytsearch",
            "logger": _YtDlpLogger(),
            "http_headers": {"User-Agent": _USER_AGENT},
        }

        downloader = self._ydl_factory(options)
        try:
            info = downloader.extract_info(f"ytsearch{limit}:{normalized}", download=False)
        except Exception as exc:
            raise YouTubeError(f"YouTube search failed: {exc}") from exc
        finally:
            close = getattr(downloader, "close", None)
            if callable(close):
                close()

        if not isinstance(info, dict):
            raise YouTubeError("unexpected yt-dlp response")

        entries = info.get("entries") or []
        results: list[YouTubeVideo] = []
        for entry in itertools.islice(entries, limit):
            if not isinstance(entry, dict):
                continue
            video_id = str(entry.get("id") or "")
            url = (
                entry.get("webpage_url")
                or entry.get("url")
                or (f"https://www.youtube.com/watch?v={video_id}" if video_id else "")
            )
            if not video_id and not url:
                continue
            duration = entry.get("duration")
            results.append(
                YouTubeVideo(
                    id=video_id,
                    title=str(entry.get("title") or "Unknown"),
                    url=str(url),
                    duration=int(duration) if isinstance(duration, (int, float)) else None,
                    uploader=str(entry["uploader"]) if entry.get("uploader") else None,
                )
            )
        return results


__all__ = ["YouTubeDownloader", "YouTubeVideo", "find_ffmpeg"]
