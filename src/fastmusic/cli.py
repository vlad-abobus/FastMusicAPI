"""Command-line interface for fastmusic."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Sequence
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

from . import __version__
from .api import configure, get_client
from .client import FastMusicClient
from .exceptions import FastMusicError, TrackNotFoundError
from .models import Album, Artist, DownloadResult, SearchResults, Track
from .utils import format_duration

log = logging.getLogger(__name__)


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected an integer") from exc
    if number < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


def _non_negative_float(value: str) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected a number") from exc
    if number < 0:
        raise argparse.ArgumentTypeError("expected a non-negative number")
    return number


def build_parser() -> argparse.ArgumentParser:
    """Build the ``fastmusic`` argument parser."""
    parser = argparse.ArgumentParser(
        prog="fastmusic",
        description="Search Deezer and download previews or full MP3 tracks.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--token", help="Deezer access token")
    parser.add_argument("--download-dir", type=Path, help="directory for downloaded files")
    parser.add_argument("--ffmpeg", dest="ffmpeg_path", help="path to the ffmpeg executable")
    parser.add_argument(
        "--throttle",
        type=_non_negative_float,
        default=None,
        help="seconds between Deezer requests (default: 0.2)",
    )
    parser.add_argument("--json", action="store_true", dest="json_output", help="JSON output")
    parser.add_argument("-v", "--verbose", action="count", default=0, help="increase log verbosity")

    subparsers = parser.add_subparsers(dest="command", required=True)

    search_parser = subparsers.add_parser("search", help="search Deezer")
    search_parser.add_argument("query", nargs="+", help="search query")
    search_parser.add_argument("--limit", type=_positive_int, default=20)
    search_parser.add_argument(
        "--kind",
        choices=("tracks", "albums", "artists", "all"),
        default="tracks",
        help="resource type to search",
    )

    charts_parser = subparsers.add_parser("charts", help="show the Deezer chart")
    charts_parser.add_argument("--limit", type=_positive_int, default=20)

    for name, help_text in (
        ("preview", "download a 30-second Deezer preview"),
        ("download", "download a full MP3 from YouTube"),
    ):
        command = subparsers.add_parser(
            name,
            help=help_text,
            aliases=["full"] if name == "download" else [],
        )
        command.add_argument("track", help="Deezer track ID or a search query")
        command.add_argument("-o", "--output", type=Path, help="output directory or .mp3 path")
        command.add_argument("--overwrite", action="store_true")
        command.add_argument("--no-tags", action="store_true", help=argparse.SUPPRESS)
        command.add_argument("--no-cover", action="store_true", help=argparse.SUPPRESS)

    track_parser = subparsers.add_parser("track", help="show track metadata")
    track_parser.add_argument("track_id", type=_positive_int)

    album_parser = subparsers.add_parser("album", help="show album metadata")
    album_parser.add_argument("album_id", type=_positive_int)

    artist_parser = subparsers.add_parser("artist", help="show artist metadata")
    artist_parser.add_argument("artist_id", type=_positive_int)

    return parser


def _jsonable(value: Any) -> Any:
    if is_dataclass(value) and not isinstance(value, type):
        return _jsonable(asdict(value))
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    return value


def _print_json(value: Any) -> None:
    print(json.dumps(_jsonable(value), ensure_ascii=False, indent=2))


def _track_line(track: Track, index: int | None = None) -> str:
    prefix = f"{index}. " if index is not None else ""
    album = f" [{track.album.title}]" if track.album is not None else ""
    track_id = f" id={track.id}" if track.id is not None else ""
    return (
        f"{prefix}{track.artist.name} - {track.title} "
        f"({format_duration(track.duration)}){album}{track_id}"
    )


def _album_line(album: Album, index: int | None = None) -> str:
    prefix = f"{index}. " if index is not None else ""
    details = [album.artist_name]
    if album.release_date:
        details.append(album.release_date)
    if album.track_count is not None:
        details.append(f"{album.track_count} tracks")
    album_id = f" id={album.id}" if album.id is not None else ""
    return f"{prefix}{album.title} ({', '.join(details)}){album_id}"


def _artist_line(artist: Artist, index: int | None = None) -> str:
    prefix = f"{index}. " if index is not None else ""
    artist_id = f" id={artist.id}" if artist.id is not None else ""
    return f"{prefix}{artist.name}{artist_id}"


def _print_track(track: Track) -> None:
    print(_track_line(track))
    if track.album is not None:
        print(f"  album: {_album_line(track.album)}")
    if track.preview_url:
        print("  preview: available")
    if track.deezer_url:
        print(f"  url: {track.deezer_url}")


def _print_result(result: DownloadResult) -> None:
    print(f"downloaded: {result.path}")
    print(f"source: {result.source}")
    print(f"size: {result.size_bytes or 0} bytes")
    if result.reused_existing:
        print("reused existing file: yes")
    if result.kind == "full":
        print(f"tags written: {'yes' if result.tagged else 'no'}")
        print(f"cover embedded: {'yes' if result.cover_embedded else 'no'}")


def _resolve_track(client: FastMusicClient, value: str) -> Track:
    value = value.strip()
    if not value:
        raise TrackNotFoundError("track ID or query cannot be empty")
    if value.isdigit():
        return client.get_track(int(value))
    tracks = client.search(value, limit=1)
    if not tracks:
        raise TrackNotFoundError(f"no tracks found for query: {value!r}")
    return tracks[0]


def _dispatch(args: argparse.Namespace) -> int:
    client = get_client()
    json_output: bool = args.json_output

    if args.command == "search":
        query = " ".join(args.query).strip()
        if args.kind == "tracks":
            value: Any = client.search(query, limit=args.limit)
            if json_output:
                _print_json(value)
            else:
                for index, track in enumerate(value, start=1):
                    print(_track_line(track, index))
        elif args.kind == "albums":
            value = client.search_albums(query, limit=args.limit)
            if json_output:
                _print_json(value)
            else:
                for index, album in enumerate(value, start=1):
                    print(_album_line(album, index))
        elif args.kind == "artists":
            value = client.search_artists(query, limit=args.limit)
            if json_output:
                _print_json(value)
            else:
                for index, artist in enumerate(value, start=1):
                    print(_artist_line(artist, index))
        else:
            results: SearchResults = client.search_all(query, limit=args.limit)
            if json_output:
                _print_json(results)
            else:
                if results.tracks:
                    print("Tracks:")
                    for index, track in enumerate(results.tracks, start=1):
                        print(f"  {_track_line(track, index)}")
                if results.albums:
                    print("Albums:")
                    for index, album in enumerate(results.albums, start=1):
                        print(f"  {_album_line(album, index)}")
                if results.artists:
                    print("Artists:")
                    for index, artist in enumerate(results.artists, start=1):
                        print(f"  {_artist_line(artist, index)}")
        return 0

    if args.command == "charts":
        tracks = client.charts(limit=args.limit)
        if json_output:
            _print_json(tracks)
        else:
            for index, track in enumerate(tracks, start=1):
                print(_track_line(track, index))
        return 0

    if args.command in {"preview", "download", "full"}:
        track = _resolve_track(client, args.track)
        if args.command == "preview":
            result = client.preview(track, args.output, overwrite=args.overwrite)
        else:
            result = client.full(
                track,
                args.output,
                overwrite=args.overwrite,
                embed_tags=not args.no_tags,
                embed_cover=not args.no_cover,
            )
        if json_output:
            _print_json(result)
        else:
            _print_result(result)
        return 0

    if args.command == "track":
        track = client.get_track(args.track_id)
        if json_output:
            _print_json(track)
        else:
            _print_track(track)
        return 0

    if args.command == "album":
        album = client.get_album(args.album_id)
        if json_output:
            _print_json(album)
        else:
            print(_album_line(album))
            if album.cover_url:
                print(f"  cover: {album.cover_url}")
        return 0

    if args.command == "artist":
        artist = client.get_artist(args.artist_id)
        if json_output:
            _print_json(artist)
        else:
            print(_artist_line(artist))
            if artist.picture_url:
                print(f"  picture: {artist.picture_url}")
        return 0

    raise AssertionError(f"unhandled command: {args.command}")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)

    level = logging.WARNING
    if args.verbose == 1:
        level = logging.INFO
    elif args.verbose >= 2:
        level = logging.DEBUG
    logging.basicConfig(level=level, format="%(levelname)s %(name)s: %(message)s", force=True)

    if args.token or args.download_dir or args.ffmpeg_path or args.throttle is not None:
        configure(
            token=args.token,
            download_dir=args.download_dir,
            ffmpeg_path=args.ffmpeg_path,
            throttle_interval=args.throttle if args.throttle is not None else 0.2,
        )

    try:
        return _dispatch(args)
    except FastMusicError as exc:
        print(f"fastmusic: error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("fastmusic: interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
