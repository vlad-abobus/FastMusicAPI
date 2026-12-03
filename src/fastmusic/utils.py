"""Small, dependency-free helpers used across fastmusic."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from .exceptions import InvalidQueryError

_INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]')
_WHITESPACE = re.compile(r"\s+")
_FILENAME_DASH = re.compile(r"^(.+?)\s*[-\u2010-\u2015]\s*(.+)$")
_PARENTHESES = re.compile(r"\([^)]*\)|\[[^\]]*\]")
_FEATURING = re.compile(r"\s+(?:feat\.?|ft\.?|featuring)\s+", re.IGNORECASE)
_TOKEN_SPLIT = re.compile(r"[^\w]+", re.UNICODE)
_EXTENSION = re.compile(r"^\.[A-Za-z0-9]{1,8}$")

_WINDOWS_RESERVED_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{number}" for number in range(1, 10)),
        *(f"LPT{number}" for number in range(1, 10)),
    }
)

_STOP_WORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "clean",
        "deluxe",
        "edit",
        "explicit",
        "extended",
        "feat",
        "featuring",
        "for",
        "ft",
        "in",
        "live",
        "mix",
        "of",
        "on",
        "radio",
        "remaster",
        "remastered",
        "remix",
        "the",
        "to",
        "version",
        "vs",
        "with",
    }
)


def sanitize_filename(
    name: str,
    *,
    replacement: str = "_",
    max_length: int = 180,
    fallback: str = "untitled",
) -> str:
    """Return a filename component that is safe on Windows, macOS and Linux.

    The function removes path separators, control characters, characters that
    are illegal on Windows, trailing dots/spaces and Windows device names. It
    does not touch the extension, so ``sanitize_filename("song.mp3")`` remains
    a valid filename.
    """
    if not isinstance(name, str):
        raise TypeError("name must be a string")
    if max_length < 1:
        raise ValueError("max_length must be at least 1")
    if not replacement:
        replacement = "_"

    cleaned = unicodedata.normalize("NFC", name)
    cleaned = _INVALID_FILENAME_CHARS.sub(replacement, cleaned)
    cleaned = _WHITESPACE.sub(" ", cleaned).strip()
    cleaned = cleaned.strip(" .")

    if not cleaned:
        return fallback

    stem = cleaned.split(".", 1)[0]
    if stem.upper() in _WINDOWS_RESERVED_NAMES:
        cleaned = f"_{cleaned}"

    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length].rstrip(" .")

    if not cleaned:
        return fallback

    stem = cleaned.split(".", 1)[0]
    if stem.upper() in _WINDOWS_RESERVED_NAMES:
        cleaned = f"_{cleaned}"

    return cleaned


def build_track_filename(
    artist: str,
    title: str,
    *,
    extension: str = ".mp3",
    max_length: int = 180,
) -> str:
    """Build a safe ``Artist - Title.ext`` filename."""
    suffix = extension if extension.startswith(".") else f".{extension}"
    if not _EXTENSION.fullmatch(suffix):
        raise ValueError(f"invalid extension: {extension!r}")

    budget = max(1, max_length - len(suffix) - 3)
    safe_artist = sanitize_filename(artist, max_length=budget, fallback="")
    safe_title = sanitize_filename(title, max_length=budget, fallback="")

    if safe_artist and safe_title:
        base = f"{safe_artist} - {safe_title}"
    else:
        base = safe_title or safe_artist or "untitled"

    if len(base) + len(suffix) > max_length:
        base = base[: max_length - len(suffix)].rstrip(" .")

    return f"{base or 'untitled'}{suffix}"


def generate_search_queries(artist: str, title: str) -> list[str]:
    """Generate a de-duplicated list of YouTube search queries.

    The first query is always the full ``Artist - Title``. Fallbacks remove
    bracket suffixes, ``feat.`` parts, overlong tails and extra words.
    """
    artist = _WHITESPACE.sub(" ", (artist or "").strip())
    title = _WHITESPACE.sub(" ", (title or "").strip())

    if not artist and not title:
        raise InvalidQueryError("artist and title cannot both be empty")

    primary = f"{artist} - {title}" if artist and title else (title or artist)
    queries = [primary]

    cleaned_title = _PARENTHESES.sub(" ", title)
    cleaned_title = _FEATURING.split(cleaned_title, maxsplit=1)[0]
    cleaned_title = _WHITESPACE.sub(" ", cleaned_title).strip(" -\u2010\u2011\u2012\u2013\u2014")

    if artist and cleaned_title and cleaned_title.casefold() != title.casefold():
        queries.append(f"{artist} - {cleaned_title}")

    if len(title) > 30:
        head = title[:30]
        short = head.rsplit(" ", 1)[0] if " " in head else head
        short = short.strip(" -\u2010\u2011\u2012\u2013\u2014")
        if short:
            queries.append(f"{artist} - {short}" if artist else short)

    words = title.split()
    if len(words) > 3:
        short_words = " ".join(words[:3])
        queries.append(f"{artist} - {short_words}" if artist else short_words)

    seen: set[str] = set()
    result: list[str] = []
    for query in queries:
        query = _WHITESPACE.sub(" ", query).strip()
        key = query.casefold()
        if query and key not in seen:
            seen.add(key)
            result.append(query)
    return result


def parse_filename(name: str) -> tuple[str | None, str]:
    """Parse ``Artist - Title`` into its parts.

    Returns ``(None, name)`` when the name has no separator.
    """
    cleaned = _WHITESPACE.sub(" ", name).strip()
    match = _FILENAME_DASH.match(cleaned)
    if match is not None:
        artist = match.group(1).strip()
        title = match.group(2).strip()
        if artist and title:
            return artist, title
    return None, cleaned


def format_duration(seconds: int | float | None) -> str:
    """Format a duration as ``M:SS`` or ``H:MM:SS``."""
    if seconds is None:
        return "--:--"
    total = max(0, int(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def title_tokens(value: str) -> set[str]:
    """Split a title into meaningful lowercase tokens."""
    tokens = _TOKEN_SPLIT.split(value.casefold())
    return {token for token in tokens if len(token) >= 2 and token not in _STOP_WORDS}


def title_similarity(left: str, right: str) -> float:
    """Return a simple token-overlap similarity in the ``0.0..1.0`` range."""
    left_tokens = title_tokens(left)
    right_tokens = title_tokens(right)
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / min(len(left_tokens), len(right_tokens))


def ensure_directory(path: str | Path) -> Path:
    """Create *path* (including parents) and return it as a :class:`Path`."""
    directory = Path(path).expanduser()
    directory.mkdir(parents=True, exist_ok=True)
    if not directory.is_dir():
        raise NotADirectoryError(str(directory))
    return directory


__all__ = [
    "build_track_filename",
    "ensure_directory",
    "format_duration",
    "generate_search_queries",
    "parse_filename",
    "sanitize_filename",
    "title_similarity",
    "title_tokens",
]
