from __future__ import annotations

from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest

from fastmusic.deezer import DeezerService
from fastmusic.exceptions import (
    AlbumNotFoundError,
    ArtistNotFoundError,
    DeezerError,
    InvalidQueryError,
    TrackNotFoundError,
)
from fastmusic.models import Artist, Track


def _artist_resource(
    artist_id: int = 27,
    name: str = "Daft Punk",
    **extra: Any,
) -> SimpleNamespace:
    values: dict[str, Any] = {
        "id": artist_id,
        "name": name,
        "picture_xl": f"https://img/artist/{artist_id}/xl.jpg",
        "picture_small": f"https://img/artist/{artist_id}/small.jpg",
        "nb_fan": 3_000_000,
        "nb_album": 12,
    }
    values.update(extra)
    return SimpleNamespace(**values)


def _album_resource(artist: Any, **extra: Any) -> SimpleNamespace:
    values: dict[str, Any] = {
        "id": 1,
        "title": "Random Access Memories",
        "artist": artist,
        "cover_xl": "https://img/cover/xl.jpg",
        "cover_big": "https://img/cover/big.jpg",
        "cover_small": "https://img/cover/small.jpg",
        "nb_tracks": 13,
        "release_date": date(2013, 5, 17),
        "record_type": "album",
    }
    values.update(extra)
    return SimpleNamespace(**values)


def _track_resource(artist: Any, album: Any, **extra: Any) -> SimpleNamespace:
    values: dict[str, Any] = {
        "id": 3135556,
        "title": "Get Lucky",
        "artist": artist,
        "album": album,
        "duration": 248,
        "preview": "https://cdns-preview.dzcdn.net/get-lucky.mp3",
        "release_date": date(2013, 5, 17),
    }
    values.update(extra)
    return SimpleNamespace(**values)


class FakeDeezerClient:
    def __init__(
        self,
        *,
        tracks: list[Any] | None = None,
        albums: list[Any] | None = None,
        artists: list[Any] | None = None,
        track: Any | None = None,
        album: Any | None = None,
        artist: Any | None = None,
        chart: Any | None = None,
    ) -> None:
        self.tracks = tracks or []
        self.albums = albums or []
        self.artists = artists or []
        self.track = track
        self.album = album
        self.artist = artist
        self.chart = chart
        self.calls: list[tuple[str, Any]] = []

    def search(self, query: str) -> list[Any]:
        self.calls.append(("search", query))
        return self.tracks

    def search_albums(self, query: str) -> list[Any]:
        self.calls.append(("search_albums", query))
        return self.albums

    def search_artists(self, query: str) -> list[Any]:
        self.calls.append(("search_artists", query))
        return self.artists

    def get_chart(self, genre_id: int = 0) -> Any:
        self.calls.append(("get_chart", genre_id))
        return self.chart

    def get_track(self, track_id: int) -> Any:
        self.calls.append(("get_track", track_id))
        return self.track

    def get_album(self, album_id: int) -> Any:
        self.calls.append(("get_album", album_id))
        return self.album

    def get_artist(self, artist_id: int) -> Any:
        self.calls.append(("get_artist", artist_id))
        return self.artist


@pytest.fixture()
def resources() -> tuple[SimpleNamespace, SimpleNamespace, SimpleNamespace]:
    artist = _artist_resource()
    album = _album_resource(artist)
    track = _track_resource(artist, album)
    return artist, album, track


def test_search_tracks_returns_models(resources: tuple[Any, Any, Any]) -> None:
    artist, _album, track = resources
    service = DeezerService(client=FakeDeezerClient(tracks=[track]), throttle_interval=0)

    result = service.search_tracks("Daft Punk", limit=1)

    assert len(result) == 1
    assert isinstance(result[0], Track)
    assert result[0].title == "Get Lucky"
    assert result[0].artist.name == artist.name
    assert result[0].album is not None
    assert result[0].album.title == "Random Access Memories"
    assert result[0].cover_url == "https://img/cover/xl.jpg"
    assert result[0].cover_small == "https://img/cover/small.jpg"
    assert result[0].duration == 248
    assert result[0].preview_url is not None
    assert result[0].release_date == "2013-05-17"


def test_search_tracks_respects_limit(resources: tuple[Any, Any, Any]) -> None:
    _artist, _album, track = resources
    service = DeezerService(
        client=FakeDeezerClient(tracks=[track, track, track]), throttle_interval=0
    )
    assert len(service.search_tracks("query", limit=2)) == 2
    assert service.search_tracks("query", limit=0) == []


def test_search_albums_and_artists(resources: tuple[Any, Any, Any]) -> None:
    artist, album, _track = resources
    client = FakeDeezerClient(albums=[album], artists=[artist])
    service = DeezerService(client=client, throttle_interval=0)

    albums = service.search_albums("RAM", limit=5)
    artists = service.search_artists("Daft Punk", limit=5)

    assert albums[0].title == "Random Access Memories"
    assert albums[0].artist is not None
    assert albums[0].artist.name == "Daft Punk"
    assert albums[0].track_count == 13
    assert albums[0].release_date == "2013-05-17"
    assert artists[0].name == "Daft Punk"
    assert artists[0].picture_url == "https://img/artist/27/xl.jpg"
    assert artists[0].fans == 3_000_000


def test_search_all_combines_results(resources: tuple[Any, Any, Any]) -> None:
    artist, album, track = resources
    client = FakeDeezerClient(tracks=[track], albums=[album], artists=[artist])
    service = DeezerService(client=client, throttle_interval=0)

    results = service.search_all("Daft Punk", limit=5)

    assert results.query == "Daft Punk"
    assert results.tracks[0].title == "Get Lucky"
    assert results.albums[0].title == "Random Access Memories"
    assert results.artists[0].name == "Daft Punk"
    assert results.total == 3


def test_charts(resources: tuple[Any, Any, Any]) -> None:
    _artist, _album, track = resources
    client = FakeDeezerClient(chart=SimpleNamespace(tracks=[track]))
    service = DeezerService(client=client, throttle_interval=0)

    assert service.charts(limit=1)[0].title == "Get Lucky"
    assert service.charts(limit=0) == []


def test_artist_top_and_related(resources: tuple[Any, Any, Any]) -> None:
    _artist, _album, track = resources
    artist_with_relations = _artist_resource(
        get_top=lambda: [track],
        get_related=lambda: [_artist_resource(99, "Justice")],
    )
    service = DeezerService(
        client=FakeDeezerClient(artist=artist_with_relations),
        throttle_interval=0,
    )

    top = service.artist_top(27, limit=1)
    related = service.related_artists(27, limit=1)

    assert top[0].title == "Get Lucky"
    assert related[0].name == "Justice"


def test_get_single_resources(resources: tuple[Any, Any, Any]) -> None:
    artist, album, track = resources
    client = FakeDeezerClient(track=track, album=album, artist=artist)
    service = DeezerService(client=client, throttle_interval=0)

    assert service.get_track(3135556).title == "Get Lucky"
    assert service.get_album(1).title == "Random Access Memories"
    assert service.get_artist(27).name == "Daft Punk"


def test_missing_resources_raise_specific_errors() -> None:
    service = DeezerService(client=FakeDeezerClient(), throttle_interval=0)
    with pytest.raises(TrackNotFoundError):
        service.get_track(1)
    with pytest.raises(AlbumNotFoundError):
        service.get_album(1)
    with pytest.raises(ArtistNotFoundError):
        service.get_artist(1)


def test_invalid_queries_and_ids() -> None:
    service = DeezerService(client=FakeDeezerClient(), throttle_interval=0)
    with pytest.raises(InvalidQueryError):
        service.search_tracks("   ")
    with pytest.raises(TrackNotFoundError):
        service.get_track(0)
    with pytest.raises(ArtistNotFoundError):
        service.artist_top(-1)


def test_deezer_errors_are_wrapped() -> None:
    class FailingClient:
        def search(self, query: str) -> list[Any]:
            raise RuntimeError("boom")

    service = DeezerService(client=FailingClient(), throttle_interval=0)
    with pytest.raises(DeezerError, match="boom") as info:
        service.search_tracks("query")

    assert info.value.status_code is None
    assert isinstance(info.value.__cause__, RuntimeError)


def test_deezer_error_exposes_status_code() -> None:
    class Response:
        status_code = 429

    class RateLimited(Exception):
        response = Response()

    class FailingClient:
        def search(self, query: str) -> list[Any]:
            raise RateLimited("too many requests")

    service = DeezerService(client=FailingClient(), throttle_interval=0)
    with pytest.raises(DeezerError) as info:
        service.search_tracks("query")
    assert info.value.status_code == 429


def test_throttle_uses_clock_and_sleep() -> None:
    now = [0.0]
    sleeps: list[float] = []

    def clock() -> float:
        return now[0]

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        now[0] += seconds

    service = DeezerService(
        client=FakeDeezerClient(),
        throttle_interval=0.2,
        clock=clock,
        sleep=sleep,
    )
    service.search_tracks("one")
    service.search_tracks("two")

    assert sleeps == [pytest.approx(0.2)]


def test_artist_model_url() -> None:
    artist = Artist(name="Daft Punk", id=27)
    assert artist.deezer_url == "https://www.deezer.com/artist/27"
    assert Artist(name="Unknown").deezer_url is None
