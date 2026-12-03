from __future__ import annotations

from pathlib import Path

import pytest

from fastmusic.exceptions import InvalidQueryError
from fastmusic.utils import (
    build_track_filename,
    ensure_directory,
    format_duration,
    generate_search_queries,
    parse_filename,
    sanitize_filename,
    title_similarity,
    title_tokens,
)


def test_sanitize_filename_replaces_invalid_characters() -> None:
    result = sanitize_filename('AC/DC: "Live"')
    assert result == "AC_DC_ _Live_"
    assert not any(character in result for character in '<>:"/\\|?*')


def test_sanitize_filename_prevents_path_traversal() -> None:
    result = sanitize_filename("../../etc/passwd")
    assert "/" not in result
    assert "\\" not in result
    assert not result.startswith("..")


def test_sanitize_filename_handles_windows_reserved_names() -> None:
    assert sanitize_filename("CON") == "_CON"
    assert sanitize_filename("con.mp3") == "_con.mp3"
    assert sanitize_filename("LPT1") == "_LPT1"


def test_sanitize_filename_fallback_and_length() -> None:
    assert sanitize_filename("   ") == "untitled"
    assert sanitize_filename("x" * 50, max_length=10) == "x" * 10
    with pytest.raises(ValueError):
        sanitize_filename("x", max_length=0)
    with pytest.raises(TypeError):
        sanitize_filename(123)  # type: ignore[arg-type]


def test_build_track_filename() -> None:
    result = build_track_filename("AC/DC", "Back: In Black")
    assert result == "AC_DC - Back_ In Black.mp3"
    assert len(build_track_filename("A" * 300, "B" * 300)) <= 180
    assert build_track_filename("", "") == "untitled.mp3"
    assert build_track_filename("Artist", "Title", extension="mp3") == "Artist - Title.mp3"
    with pytest.raises(ValueError):
        build_track_filename("Artist", "Title", extension=".bad/ext")


def test_generate_search_queries_primary_and_fallbacks() -> None:
    title = "Get Lucky (feat. Pharrell Williams) [Radio Edit]"
    queries = generate_search_queries("Daft Punk", title)

    assert queries[0] == f"Daft Punk - {title}"
    assert "Daft Punk - Get Lucky" in queries
    assert len(queries) == len({query.casefold() for query in queries})


def test_generate_search_queries_shortens_long_titles() -> None:
    queries = generate_search_queries("Artist", "One Two Three Four Five Six")
    assert "Artist - One Two Three" in queries


def test_generate_search_queries_rejects_empty_input() -> None:
    with pytest.raises(InvalidQueryError):
        generate_search_queries("", "")


def test_parse_filename() -> None:
    assert parse_filename("Artist - Title") == ("Artist", "Title")
    assert parse_filename("Artist \u2013 Title") == ("Artist", "Title")
    assert parse_filename("Artist - Title - Remix") == ("Artist", "Title - Remix")
    assert parse_filename("NoDash") == (None, "NoDash")


def test_format_duration() -> None:
    assert format_duration(None) == "--:--"
    assert format_duration(-5) == "0:00"
    assert format_duration(65) == "1:05"
    assert format_duration(3661) == "1:01:01"


def test_title_helpers() -> None:
    tokens = title_tokens("The Get Lucky (feat. Pharrell)")
    assert "get" in tokens
    assert "lucky" in tokens
    assert "the" not in tokens
    assert "feat" not in tokens
    assert title_similarity("Get Lucky", "Get Lucky (feat. Pharrell)") == 1.0
    assert title_similarity("", "anything") == 0.0


def test_ensure_directory(tmp_path: Path) -> None:
    target = ensure_directory(tmp_path / "a" / "b")
    assert target.is_dir()
