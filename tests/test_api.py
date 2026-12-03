from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

import fastmusic.api as api
from fastmusic.client import FastMusicClient
from fastmusic.exceptions import DownloadError, PreviewUnavailableError, TaggingError
from fastmusic.models import Album, Artist, SearchResults, Track
from fastmusic.tagger import Cover


class FakeResponse:
    def __init__(
        self,
        content: bytes = b"preview-bytes",
        status_code: int = 200,
        content_type: str = "audio/mpeg",
    ) -> None:
        self.content = content
        self.status_code = status_code
        self.headers = {"Content-Type": content_type}


class FakeSession:
    def __init__(self, response: Any = None) -> None:
        self.response = response or FakeResponse()
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def get(self, url: str, **kwargs: Any) -> Any:
        self.calls.append((url, kwargs))
        return self.response


class FakeDeezer:
    def __init__(self, track: Track) -> None:
        self.track = track
        self.calls: list[tuple[str, Any]] = []

    def search_tracks(self, query: str, limit: int = 25) -> list[Track]:
        self.calls.append(("search_tracks", query))
        return [self.track][:limit]

    def search_albums(self, query: str, limit: int = 20) -> list[Album]:
        self.calls.append(("search_albums", query))
        return []

    def search_artists(self, query: str, limit: int = 20) -> list[Artist]:
        self.calls.append(("search_artists", query))
        return []

    def search_all(self, query: str, limit: int = 20) -> SearchResults:
        self.calls.append(("search_all", query))
        return SearchResults(query=query, tracks=[self.track][:limit])

    def charts(self, limit: int = 20) -> list[Track]:
        self.calls.append(("charts", limit))
        return [self.track][:limit]

    def artist_top(self, artist_id: int, limit: int = 10) -> list[Track]:
        self.calls.append(("artist_top", artist_id))
        return [self.track][:limit]

    def related_artists(self, artist_id: int, limit: int = 10) -> list[Artist]:
        self.calls.append(("related_artists", artist_id))
        return []

    def get_track(self, track_id: int) -> Track:
        self.calls.append(("get_track", track_id))
        return self.track

    def get_album(self, album_id: int) -> Album:
        raise NotImplementedError

    def get_artist(self, artist_id: int) -> Artist:
        raise NotImplementedError


class FakeDownloader:
    def __init__(self, payload: bytes = b"fake-mp3-payload") -> None:
        self.payload = payload
        self.calls: list[dict[str, Any]] = []

    def download(
        self,
        track: Track,
        *,
        destination: str | Path,
        overwrite: bool = False,
        queries: Any = None,
    ) -> Path:
        path = Path(destination)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.payload)
        self.calls.append(
            {
                "track": track,
                "destination": path,
                "overwrite": overwrite,
                "queries": queries,
            }
        )
        return path


@pytest.fixture()
def track() -> Track:
    artist = Artist(name="Daft Punk", id=27)
    album = Album(title="Random Access Memories", id=1, artist=artist)
    return Track(
        id=3135556,
        title="Get Lucky",
        artist=artist,
        album=album,
        duration=248,
        preview_url="https://cdns-preview.dzcdn.net/get-lucky.mp3",
        cover_url="https://img/cover/xl.jpg",
    )


@pytest.fixture()
def fake_deezer(track: Track) -> FakeDeezer:
    return FakeDeezer(track)


@pytest.fixture()
def fake_downloader() -> FakeDownloader:
    return FakeDownloader()


@pytest.fixture()
def session() -> FakeSession:
    return FakeSession(FakeResponse(b"preview-bytes"))


@pytest.fixture()
def client(
    tmp_path: Path,
    fake_deezer: FakeDeezer,
    fake_downloader: FakeDownloader,
    session: FakeSession,
) -> FastMusicClient:
    return FastMusicClient(
        download_dir=tmp_path / "downloads",
        deezer=fake_deezer,  # type: ignore[arg-type]
        downloader=fake_downloader,  # type: ignore[arg-type]
        session=session,  # type: ignore[arg-type]
        timeout=5,
    )


@pytest.fixture(autouse=True)
def reset_default_client() -> Any:
    api.reset_client()
    yield
    api.reset_client()


def test_search_delegates_to_deezer(
    client: FastMusicClient, fake_deezer: FakeDeezer, track: Track
) -> None:
    result = client.search("Daft Punk", limit=1)
    assert result == [track]
    assert fake_deezer.calls == [("search_tracks", "Daft Punk")]


def test_preview_downloads_file(
    client: FastMusicClient,
    session: FakeSession,
    track: Track,
) -> None:
    result = client.preview(track)

    assert result.kind == "preview"
    assert result.source == "Deezer"
    assert result.path.is_file()
    assert result.path.read_bytes() == b"preview-bytes"
    assert result.path.name == "Daft Punk - Get Lucky (preview).mp3"
    assert result.size_bytes == len(b"preview-bytes")
    assert len(session.calls) == 1


def test_preview_reuses_existing_file(
    client: FastMusicClient,
    session: FakeSession,
    track: Track,
) -> None:
    first = client.preview(track)
    second = client.preview(track)

    assert first.path == second.path
    assert second.reused_existing is True
    assert len(session.calls) == 1

    third = client.preview(track, overwrite=True)
    assert third.reused_existing is False
    assert len(session.calls) == 2


def test_preview_without_url_raises(client: FastMusicClient) -> None:
    track = Track(title="No preview", artist=Artist(name="Artist"))
    with pytest.raises(PreviewUnavailableError):
        client.preview(track)


def test_preview_http_error_raises(tmp_path: Path, track: Track) -> None:
    client = FastMusicClient(
        download_dir=tmp_path,
        deezer=FakeDeezer(track),  # type: ignore[arg-type]
        downloader=FakeDownloader(),  # type: ignore[arg-type]
        session=FakeSession(FakeResponse(b"", status_code=404)),  # type: ignore[arg-type]
    )
    with pytest.raises(DownloadError, match="404"):
        client.preview(track)


def test_preview_accepts_exact_destination(
    client: FastMusicClient, tmp_path: Path, track: Track
) -> None:
    destination = tmp_path / "custom.mp3"
    result = client.preview(track, destination)
    assert result.path == destination
    assert destination.read_bytes() == b"preview-bytes"


def test_full_downloads_tags_and_embeds_cover(
    client: FastMusicClient,
    fake_downloader: FakeDownloader,
    track: Track,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cover = Cover(b"\xff\xd8\xffcover", "image/jpeg")
    fetch_calls: list[tuple[str, Any]] = []
    tag_calls: list[tuple[Path, Track, Any]] = []

    def fake_fetch_cover(url: str, **kwargs: Any) -> Cover:
        fetch_calls.append((url, kwargs))
        return cover

    def fake_tag_mp3(path: Path, value: Track, *, cover: Any = None) -> bool:
        tag_calls.append((path, value, cover))
        return True

    monkeypatch.setattr("fastmusic.client.fetch_cover", fake_fetch_cover)
    monkeypatch.setattr("fastmusic.client.tag_mp3", fake_tag_mp3)

    result = client.full(track)

    expected_path = client.download_dir / "Daft Punk - Get Lucky.mp3"
    assert result.kind == "full"
    assert result.source == "YouTube"
    assert result.path == expected_path
    assert result.tagged is True
    assert result.cover_embedded is True
    assert result.size_bytes == len(fake_downloader.payload)
    assert fake_downloader.calls[0]["destination"] == expected_path
    assert fetch_calls[0][0] == "https://img/cover/xl.jpg"
    assert tag_calls[0][0] == expected_path
    assert tag_calls[0][1] is track
    assert tag_calls[0][2] is cover


def test_full_without_cover_still_tags(
    client: FastMusicClient,
    track: Track,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    no_cover = Track(
        title=track.title,
        artist=track.artist,
        album=track.album,
        preview_url=track.preview_url,
    )
    tag_calls: list[Any] = []

    def fake_tag_mp3(path: Path, value: Track, *, cover: Any = None) -> bool:
        tag_calls.append(cover)
        return False

    monkeypatch.setattr("fastmusic.client.tag_mp3", fake_tag_mp3)
    result = client.full(no_cover)

    assert result.tagged is True
    assert result.cover_embedded is False
    assert tag_calls == [None]


def test_full_tagging_failure_keeps_downloaded_file(
    client: FastMusicClient,
    track: Track,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing_tag(path: Path, value: Track, *, cover: Any = None) -> bool:
        raise TaggingError("bad tags")

    monkeypatch.setattr("fastmusic.client.tag_mp3", failing_tag)
    result = client.full(track)

    assert result.path.is_file()
    assert result.tagged is False
    assert result.cover_embedded is False


def test_full_reuses_existing_file(
    client: FastMusicClient,
    fake_downloader: FakeDownloader,
    track: Track,
) -> None:
    existing = client.download_dir / "Daft Punk - Get Lucky.mp3"
    existing.parent.mkdir(parents=True)
    existing.write_bytes(b"already-downloaded")

    result = client.full(track)

    assert result.path == existing
    assert result.reused_existing is True
    assert fake_downloader.calls == []


def test_full_accepts_track_id(
    client: FastMusicClient,
    fake_deezer: FakeDeezer,
    fake_downloader: FakeDownloader,
    track: Track,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("fastmusic.client.tag_mp3", lambda *args, **kwargs: True)

    result = client.full(track.id or 1)

    assert result.track is track
    assert fake_deezer.calls[-1] == ("get_track", track.id)
    assert fake_downloader.calls


def test_full_can_skip_tagging(
    client: FastMusicClient,
    track: Track,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "fastmusic.client.tag_mp3",
        lambda *args, **kwargs: pytest.fail("tag_mp3 must not be called"),
    )
    result = client.full(track, embed_tags=False)

    assert result.tagged is False
    assert result.cover_embedded is False


def test_download_dispatch(client: FastMusicClient, track: Track) -> None:
    preview = client.download(track, kind="preview")
    assert preview.kind == "preview"
    with pytest.raises(ValueError):
        client.download(track, kind="unknown")  # type: ignore[arg-type]


def test_cleanup_previews(client: FastMusicClient, track: Track) -> None:
    client.preview(track)
    assert client.preview_dir.exists()
    removed = client.cleanup_previews()
    assert removed == 1
    assert not client.preview_dir.exists()
    assert client.cleanup_previews() == 0


def test_top_level_api_uses_installed_client(
    client: FastMusicClient,
    fake_deezer: FakeDeezer,
    track: Track,
) -> None:
    api.set_client(client)

    result = api.search("Daft Punk", limit=1)
    assert result == [track]
    assert api.get_client() is client
    assert fake_deezer.calls == [("search_tracks", "Daft Punk")]


def test_set_client_validates_type() -> None:
    with pytest.raises(TypeError):
        api.set_client(object())  # type: ignore[arg-type]


def test_client_repr(client: FastMusicClient) -> None:
    assert "FastMusicClient" in repr(client)
    assert "downloads" in repr(client)
