"""Throttled, typed wrapper around :mod:`deezer-python`."""

from __future__ import annotations

import itertools
import logging
import os
import threading
import time
from collections.abc import Callable, Iterable
from typing import Any

from .exceptions import (
    AlbumNotFoundError,
    ArtistNotFoundError,
    ConfigurationError,
    DeezerError,
    InvalidQueryError,
    TrackNotFoundError,
)
from .models import Album, Artist, SearchResults, Track

log = logging.getLogger(__name__)

DEFAULT_THROTTLE_INTERVAL = 0.2


def _take(iterable: Iterable[Any], limit: int) -> list[Any]:
    return list(itertools.islice(iterable, max(0, limit)))


def _as_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _as_date(value: Any) -> str | None:
    if value is None:
        return None
    isoformat = getattr(value, "isoformat", None)
    if callable(isoformat):
        return str(isoformat())
    return _as_str(value)


def _first_attr(raw: Any, *names: str) -> str | None:
    for name in names:
        value = _as_str(getattr(raw, name, None))
        if value is not None:
            return value
    return None


def _status_code(exc: BaseException) -> int | None:
    response = getattr(exc, "response", None)
    code = getattr(response, "status_code", None)
    if isinstance(code, int):
        return code
    code = getattr(exc, "status_code", None)
    return code if isinstance(code, int) else None


class DeezerService:
    """Deezer API facade that returns fastmusic models and throttles requests.

    Parameters
    ----------
    token:
        Deezer access token. When omitted, ``FASTMUSIC_DEEZER_TOKEN`` or
        ``DEEZER_TOKEN`` is used.
    throttle_interval:
        Minimum number of seconds between Deezer requests. Set to ``0`` to
        disable throttling (useful in tests).
    client:
        Optional pre-built ``deezer.Client``-compatible object. Supplying it
        skips the lazy import and construction of the real client.
    clock / sleep:
        Injection points for deterministic throttling tests.
    """

    def __init__(
        self,
        token: str | None = None,
        *,
        throttle_interval: float = DEFAULT_THROTTLE_INTERVAL,
        client: Any | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if throttle_interval < 0:
            raise ValueError("throttle_interval must be non-negative")

        resolved_token = token
        if resolved_token is None:
            resolved_token = os.environ.get("FASTMUSIC_DEEZER_TOKEN") or os.environ.get(
                "DEEZER_TOKEN"
            )

        self._token = resolved_token or None
        self._client = client
        self._client_lock = threading.Lock()
        self._throttle_interval = float(throttle_interval)
        self._clock = clock
        self._sleep = sleep
        self._throttle_lock = threading.Lock()
        self._last_request: float | None = None

    @property
    def client(self) -> Any:
        """Lazily create and return the underlying Deezer client."""
        if self._client is None:
            with self._client_lock:
                if self._client is None:
                    try:
                        import deezer
                    except ImportError as exc:  # pragma: no cover - dependency is required
                        raise ConfigurationError(
                            "deezer-python is not installed; run 'pip install deezer-python'"
                        ) from exc
                    try:
                        if self._token:
                            self._client = deezer.Client(access_token=self._token)
                        else:
                            self._client = deezer.Client()
                    except Exception as exc:
                        raise DeezerError(f"could not create Deezer client: {exc}") from exc
        return self._client

    def _throttle(self) -> None:
        if self._throttle_interval <= 0:
            return
        with self._throttle_lock:
            now = self._clock()
            if self._last_request is not None:
                elapsed = now - self._last_request
                if elapsed < self._throttle_interval:
                    self._sleep(self._throttle_interval - elapsed)
                    now = self._clock()
            self._last_request = now

    def _call(self, operation: str, request: Callable[[], Any]) -> Any:
        self._throttle()
        try:
            return request()
        except DeezerError:
            raise
        except Exception as exc:
            raise DeezerError(
                f"Deezer {operation} failed: {exc}",
                status_code=_status_code(exc),
            ) from exc

    @staticmethod
    def _validate_query(query: str) -> str:
        normalized = (query or "").strip()
        if not normalized:
            raise InvalidQueryError("search query cannot be empty")
        return normalized

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    def search_tracks(self, query: str, limit: int = 25) -> list[Track]:
        """Search Deezer tracks."""
        query = self._validate_query(query)
        if limit < 1:
            return []
        raw = self._call("track search", lambda: self.client.search(query))
        return [self._track_from_raw(item) for item in _take(raw, limit)]

    def search_albums(self, query: str, limit: int = 20) -> list[Album]:
        """Search Deezer albums."""
        query = self._validate_query(query)
        if limit < 1:
            return []

        method = getattr(self.client, "search_albums", None)
        if callable(method):
            raw = self._call("album search", lambda: method(query))
            return [self._album_from_raw(item) for item in _take(raw, limit)]

        raw = self._call("album search", lambda: self.client.search(query))
        albums = (item for item in raw if hasattr(item, "nb_tracks"))
        return [self._album_from_raw(item) for item in _take(albums, limit)]

    def search_artists(self, query: str, limit: int = 20) -> list[Artist]:
        """Search Deezer artists."""
        query = self._validate_query(query)
        if limit < 1:
            return []

        method = getattr(self.client, "search_artists", None)
        if callable(method):
            raw = self._call("artist search", lambda: method(query))
            return [self._artist_from_raw(item) for item in _take(raw, limit)]

        raw = self._call("artist search", lambda: self.client.search(query))
        artists = (item for item in raw if hasattr(item, "name") and not hasattr(item, "title"))
        return [self._artist_from_raw(item) for item in _take(artists, limit)]

    def search_all(self, query: str, limit: int = 20) -> SearchResults:
        """Search tracks, albums and artists in one call."""
        query = self._validate_query(query)
        if limit < 1:
            return SearchResults(query=query)
        return SearchResults(
            query=query,
            tracks=self.search_tracks(query, limit=limit),
            albums=self.search_albums(query, limit=limit),
            artists=self.search_artists(query, limit=limit),
        )

    # ------------------------------------------------------------------
    # Charts and recommendations
    # ------------------------------------------------------------------

    def charts(self, limit: int = 20) -> list[Track]:
        """Return the global Deezer track chart."""
        if limit < 1:
            return []
        chart = self._call("charts", lambda: self.client.get_chart(genre_id=0))
        raw_tracks = getattr(chart, "tracks", None)
        if raw_tracks is None and isinstance(chart, (list, tuple)):
            raw_tracks = chart
        if raw_tracks is None:
            return []
        return [self._track_from_raw(item) for item in _take(raw_tracks, limit)]

    def artist_top(self, artist_id: int, limit: int = 10) -> list[Track]:
        """Return an artist's top tracks."""
        if artist_id <= 0:
            raise ArtistNotFoundError(f"invalid artist id: {artist_id}")
        if limit < 1:
            return []

        raw_artist = self._call(f"artist {artist_id}", lambda: self.client.get_artist(artist_id))
        if raw_artist is None:
            raise ArtistNotFoundError(f"artist {artist_id} was not found")

        get_top = getattr(raw_artist, "get_top", None)
        if not callable(get_top):
            raise DeezerError("Deezer artist object does not support get_top()")

        raw_tracks = self._call("artist top", get_top)
        return [self._track_from_raw(item) for item in _take(raw_tracks, limit)]

    def related_artists(self, artist_id: int, limit: int = 10) -> list[Artist]:
        """Return artists related to the given artist."""
        if artist_id <= 0:
            raise ArtistNotFoundError(f"invalid artist id: {artist_id}")
        if limit < 1:
            return []

        raw_artist = self._call(f"artist {artist_id}", lambda: self.client.get_artist(artist_id))
        if raw_artist is None:
            raise ArtistNotFoundError(f"artist {artist_id} was not found")

        get_related = getattr(raw_artist, "get_related", None)
        if not callable(get_related):
            raise DeezerError("Deezer artist object does not support get_related()")

        raw_artists = self._call("related artists", get_related)
        return [self._artist_from_raw(item) for item in _take(raw_artists, limit)]

    # ------------------------------------------------------------------
    # Single resources
    # ------------------------------------------------------------------

    def get_track(self, track_id: int) -> Track:
        """Fetch one track by Deezer ID."""
        if track_id <= 0:
            raise TrackNotFoundError(f"invalid track id: {track_id}")
        raw = self._call(f"track {track_id}", lambda: self.client.get_track(track_id))
        if raw is None:
            raise TrackNotFoundError(f"track {track_id} was not found")
        return self._track_from_raw(raw)

    def get_album(self, album_id: int) -> Album:
        """Fetch one album by Deezer ID."""
        if album_id <= 0:
            raise AlbumNotFoundError(f"invalid album id: {album_id}")
        raw = self._call(f"album {album_id}", lambda: self.client.get_album(album_id))
        if raw is None:
            raise AlbumNotFoundError(f"album {album_id} was not found")
        return self._album_from_raw(raw)

    def get_artist(self, artist_id: int) -> Artist:
        """Fetch one artist by Deezer ID."""
        if artist_id <= 0:
            raise ArtistNotFoundError(f"invalid artist id: {artist_id}")
        raw = self._call(f"artist {artist_id}", lambda: self.client.get_artist(artist_id))
        if raw is None:
            raise ArtistNotFoundError(f"artist {artist_id} was not found")
        return self._artist_from_raw(raw)

    # ------------------------------------------------------------------
    # Converters
    # ------------------------------------------------------------------

    def _artist_from_raw(self, raw: Any) -> Artist:
        if raw is None:
            return Artist(name="Unknown")
        return Artist(
            name=_as_str(getattr(raw, "name", None)) or "Unknown",
            id=_as_int(getattr(raw, "id", None)),
            picture_url=_first_attr(raw, "picture_xl", "picture_big", "picture_medium", "picture"),
            picture_small=_first_attr(raw, "picture_small", "picture_medium"),
            fans=_as_int(getattr(raw, "nb_fan", None)),
            albums=_as_int(getattr(raw, "nb_album", None)),
        )

    def _album_from_raw(self, raw: Any) -> Album:
        raw_artist = getattr(raw, "artist", None)
        artist = self._artist_from_raw(raw_artist) if raw_artist is not None else None
        track_count = _as_int(getattr(raw, "nb_tracks", None))
        if track_count is None:
            track_count = _as_int(getattr(raw, "track_count", None))
        return Album(
            title=_as_str(getattr(raw, "title", None)) or "Unknown",
            id=_as_int(getattr(raw, "id", None)),
            artist=artist,
            cover_url=_first_attr(raw, "cover_xl", "cover_big", "cover_medium", "cover"),
            cover_small=_first_attr(raw, "cover_small", "cover_medium"),
            track_count=track_count,
            release_date=_as_date(getattr(raw, "release_date", None)),
            record_type=_as_str(getattr(raw, "record_type", None)),
        )

    def _track_from_raw(self, raw: Any) -> Track:
        raw_album = getattr(raw, "album", None)
        album = self._album_from_raw(raw_album) if raw_album is not None else None

        raw_artist = getattr(raw, "artist", None)
        if raw_artist is not None:
            artist = self._artist_from_raw(raw_artist)
        elif album is not None and album.artist is not None:
            artist = album.artist
        else:
            artist = Artist(name="Unknown")

        cover_url = album.cover_url if album is not None else None
        if cover_url is None:
            cover_url = _first_attr(raw, "cover_xl", "cover_big", "cover_medium", "cover")
        cover_small = album.cover_small if album is not None else None
        if cover_small is None:
            cover_small = _first_attr(raw, "cover_small", "cover_medium")

        return Track(
            title=_as_str(getattr(raw, "title", None)) or "Unknown",
            artist=artist,
            id=_as_int(getattr(raw, "id", None)),
            album=album,
            duration=_as_int(getattr(raw, "duration", None)),
            preview_url=_as_str(getattr(raw, "preview", None)),
            cover_url=cover_url,
            cover_small=cover_small,
            release_date=_as_date(getattr(raw, "release_date", None)),
        )


__all__ = ["DEFAULT_THROTTLE_INTERVAL", "DeezerClient", "DeezerService"]

# Backwards-compatible name used by the original FastMusic application.
DeezerClient = DeezerService
