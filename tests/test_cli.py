from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from fastmusic.cli import build_parser, main
from fastmusic.exceptions import FastMusicError
from fastmusic.models import Album, Artist, DownloadResult, Track


class FakeClient:
    def __init__(self, track: Track) -> None:
        self.track = track
        self.calls: list[tuple[str, Any]] = []

    def search(self, query: str, limit: int = 20) -> list[Track]:
        self.calls.append(("search", (query, limit)))
        return [self.track][:limit]

    def search_albums(self, query: str, limit: int = 20) -> list[Album]:
        return []

    def search_artists(self, query: str, limit: int = 20) -> list[Artist]:
        return []

    def search_all(self, query: str, limit: int = 20) -> Any:
        from fastmusic.models import SearchResults

        return SearchResults(query=query, tracks=[self.track])

    def charts(self, limit: int = 20) -> list[Track]:
        return [self.track]

    def get_track(self, track_id: int) -> Track:
        self.calls.append(("get_track", track_id))
        return self.track

    def get_album(self, album_id: int) -> Album:
        return Album(title="Album", id=album_id)

    def get_artist(self, artist_id: int) -> Artist:
        return Artist(name="Artist", id=artist_id)

    def preview(
        self, track: Track, destination: Any = None, *, overwrite: bool = False
    ) -> DownloadResult:
        path = Path("preview.mp3")
        return DownloadResult(track=track, path=path, kind="preview", size_bytes=12)

    def full(
        self,
        track: Track,
        destination: Any = None,
        *,
        overwrite: bool = False,
        embed_tags: bool = True,
        embed_cover: bool = True,
        queries: Any = None,
    ) -> DownloadResult:
        path = Path("full.mp3")
        return DownloadResult(
            track=track,
            path=path,
            kind="full",
            tagged=embed_tags,
            cover_embedded=embed_cover,
            size_bytes=34,
        )


@pytest.fixture()
def track() -> Track:
    return Track(
        id=3135556,
        title="Get Lucky",
        artist=Artist(name="Daft Punk"),
        album=Album(title="Random Access Memories"),
        duration=248,
        preview_url="https://example/preview.mp3",
    )


@pytest.fixture()
def fake_client(track: Track, monkeypatch: pytest.MonkeyPatch) -> FakeClient:
    client = FakeClient(track)
    monkeypatch.setattr("fastmusic.cli.get_client", lambda: client)
    return client


def test_parser_exposes_commands() -> None:
    parser = build_parser()
    args = parser.parse_args(["search", "Daft Punk", "--limit", "2"])
    assert args.command == "search"
    assert args.limit == 2


def test_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        main(["--version"])
    assert info.value.code == 0
    assert "fastmusic 0.1.1" in capsys.readouterr().out


def test_search_human_output(fake_client: FakeClient, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["search", "Daft Punk", "--limit", "1"])

    assert code == 0
    assert "Daft Punk - Get Lucky" in capsys.readouterr().out
    assert fake_client.calls == [("search", ("Daft Punk", 1))]


def test_search_json_output(fake_client: FakeClient, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["--json", "search", "Daft Punk", "--limit", "1"])

    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload[0]["title"] == "Get Lucky"
    assert payload[0]["artist"]["name"] == "Daft Punk"


def test_preview_command(fake_client: FakeClient, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["preview", "3135556"])

    assert code == 0
    output = capsys.readouterr().out
    assert "preview.mp3" in output
    assert "source: Deezer" in output
    assert fake_client.calls[-1] == ("get_track", 3135556)


def test_download_command_json(fake_client: FakeClient, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["--json", "download", "3135556"])

    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["kind"] == "full"
    assert payload["tagged"] is True
    assert payload["path"] == "full.mp3"


def test_errors_return_non_zero(
    fake_client: FakeClient,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def failing_search(query: str, limit: int = 20) -> list[Track]:
        raise FastMusicError("boom")

    monkeypatch.setattr(fake_client, "search", failing_search)
    code = main(["search", "query"])

    assert code == 1
    assert "fastmusic: error: boom" in capsys.readouterr().err
