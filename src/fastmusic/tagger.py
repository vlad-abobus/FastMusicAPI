"""ID3 tagging and high-quality cover embedding with mutagen."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import requests
from mutagen.id3 import APIC, ID3, TALB, TIT2, TPE1, TPE2, ID3NoHeaderError

from .exceptions import TaggingError
from .models import Track

log = logging.getLogger(__name__)

_USER_AGENT = "fastmusic/0.1 (+https://pypi.org/project/fastmusic/)"


@dataclass(frozen=True, slots=True)
class Cover:
    """Raw cover image bytes together with their MIME type."""

    data: bytes
    mime_type: str = "image/jpeg"


def sniff_image_mime(data: bytes) -> str | None:
    """Detect common image formats from their magic bytes."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"BM"):
        return "image/bmp"
    return None


def _normalize_mime(content_type: str | None, data: bytes) -> str:
    sniffed = sniff_image_mime(data)
    if sniffed is not None:
        return sniffed
    if content_type:
        mime = content_type.split(";", 1)[0].strip().lower()
        if mime.startswith("image/"):
            return mime
    return "image/jpeg"


def fetch_cover(
    url: str | None,
    *,
    session: requests.Session | None = None,
    timeout: float = 10.0,
) -> Cover | None:
    """Download a cover image.

    Cover failures are non-fatal: ``None`` is returned and a warning is logged.
    """
    if not url:
        return None

    http = session or requests
    try:
        response = http.get(
            url,
            timeout=timeout,
            headers={"User-Agent": _USER_AGENT},
        )
        status_code = getattr(response, "status_code", 200)
        if status_code >= 400:
            log.warning("cover request failed with HTTP %s: %s", status_code, url)
            return None

        data = response.content
        if not isinstance(data, (bytes, bytearray)) or not data:
            log.warning("cover response is empty: %s", url)
            return None

        headers = getattr(response, "headers", {}) or {}
        content_type = headers.get("Content-Type") or headers.get("content-type")
        payload = bytes(data)
        return Cover(payload, _normalize_mime(content_type, payload))
    except requests.RequestException as exc:
        log.warning("could not download cover %s: %s", url, exc)
        return None
    except Exception as exc:  # defensive: a broken cover must not break a download
        log.warning("unexpected cover error for %s: %s", url, exc)
        return None


def _coerce_cover(
    cover: Cover | bytes | bytearray | None,
    cover_mime: str | None,
) -> Cover | None:
    if cover is None:
        return None
    if isinstance(cover, Cover):
        return cover
    if isinstance(cover, (bytes, bytearray)):
        payload = bytes(cover)
        return Cover(payload, _normalize_mime(cover_mime, payload))
    raise TypeError("cover must be Cover, bytes, bytearray or None")


def tag_mp3(
    path: str | Path,
    track: Track,
    *,
    cover: Cover | bytes | bytearray | None = None,
    cover_mime: str | None = None,
) -> bool:
    """Write clean ID3 tags and, optionally, a cover to an MP3 file.

    Returns ``True`` when a cover was embedded. Existing ``TIT2``, ``TPE1``,
    ``TALB``, ``TPE2`` and ``APIC`` frames are replaced instead of duplicated.
    """
    file_path = Path(path)
    if not file_path.is_file():
        raise TaggingError(f"file does not exist: {file_path}")

    try:
        try:
            tags = ID3(str(file_path))
        except ID3NoHeaderError:
            tags = ID3()
    except Exception as exc:
        raise TaggingError(f"could not read ID3 tags from {file_path}: {exc}") from exc

    try:
        tags.setall("TIT2", [TIT2(encoding=3, text=track.title)])
        tags.setall("TPE1", [TPE1(encoding=3, text=track.artist.name)])

        if track.album is not None and track.album.title:
            tags.setall("TALB", [TALB(encoding=3, text=track.album.title)])
        if track.album is not None and track.album.artist is not None and track.album.artist.name:
            tags.setall("TPE2", [TPE2(encoding=3, text=track.album.artist.name)])
    except Exception as exc:
        raise TaggingError(f"could not build ID3 tags for {file_path}: {exc}") from exc

    cover_to_embed = _coerce_cover(cover, cover_mime)
    if cover_to_embed is not None:
        try:
            tags.setall(
                "APIC",
                [
                    APIC(
                        encoding=3,
                        mime=cover_to_embed.mime_type,
                        type=3,
                        desc="Cover",
                        data=cover_to_embed.data,
                    )
                ],
            )
        except Exception as exc:
            raise TaggingError(f"could not build cover frame for {file_path}: {exc}") from exc

    try:
        tags.save(str(file_path), v2_version=3)
    except Exception as exc:
        raise TaggingError(f"could not save ID3 tags to {file_path}: {exc}") from exc

    return cover_to_embed is not None


__all__ = ["Cover", "fetch_cover", "sniff_image_mime", "tag_mp3"]
