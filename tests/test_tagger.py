from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import requests
from mutagen.id3 import ID3

from fastmusic.exceptions import TaggingError
from fastmusic.models import Album, Artist, Track
from fastmusic.tagger import Cover, fetch_cover, sniff_image_mime, tag_mp3

JPEG = b"\xff\xd8\xff\xe0" + b"jpeg-payload"
PNG = b"\x89PNG\r\n\x1a\n" + b"png-payload"


class FakeResponse:
    def __init__(
        self,
        content: bytes = b"",
        status_code: int = 200,
        content_type: str | None = "image/jpeg",
    ) -> None:
        self.content = content
        self.status_code = status_code
        self.headers = {"Content-Type": content_type} if content_type else {}


class FakeSession:
    def __init__(self, response: Any = None, error: Exception | None = None) -> None:
        self.response = response
        self.error = error
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def get(self, url: str, **kwargs: Any) -> Any:
        self.calls.append((url, kwargs))
        if self.error is not None:
            raise self.error
        return self.response


@pytest.fixture()
def track() -> Track:
    artist = Artist(name="Daft Punk", id=27)
    album = Album(title="Random Access Memories", id=1, artist=artist)
    return Track(
        id=3135556,
        title="Get Lucky",
        artist=artist,
        album=album,
        cover_url="https://img/cover/xl.jpg",
    )


def test_sniff_image_mime() -> None:
    assert sniff_image_mime(JPEG) == "image/jpeg"
    assert sniff_image_mime(PNG) == "image/png"
    assert sniff_image_mime(b"GIF89a...") == "image/gif"
    assert sniff_image_mime(b"RIFF1234WEBP...") == "image/webp"
    assert sniff_image_mime(b"BM...") == "image/bmp"
    assert sniff_image_mime(b"not an image") is None


def test_fetch_cover_downloads_and_detects_mime() -> None:
    session = FakeSession(FakeResponse(PNG, content_type="application/octet-stream"))
    cover = fetch_cover("https://img/cover.jpg", session=session)  # type: ignore[arg-type]

    assert cover is not None
    assert cover.data == PNG
    assert cover.mime_type == "image/png"
    assert session.calls[0][0] == "https://img/cover.jpg"


def test_fetch_cover_handles_empty_and_http_errors() -> None:
    assert fetch_cover(None) is None
    assert fetch_cover("https://img/cover.jpg", session=FakeSession(FakeResponse(b""))) is None  # type: ignore[arg-type]
    assert (
        fetch_cover(
            "https://img/cover.jpg",
            session=FakeSession(FakeResponse(JPEG, status_code=404)),  # type: ignore[arg-type]
        )
        is None
    )


def test_fetch_cover_handles_network_errors() -> None:
    session = FakeSession(error=requests.RequestException("offline"))
    assert fetch_cover("https://img/cover.jpg", session=session) is None  # type: ignore[arg-type]


def test_tag_mp3_writes_text_frames(tmp_path: Path, track: Track) -> None:
    path = tmp_path / "track.mp3"
    path.write_bytes(b"")

    embedded = tag_mp3(path, track)
    tags = ID3(str(path))

    assert embedded is False
    assert tags["TIT2"].text == ["Get Lucky"]
    assert tags["TPE1"].text == ["Daft Punk"]
    assert tags["TALB"].text == ["Random Access Memories"]
    assert tags["TPE2"].text == ["Daft Punk"]


def test_tag_mp3_embeds_cover(tmp_path: Path, track: Track) -> None:
    path = tmp_path / "track.mp3"
    path.write_bytes(b"")

    embedded = tag_mp3(path, track, cover=Cover(JPEG, "image/jpeg"))
    tags = ID3(str(path))
    pictures = tags.getall("APIC")

    assert embedded is True
    assert len(pictures) == 1
    assert pictures[0].mime == "image/jpeg"
    assert pictures[0].type == 3
    assert pictures[0].desc == "Cover"
    assert pictures[0].data == JPEG


def test_tag_mp3_infers_cover_mime_from_bytes(tmp_path: Path, track: Track) -> None:
    path = tmp_path / "track.mp3"
    path.write_bytes(b"")

    tag_mp3(path, track, cover=PNG)
    tags = ID3(str(path))

    assert tags.getall("APIC")[0].mime == "image/png"


def test_tag_mp3_replaces_existing_frames(tmp_path: Path, track: Track) -> None:
    path = tmp_path / "track.mp3"
    path.write_bytes(b"")

    tag_mp3(path, track, cover=Cover(JPEG, "image/jpeg"))
    tag_mp3(path, track, cover=Cover(PNG, "image/png"))
    tags = ID3(str(path))

    assert len(tags.getall("TIT2")) == 1
    assert len(tags.getall("APIC")) == 1
    assert tags.getall("APIC")[0].mime == "image/png"


def test_tag_mp3_missing_file_raises(tmp_path: Path, track: Track) -> None:
    with pytest.raises(TaggingError):
        tag_mp3(tmp_path / "missing.mp3", track)


def test_tag_mp3_without_album(tmp_path: Path) -> None:
    track = Track(title="Instrumental", artist=Artist(name="Unknown"))
    path = tmp_path / "track.mp3"
    path.write_bytes(b"")

    tag_mp3(path, track)
    tags = ID3(str(path))

    assert "TALB" not in tags
    assert "TPE2" not in tags
