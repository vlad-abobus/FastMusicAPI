"""High-level client combining Deezer, yt-dlp and mutagen."""

from __future__ import annotations

import logging
import os
import shutil
from collections.abc import Sequence
from pathlib import Path

import requests

from .deezer import DeezerService
from .exceptions import (
    DownloadError,
    PreviewUnavailableError,
    TaggingError,
    TrackNotFoundError,
)
from .models import (
    Album,
    Artist,
    DownloadKind,
    DownloadResult,
    SearchResults,
    Track,
)
from .tagger import fetch_cover, tag_mp3
from .utils import build_track_filename
from .youtube import YouTubeDownloader

log = logging.getLogger(__name__)

_USER_AGENT = "fastmusic/0.1 (+https://pypi.org/project/fastmusic/)"
_FILE_SUFFIXES = frozenset({".mp3", ".m4a", ".flac", ".wav", ".ogg", ".opus"})


class FastMusicClient:
    """Configurable entry point for all fastmusic operations.

    Parameters
    ----------
    token:
        Optional Deezer access token. Falls back to the environment.
    download_dir:
        Directory for full tracks. Defaults to ``FASTMUSIC_DOWNLOAD_DIR`` or
        ``./downloads``.
    preview_dir:
        Directory for previews. Defaults to ``<download_dir>/previews``.
    throttle_interval:
        Minimum delay between Deezer API calls, in seconds.
    ffmpeg_path:
        Explicit ffmpeg executable. When omitted, ffmpeg is discovered in
        ``PATH`` and common locations.
    deezer / downloader:
        Injection points for advanced use and tests.
    session:
        Optional ``requests.Session`` used for previews and covers.
    timeout:
        HTTP timeout for preview and cover downloads.
    """

    def __init__(
        self,
        token: str | None = None,
        *,
        download_dir: str | Path | None = None,
        preview_dir: str | Path | None = None,
        throttle_interval: float = 0.2,
        ffmpeg_path: str | Path | None = None,
        deezer: DeezerService | None = None,
        downloader: YouTubeDownloader | None = None,
        session: requests.Session | None = None,
        timeout: float = 30.0,
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout must be positive")

        env_download_dir = os.environ.get("FASTMUSIC_DOWNLOAD_DIR")
        self.download_dir = Path(
            download_dir if download_dir is not None else (env_download_dir or "downloads")
        ).expanduser()
        self.preview_dir = (
            Path(preview_dir).expanduser()
            if preview_dir is not None
            else self.download_dir / "previews"
        )
        self.timeout = timeout
        self._deezer = deezer or DeezerService(token=token, throttle_interval=throttle_interval)
        self._downloader = downloader or YouTubeDownloader(ffmpeg_path=ffmpeg_path)
        self._session = session

    @property
    def deezer(self) -> DeezerService:
        """The Deezer service used by this client."""
        return self._deezer

    @property
    def downloader(self) -> YouTubeDownloader:
        """The YouTube downloader used by this client."""
        return self._downloader

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(download_dir={str(self.download_dir)!r}, "
            f"preview_dir={str(self.preview_dir)!r})"
        )

    # ------------------------------------------------------------------
    # Deezer passthroughs
    # ------------------------------------------------------------------

    def search(self, query: str, limit: int = 20) -> list[Track]:
        """Search Deezer tracks."""
        return self._deezer.search_tracks(query, limit=limit)

    def search_tracks(self, query: str, limit: int = 20) -> list[Track]:
        """Search Deezer tracks (explicit alias)."""
        return self.search(query, limit=limit)

    def search_albums(self, query: str, limit: int = 20) -> list[Album]:
        """Search Deezer albums."""
        return self._deezer.search_albums(query, limit=limit)

    def search_artists(self, query: str, limit: int = 20) -> list[Artist]:
        """Search Deezer artists."""
        return self._deezer.search_artists(query, limit=limit)

    def search_all(self, query: str, limit: int = 20) -> SearchResults:
        """Search tracks, albums and artists."""
        return self._deezer.search_all(query, limit=limit)

    def charts(self, limit: int = 20) -> list[Track]:
        """Return the Deezer track chart."""
        return self._deezer.charts(limit=limit)

    def artist_top(self, artist_id: int, limit: int = 10) -> list[Track]:
        """Return an artist's top tracks."""
        return self._deezer.artist_top(artist_id, limit=limit)

    def related_artists(self, artist_id: int, limit: int = 10) -> list[Artist]:
        """Return artists related to an artist."""
        return self._deezer.related_artists(artist_id, limit=limit)

    def get_track(self, track_id: int) -> Track:
        """Fetch one track by Deezer ID."""
        return self._deezer.get_track(track_id)

    def get_album(self, album_id: int) -> Album:
        """Fetch one album by Deezer ID."""
        return self._deezer.get_album(album_id)

    def get_artist(self, artist_id: int) -> Artist:
        """Fetch one artist by Deezer ID."""
        return self._deezer.get_artist(artist_id)

    # ------------------------------------------------------------------
    # Downloads
    # ------------------------------------------------------------------

    def _resolve_track(self, track: Track | int) -> Track:
        if isinstance(track, Track):
            return track
        if isinstance(track, int) and not isinstance(track, bool):
            if track <= 0:
                raise TrackNotFoundError(f"invalid track id: {track}")
            return self._deezer.get_track(track)
        raise TypeError("track must be a Track instance or a Deezer track id")

    @staticmethod
    def _resolve_destination(
        destination: str | Path | None,
        default_dir: Path,
        filename: str,
    ) -> Path:
        if destination is None:
            return default_dir / filename

        path = Path(destination).expanduser()
        if path.exists() and path.is_dir():
            return path / filename
        if path.suffix.lower() in _FILE_SUFFIXES:
            return path
        if path.suffix == "":
            return path / filename
        return path

    @staticmethod
    def _preview_filename(track: Track) -> str:
        full_name = build_track_filename(track.artist.name, track.title)
        stem = full_name[:-4] if full_name.lower().endswith(".mp3") else full_name
        return f"{stem} (preview).mp3"

    def preview(
        self,
        track: Track | int,
        destination: str | Path | None = None,
        *,
        overwrite: bool = False,
    ) -> DownloadResult:
        """Download a 30-second Deezer preview as MP3."""
        resolved = self._resolve_track(track)
        path = self._resolve_destination(
            destination, self.preview_dir, self._preview_filename(resolved)
        )

        if not overwrite and path.is_file() and path.stat().st_size > 0:
            return DownloadResult(
                track=resolved,
                path=path,
                kind="preview",
                reused_existing=True,
                size_bytes=path.stat().st_size,
            )

        self._download_preview(resolved, path)
        return DownloadResult(
            track=resolved,
            path=path,
            kind="preview",
            size_bytes=path.stat().st_size,
        )

    def _download_preview(self, track: Track, path: Path) -> None:
        if not track.preview_url:
            raise PreviewUnavailableError(f"track {track.display_name!r} has no Deezer preview")

        http = self._session or requests
        try:
            response = http.get(
                track.preview_url,
                timeout=self.timeout,
                headers={"User-Agent": _USER_AGENT},
            )
        except requests.RequestException as exc:
            raise DownloadError(
                f"could not download preview for {track.display_name!r}: {exc}"
            ) from exc

        status_code = getattr(response, "status_code", 200)
        if not 200 <= status_code < 300:
            raise DownloadError(
                f"preview request for {track.display_name!r} returned HTTP {status_code}"
            )

        data = response.content
        if not isinstance(data, (bytes, bytearray)) or not data:
            raise DownloadError(f"preview for {track.display_name!r} is empty")

        headers = getattr(response, "headers", {}) or {}
        content_type = str(headers.get("Content-Type") or headers.get("content-type") or "")
        if content_type.lower().startswith("text/"):
            raise DownloadError(f"preview for {track.display_name!r} returned {content_type}")

        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".part")
        try:
            temporary.write_bytes(bytes(data))
            temporary.replace(path)
        except OSError as exc:
            temporary.unlink(missing_ok=True)
            raise DownloadError(f"could not save preview to {path}: {exc}") from exc

    def full(
        self,
        track: Track | int,
        destination: str | Path | None = None,
        *,
        overwrite: bool = False,
        embed_tags: bool = True,
        embed_cover: bool = True,
        queries: Sequence[str] | None = None,
    ) -> DownloadResult:
        """Download a full track from YouTube as MP3 and tag it.

        Tagging failures do not delete a successfully downloaded file. In that
        case ``DownloadResult.tagged`` is ``False``.
        """
        resolved = self._resolve_track(track)
        path = self._resolve_destination(
            destination,
            self.download_dir,
            build_track_filename(resolved.artist.name, resolved.title),
        )

        if not overwrite and path.is_file() and path.stat().st_size > 0:
            return DownloadResult(
                track=resolved,
                path=path,
                kind="full",
                reused_existing=True,
                size_bytes=path.stat().st_size,
            )

        path.parent.mkdir(parents=True, exist_ok=True)
        downloaded = self._downloader.download(
            resolved,
            destination=path,
            overwrite=overwrite,
            queries=queries,
        )

        tagged = False
        cover_embedded = False
        if embed_tags:
            cover = None
            if embed_cover and resolved.cover_url:
                cover = fetch_cover(
                    resolved.cover_url,
                    session=self._session,
                    timeout=self.timeout,
                )
            try:
                cover_embedded = tag_mp3(downloaded, resolved, cover=cover)
                tagged = True
            except TaggingError as exc:
                log.warning("could not tag %s: %s", downloaded, exc)

        size = downloaded.stat().st_size if downloaded.is_file() else None
        return DownloadResult(
            track=resolved,
            path=downloaded,
            kind="full",
            tagged=tagged,
            cover_embedded=cover_embedded,
            size_bytes=size,
        )

    def download(
        self,
        track: Track | int,
        *,
        kind: DownloadKind = "full",
        destination: str | Path | None = None,
        overwrite: bool = False,
        embed_tags: bool = True,
        embed_cover: bool = True,
    ) -> DownloadResult:
        """Download a preview or a full track."""
        if kind == "preview":
            return self.preview(track, destination, overwrite=overwrite)
        if kind == "full":
            return self.full(
                track,
                destination,
                overwrite=overwrite,
                embed_tags=embed_tags,
                embed_cover=embed_cover,
            )
        raise ValueError(f"unsupported download kind: {kind!r}")

    def cleanup_previews(self) -> int:
        """Delete the preview directory and return the number of removed files."""
        if not self.preview_dir.exists():
            return 0
        removed = sum(1 for path in self.preview_dir.rglob("*") if path.is_file())
        shutil.rmtree(self.preview_dir)
        return removed


__all__ = ["FastMusicClient"]
