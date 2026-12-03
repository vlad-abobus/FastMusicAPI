"""Top-level convenience functions backed by a lazily created client."""

from __future__ import annotations

import threading
from collections.abc import Sequence
from pathlib import Path

import requests

from .client import FastMusicClient
from .models import Album, Artist, DownloadKind, DownloadResult, SearchResults, Track

_DEFAULT_CLIENT: FastMusicClient | None = None
_CLIENT_LOCK = threading.Lock()


def get_client() -> FastMusicClient:
    """Return the process-wide default client, creating it on first use."""
    global _DEFAULT_CLIENT
    if _DEFAULT_CLIENT is None:
        with _CLIENT_LOCK:
            if _DEFAULT_CLIENT is None:
                _DEFAULT_CLIENT = FastMusicClient()
    return _DEFAULT_CLIENT


def set_client(client: FastMusicClient) -> None:
    """Replace the process-wide default client."""
    if not isinstance(client, FastMusicClient):
        raise TypeError("client must be a FastMusicClient instance")
    global _DEFAULT_CLIENT
    with _CLIENT_LOCK:
        _DEFAULT_CLIENT = client


def reset_client() -> None:
    """Forget the default client. Mostly useful in tests."""
    global _DEFAULT_CLIENT
    with _CLIENT_LOCK:
        _DEFAULT_CLIENT = None


def configure(
    token: str | None = None,
    *,
    download_dir: str | Path | None = None,
    preview_dir: str | Path | None = None,
    throttle_interval: float = 0.2,
    ffmpeg_path: str | Path | None = None,
    session: requests.Session | None = None,
    timeout: float = 30.0,
) -> FastMusicClient:
    """Create, install and return a new default :class:`FastMusicClient`."""
    client = FastMusicClient(
        token=token,
        download_dir=download_dir,
        preview_dir=preview_dir,
        throttle_interval=throttle_interval,
        ffmpeg_path=ffmpeg_path,
        session=session,
        timeout=timeout,
    )
    set_client(client)
    return client


def search(query: str, limit: int = 20) -> list[Track]:
    """Search Deezer tracks using the default client."""
    return get_client().search(query, limit=limit)


def search_tracks(query: str, limit: int = 20) -> list[Track]:
    """Explicit alias for :func:`search`."""
    return search(query, limit=limit)


def search_deezer(query: str, limit: int = 20) -> list[Track]:
    """Backwards-compatible alias for :func:`search`."""
    return search(query, limit=limit)


def search_albums(query: str, limit: int = 20) -> list[Album]:
    """Search Deezer albums using the default client."""
    return get_client().search_albums(query, limit=limit)


def search_artists(query: str, limit: int = 20) -> list[Artist]:
    """Search Deezer artists using the default client."""
    return get_client().search_artists(query, limit=limit)


def search_all(query: str, limit: int = 20) -> SearchResults:
    """Search tracks, albums and artists using the default client."""
    return get_client().search_all(query, limit=limit)


def charts(limit: int = 20) -> list[Track]:
    """Return the Deezer chart using the default client."""
    return get_client().charts(limit=limit)


def get_charts(limit: int = 20) -> list[Track]:
    """Backwards-compatible alias for :func:`charts`."""
    return charts(limit=limit)


def artist_top(artist_id: int, limit: int = 10) -> list[Track]:
    """Return an artist's top tracks using the default client."""
    return get_client().artist_top(artist_id, limit=limit)


def get_artist_top(artist_id: int, limit: int = 10) -> list[Track]:
    """Backwards-compatible alias for :func:`artist_top`."""
    return artist_top(artist_id, limit=limit)


def related_artists(artist_id: int, limit: int = 10) -> list[Artist]:
    """Return related artists using the default client."""
    return get_client().related_artists(artist_id, limit=limit)


def get_related_artists(artist_id: int, limit: int = 10) -> list[Artist]:
    """Backwards-compatible alias for :func:`related_artists`."""
    return related_artists(artist_id, limit=limit)


def get_track(track_id: int) -> Track:
    """Fetch a track by Deezer ID using the default client."""
    return get_client().get_track(track_id)


def get_album(album_id: int) -> Album:
    """Fetch an album by Deezer ID using the default client."""
    return get_client().get_album(album_id)


def get_album_info(album_id: int) -> Album:
    """Backwards-compatible alias for :func:`get_album`."""
    return get_album(album_id)


def get_artist(artist_id: int) -> Artist:
    """Fetch an artist by Deezer ID using the default client."""
    return get_client().get_artist(artist_id)


def get_artist_info(artist_id: int) -> Artist:
    """Backwards-compatible alias for :func:`get_artist`."""
    return get_artist(artist_id)


def preview(
    track: Track | int,
    destination: str | Path | None = None,
    *,
    overwrite: bool = False,
) -> DownloadResult:
    """Download a 30-second Deezer preview using the default client."""
    return get_client().preview(track, destination, overwrite=overwrite)


def full(
    track: Track | int,
    destination: str | Path | None = None,
    *,
    overwrite: bool = False,
    embed_tags: bool = True,
    embed_cover: bool = True,
    queries: Sequence[str] | None = None,
) -> DownloadResult:
    """Download a full track from YouTube using the default client."""
    return get_client().full(
        track,
        destination,
        overwrite=overwrite,
        embed_tags=embed_tags,
        embed_cover=embed_cover,
        queries=queries,
    )


def download_preview(
    track: Track | int,
    destination: str | Path | None = None,
    *,
    overwrite: bool = False,
) -> DownloadResult:
    """Alias for :func:`preview`."""
    return preview(track, destination, overwrite=overwrite)


def download_full(
    track: Track | int,
    destination: str | Path | None = None,
    *,
    overwrite: bool = False,
    embed_tags: bool = True,
    embed_cover: bool = True,
    queries: Sequence[str] | None = None,
) -> DownloadResult:
    """Alias for :func:`full`."""
    return full(
        track,
        destination,
        overwrite=overwrite,
        embed_tags=embed_tags,
        embed_cover=embed_cover,
        queries=queries,
    )


def download(
    track: Track | int,
    *,
    kind: DownloadKind = "full",
    destination: str | Path | None = None,
    overwrite: bool = False,
    embed_tags: bool = True,
    embed_cover: bool = True,
) -> DownloadResult:
    """Download a preview or a full track using the default client."""
    return get_client().download(
        track,
        kind=kind,
        destination=destination,
        overwrite=overwrite,
        embed_tags=embed_tags,
        embed_cover=embed_cover,
    )


def cleanup_previews() -> int:
    """Remove cached previews using the default client."""
    return get_client().cleanup_previews()


def clean_preview_cache() -> int:
    """Backwards-compatible alias for :func:`cleanup_previews`."""
    return cleanup_previews()


__all__ = [
    "artist_top",
    "charts",
    "clean_preview_cache",
    "cleanup_previews",
    "configure",
    "download",
    "download_full",
    "download_preview",
    "full",
    "get_album",
    "get_album_info",
    "get_artist",
    "get_artist_info",
    "get_artist_top",
    "get_charts",
    "get_client",
    "get_related_artists",
    "get_track",
    "preview",
    "related_artists",
    "reset_client",
    "search",
    "search_albums",
    "search_all",
    "search_artists",
    "search_deezer",
    "search_tracks",
    "set_client",
]
