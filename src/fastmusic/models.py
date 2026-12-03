"""Immutable data models returned by fastmusic."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

DownloadKind = Literal["preview", "full"]


@dataclass(frozen=True, slots=True)
class Artist:
    """A Deezer artist."""

    name: str
    id: int | None = None
    picture_url: str | None = None
    picture_small: str | None = None
    fans: int | None = None
    albums: int | None = None

    @property
    def deezer_url(self) -> str | None:
        """Canonical Deezer page for the artist, if the ID is known."""
        return f"https://www.deezer.com/artist/{self.id}" if self.id is not None else None


@dataclass(frozen=True, slots=True)
class Album:
    """A Deezer album."""

    title: str
    id: int | None = None
    artist: Artist | None = None
    cover_url: str | None = None
    cover_small: str | None = None
    track_count: int | None = None
    release_date: str | None = None
    record_type: str | None = None

    @property
    def artist_name(self) -> str:
        """Artist name or a safe fallback."""
        return self.artist.name if self.artist is not None else "Unknown"

    @property
    def deezer_url(self) -> str | None:
        """Canonical Deezer page for the album, if the ID is known."""
        return f"https://www.deezer.com/album/{self.id}" if self.id is not None else None


@dataclass(frozen=True, slots=True)
class Track:
    """A Deezer track with everything needed for preview and full downloads."""

    title: str
    artist: Artist
    id: int | None = None
    album: Album | None = None
    duration: int | None = None
    preview_url: str | None = None
    cover_url: str | None = None
    cover_small: str | None = None
    release_date: str | None = None

    @property
    def display_name(self) -> str:
        """Human-readable ``Artist - Title`` string."""
        return f"{self.artist.name} - {self.title}"

    @property
    def artist_name(self) -> str:
        """Artist name or a safe fallback."""
        return self.artist.name

    @property
    def album_title(self) -> str | None:
        """Album title, if the track belongs to an album."""
        return self.album.title if self.album is not None else None

    @property
    def preview(self) -> str | None:
        """Alias for :attr:`preview_url`."""
        return self.preview_url

    @property
    def search_query(self) -> str:
        """Query used for fallback YouTube searches."""
        return self.display_name

    @property
    def duration_text(self) -> str:
        """Duration formatted as ``M:SS`` or ``H:MM:SS``."""
        if self.duration is None:
            return "--:--"
        total = max(0, int(self.duration))
        hours, remainder = divmod(total, 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours:
            return f"{hours}:{minutes:02d}:{seconds:02d}"
        return f"{minutes}:{seconds:02d}"

    @property
    def deezer_url(self) -> str | None:
        """Canonical Deezer page for the track, if the ID is known."""
        return f"https://www.deezer.com/track/{self.id}" if self.id is not None else None


@dataclass(frozen=True, slots=True)
class DownloadResult:
    """Result of a preview or full-track download."""

    track: Track
    path: Path
    kind: DownloadKind
    tagged: bool = False
    cover_embedded: bool = False
    reused_existing: bool = False
    size_bytes: int | None = None

    @property
    def is_preview(self) -> bool:
        """Whether this result points to a 30-second preview."""
        return self.kind == "preview"

    @property
    def source(self) -> Literal["Deezer", "YouTube"]:
        """Human-readable download source."""
        return "Deezer" if self.kind == "preview" else "YouTube"


@dataclass(frozen=True, slots=True)
class SearchResults:
    """Combined results from a single query."""

    query: str
    tracks: list[Track] = field(default_factory=list)
    albums: list[Album] = field(default_factory=list)
    artists: list[Artist] = field(default_factory=list)

    @property
    def total(self) -> int:
        """Total number of returned objects."""
        return len(self.tracks) + len(self.albums) + len(self.artists)

    def __len__(self) -> int:
        return self.total


__all__ = [
    "Album",
    "Artist",
    "DownloadKind",
    "DownloadResult",
    "SearchResults",
    "Track",
]
