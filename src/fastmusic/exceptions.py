"""Exception hierarchy for :mod:`fastmusic`."""

from __future__ import annotations


class FastMusicError(Exception):
    """Base class for every error raised by fastmusic."""


class ConfigurationError(FastMusicError):
    """The library is misconfigured (for example, a required dependency is missing)."""


class DeezerError(FastMusicError):
    """A Deezer API request failed."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class InvalidQueryError(FastMusicError, ValueError):
    """A search query or an identifier is empty or malformed."""


class NotFoundError(FastMusicError):
    """A requested Deezer resource was not found."""


class TrackNotFoundError(NotFoundError):
    """A requested track was not found."""


class AlbumNotFoundError(NotFoundError):
    """A requested album was not found."""


class ArtistNotFoundError(NotFoundError):
    """A requested artist was not found."""


class PreviewUnavailableError(FastMusicError):
    """The track has no 30-second Deezer preview."""


class DownloadError(FastMusicError):
    """A file could not be downloaded."""


class FFmpegNotFoundError(DownloadError):
    """ffmpeg is required but was not found."""


class YouTubeError(DownloadError):
    """YouTube search or download failed."""


class TaggingError(FastMusicError):
    """ID3 tags or cover art could not be written."""


__all__ = [
    "AlbumNotFoundError",
    "ArtistNotFoundError",
    "ConfigurationError",
    "DeezerError",
    "DownloadError",
    "FFmpegNotFoundError",
    "FastMusicError",
    "InvalidQueryError",
    "NotFoundError",
    "PreviewUnavailableError",
    "TaggingError",
    "TrackNotFoundError",
    "YouTubeError",
]
