# fastmusic

[![PyPI](https://img.shields.io/pypi/v/fastmusic.svg)](https://pypi.org/project/fastmusic/)
[![Python](https://img.shields.io/pypi/pyversions/fastmusic.svg)](https://pypi.org/project/fastmusic/)
[![CI](https://github.com/vlad-abobus/FastMusicAPI/actions/workflows/ci.yml/badge.svg)](https://github.com/vlad-abobus/FastMusicAPI/actions/workflows/ci.yml)
[![Docs](https://img.shields.io/badge/docs-online-22d3ee)](https://vlad-abobus.github.io/FastMusicAPI/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Typed](https://img.shields.io/badge/typing-py.typed-blue.svg)](src/fastmusic/py.typed)
[![GitHub](https://img.shields.io/badge/GitHub-FastMusicAPI-181717?logo=github)](https://github.com/vlad-abobus/FastMusicAPI)

**Documentation:** [English](#english) · [Русский](#russian) · [HTML version](https://vlad-abobus.github.io/FastMusicAPI/)

---

<a id="english"></a>

# 🇬🇧 English

`fastmusic` is a compact, fully typed Python library for working with music:

- search **tracks, albums and artists** via the **Deezer API**;
- charts, an artist's top tracks and related artists;
- download **30-second previews** directly from Deezer;
- find and download **full tracks** from YouTube with `yt-dlp`;
- convert to **MP3** with `ffmpeg`;
- write clean **ID3 tags** (title, artist, album) and **high-quality cover art**
  from Deezer with `mutagen`;
- a ready-to-use **CLI** with the `fastmusic` entry point.

The library contains no GUI, radio, SQLite or OS-specific behavior.

## Table of contents

- [Requirements](#en-requirements)
- [Installation](#en-installation)
- [Quick start](#en-quickstart)
- [Configuration](#en-configuration)
- [Public API](#en-api)
- [Models](#en-models)
- [Exceptions](#en-errors)
- [CLI](#en-cli)
- [How it works](#en-internals)
- [Development and tests](#en-development)
- [Legal notice](#en-legal)
- [License](#en-license)

<a id="en-requirements"></a>

## Requirements

- Python **3.10+**;
- internet access for Deezer and YouTube;
- **ffmpeg** in `PATH` (or an explicit path) — required only for full tracks.

Installing ffmpeg:

```bash
# Windows (winget)
winget install Gyan.FFmpeg

# macOS (Homebrew)
brew install ffmpeg

# Debian / Ubuntu
sudo apt install ffmpeg
```

<a id="en-installation"></a>

## Installation

```bash
pip install fastmusic
```

For development:

```bash
git clone https://github.com/vlad-abobus/FastMusicAPI.git
cd fastmusic
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux / macOS
pip install -e ".[dev]"
```

<a id="en-quickstart"></a>

## Quick start

```python
from fastmusic import full, preview, search

tracks = search("Daft Punk Get Lucky", limit=5)
track = tracks[0]

print(track.display_name)  # Daft Punk - Get Lucky
print(track.duration_text)  # 4:08

# 30-second Deezer preview
preview_result = preview(track)
print(preview_result.path)

# Full track: YouTube -> MP3 -> ID3 tags + cover
full_result = full(track)
print(full_result.path)
print(full_result.tagged, full_result.cover_embedded)
```

Files are saved to `./downloads` by default, previews to `./downloads/previews`.
A full track is named `Artist - Title.mp3`; a preview is named
`Artist - Title (preview).mp3`.

<a id="en-configuration"></a>

## Configuration

Use `FastMusicClient` for a Deezer token, custom directories, timeouts and a
custom downloader instance:

```python
from fastmusic import FastMusicClient

client = FastMusicClient(
    token="YOUR_DEEZER_TOKEN",  # optional
    download_dir="music",
    preview_dir="music/previews",
    throttle_interval=0.2,  # delay between Deezer requests
    ffmpeg_path="C:/ffmpeg/bin/ffmpeg.exe",
    timeout=30.0,
)

track = client.search("Daft Punk Get Lucky", limit=1)[0]
result = client.full(track, embed_cover=True)
```

The token is also read from `DEEZER_TOKEN` or `FASTMUSIC_DEEZER_TOKEN`.
Supported environment variables:

| Variable | Purpose |
| --- | --- |
| `DEEZER_TOKEN` | Deezer API token (optional) |
| `FASTMUSIC_DEEZER_TOKEN` | alternative token name (higher priority) |
| `FASTMUSIC_DOWNLOAD_DIR` | default download directory |
| `FASTMUSIC_FFMPEG` | explicit path to `ffmpeg` |
| `FFMPEG_PATH` | fallback name for the ffmpeg path |

Top-level functions use a lazily created client. You can replace it:

```python
from fastmusic import configure, get_client

configure(download_dir="music", throttle_interval=0.1)
print(get_client().download_dir)
```

<a id="en-api"></a>

## Public API

| Function | Description |
| --- | --- |
| `search(query, limit=20)` | search tracks |
| `search_tracks(query, limit=20)` | explicit alias for `search` |
| `search_albums(query, limit=20)` | search albums |
| `search_artists(query, limit=20)` | search artists |
| `search_all(query, limit=20)` | tracks, albums and artists in one call |
| `charts(limit=20)` | Deezer chart |
| `artist_top(artist_id, limit=10)` | an artist's top tracks |
| `related_artists(artist_id, limit=10)` | related artists |
| `get_track(track_id)` | track metadata |
| `get_album(album_id)` | album metadata |
| `get_artist(artist_id)` | artist metadata |
| `preview(track, destination=None, overwrite=False)` | download a 30-second preview |
| `full(track, destination=None, overwrite=False, embed_tags=True, embed_cover=True, queries=None)` | download a full MP3 |
| `download(track, kind="full", ...)` | generic download (`"preview"` / `"full"`) |
| `cleanup_previews()` | delete the preview directory and return the file count |

`track` in `preview`, `full` and `download` is either a `Track` object or a
numeric Deezer ID. `destination` may be a directory or a full `.mp3` path.

```python
from fastmusic import artist_top, charts, get_album, related_artists

for track in charts(limit=10):
    print(track.display_name)

album = get_album(302127)
top = artist_top(27, limit=5)
similar = related_artists(27, limit=5)
```

Download behavior:

- if `overwrite=False` and a non-empty file already exists, it is reused
  (`DownloadResult.reused_existing == True`);
- a preview is downloaded directly from `track.preview_url` and saved
  atomically through a temporary `.part` file;
- a full track is searched on YouTube with several fallback queries; pass your
  own with `queries`;
- a tagging failure never deletes a successfully downloaded file — the result
  has `DownloadResult.tagged == False`.

<a id="en-models"></a>

## Models

All models are `@dataclass(frozen=True, slots=True)`.

| Model | Fields and properties |
| --- | --- |
| `Track` | `id`, `title`, `artist`, `album`, `duration`, `preview_url`, `cover_url`, `cover_small`, `release_date`; properties `display_name`, `duration_text`, `deezer_url`, `search_query`, `preview` |
| `Album` | `id`, `title`, `artist`, `cover_url`, `cover_small`, `track_count`, `release_date`, `record_type`; properties `artist_name`, `deezer_url` |
| `Artist` | `id`, `name`, `picture_url`, `picture_small`, `fans`, `albums`; property `deezer_url` |
| `DownloadResult` | `track`, `path`, `kind` (`"preview"` / `"full"`), `tagged`, `cover_embedded`, `reused_existing`, `size_bytes`; properties `is_preview`, `source` (`"Deezer"` / `"YouTube"`) |
| `SearchResults` | `query`, `tracks`, `albums`, `artists`; properties `total`, `__len__` |

```python
from fastmusic import Album, Artist, DownloadResult, SearchResults, Track

track: Track
album: Album
artist: Artist
result: DownloadResult
results: SearchResults
```

`Track.cover_url` holds the highest available cover quality
(`cover_xl` → `cover_big` → `cover_medium` → `cover`).

<a id="en-errors"></a>

## Exceptions

Every error inherits from `FastMusicError`:

```text
FastMusicError
├── ConfigurationError
├── DeezerError
├── InvalidQueryError
├── NotFoundError
│   ├── TrackNotFoundError
│   ├── AlbumNotFoundError
│   └── ArtistNotFoundError
├── PreviewUnavailableError
├── DownloadError
│   ├── FFmpegNotFoundError
│   └── YouTubeError
└── TaggingError
```

```python
from fastmusic import FastMusicError, PreviewUnavailableError, preview

try:
    preview(track)
except PreviewUnavailableError:
    print("This track has no Deezer preview")
except FastMusicError as exc:
    print(f"Error: {exc}")
```

<a id="en-cli"></a>

## CLI

```bash
fastmusic search "Daft Punk Get Lucky" --limit 5
fastmusic search "Daft Punk" --kind albums --limit 5
fastmusic charts --limit 10
fastmusic preview 3135556 --output downloads
fastmusic download 3135556
fastmusic download "Daft Punk - Get Lucky" --output music
fastmusic track 3135556
fastmusic album 302127
fastmusic artist 27
fastmusic --json search "Daft Punk" --limit 2
```

Commands:

| Command | Description |
| --- | --- |
| `search QUERY [--limit N] [--kind tracks\|albums\|artists\|all]` | search Deezer |
| `charts [--limit N]` | Deezer chart |
| `preview TRACK [-o PATH] [--overwrite]` | download a preview |
| `download TRACK [-o PATH] [--overwrite]` | download a full track (alias `full`) |
| `track ID` | track metadata |
| `album ID` | album metadata |
| `artist ID` | artist metadata |

Global options (`--token`, `--download-dir`, `--ffmpeg`, `--throttle`,
`--json`, `-v`, `--verbose`, `--version`) go **before** the command name:

```bash
fastmusic --download-dir music --verbose download 3135556
```

The module entry point also works:

```bash
python -m fastmusic --version
```

<a id="en-internals"></a>

## How it works

1. **Deezer** is used for search, metadata, charts and 30-second previews.
   Requests are serialized with a configurable throttle.
2. A **preview** is downloaded directly from `track.preview_url` and saved
   atomically.
3. A **full track** is searched on YouTube with `yt-dlp` using several fallback
   queries. Only `bestaudio/best` is downloaded, then `ffmpeg` converts it to
   MP3.
4. **Tags** are written with `mutagen`: `TIT2` (title), `TPE1` (artist),
   `TALB` (album), `TPE2` (album artist) and `APIC` (cover). The cover is
   fetched at the highest available quality.

If `ffmpeg` is missing, `FFmpegNotFoundError` is raised before any download.
If tagging fails, the file is still returned and `DownloadResult.tagged` is
`False`.

<a id="en-development"></a>

## Development and tests

Tests are fully offline: Deezer, HTTP sessions, `yt-dlp` and tagging are mocked.
There are **68 tests**.

```bash
pip install -e ".[dev]"
pytest
pytest --cov=fastmusic --cov-report=term-missing
ruff check .
ruff format --check .
mypy
```

Build and publish:

```bash
python -m build
twine check dist/*
```

Publishing to PyPI is automated in
[`release.yml`](.github/workflows/release.yml) through Trusted Publishing: the
workflow runs when a GitHub Release is published and uses the `pypi`
environment. For a manual upload:

```bash
twine upload dist/*
```

Before a release, update the version in `pyproject.toml` and
`src/fastmusic/__init__.py`, then create a tag:

```bash
git tag -a vX.Y.Z -m "fastmusic X.Y.Z"
git push origin vX.Y.Z
```

Contributing is described in [CONTRIBUTING.md](CONTRIBUTING.md), the security
policy lives in [SECURITY.md](SECURITY.md), and changes are listed in
[CHANGELOG.md](CHANGELOG.md).

The HTML documentation lives in [`docs/index.html`](docs/index.html); the live
site is [vlad-abobus.github.io/FastMusicAPI](https://vlad-abobus.github.io/FastMusicAPI/).
The page is bilingual with an RU/EN switch in the header and opens in English
by default.

<a id="en-legal"></a>

## Legal notice

This library is a tool. Previews are provided by Deezer; full tracks are
downloaded from YouTube. Use it only for content you have the right to download,
and comply with the Deezer and YouTube terms of service and the laws of your
country. The authors are not responsible for misuse.

<a id="en-license"></a>

## License

MIT. See [LICENSE](LICENSE).

Author — [vlad-abobus](https://github.com/vlad-abobus).

---

<a id="russian"></a>

# 🇷🇺 Русский

`fastmusic` — компактная и полностью типизированная Python-библиотека для работы с музыкой:

- поиск треков, альбомов и исполнителей через **Deezer API**;
- чарты, топ треков исполнителя и похожие исполнители;
- скачивание **30-секундных превью** напрямую с серверов Deezer;
- поиск и скачивание **полного трека** с YouTube через `yt-dlp`;
- конвертация в **MP3** через `ffmpeg`;
- автоматическая запись чистых **ID3-тегов** (название, исполнитель, альбом) и
  **обложки в высоком качестве** из Deezer через `mutagen`;
- готовый **CLI** с точкой входа `fastmusic`.

Библиотека не содержит GUI, радио, SQLite и привязки к конкретной ОС.

## Содержание

- [Требования](#ru-requirements)
- [Установка](#ru-installation)
- [Быстрый старт](#ru-quickstart)
- [Конфигурация](#ru-configuration)
- [Публичный API](#ru-api)
- [Модели](#ru-models)
- [Исключения](#ru-errors)
- [CLI](#ru-cli)
- [Как это работает](#ru-internals)
- [Разработка и тесты](#ru-development)
- [Правовая заметка](#ru-legal)
- [Лицензия](#ru-license)

<a id="ru-requirements"></a>

## Требования

- Python **3.10+**;
- интернет для Deezer и YouTube;
- **ffmpeg** в `PATH` (или явно указанный путь) — нужен только для полных треков.

Установка ffmpeg:

```bash
# Windows (winget)
winget install Gyan.FFmpeg

# macOS (Homebrew)
brew install ffmpeg

# Debian / Ubuntu
sudo apt install ffmpeg
```

<a id="ru-installation"></a>

## Установка

```bash
pip install fastmusic
```

Для разработки:

```bash
git clone https://github.com/vlad-abobus/FastMusicAPI.git
cd fastmusic
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux / macOS
pip install -e ".[dev]"
```

<a id="ru-quickstart"></a>

## Быстрый старт

```python
from fastmusic import full, preview, search

tracks = search("Daft Punk Get Lucky", limit=5)
track = tracks[0]

print(track.display_name)  # Daft Punk - Get Lucky
print(track.duration_text)  # 4:08

# 30-секундное превью с Deezer
preview_result = preview(track)
print(preview_result.path)

# Полный трек: YouTube -> MP3 -> ID3-теги + обложка
full_result = full(track)
print(full_result.path)
print(full_result.tagged, full_result.cover_embedded)
```

Файлы по умолчанию сохраняются в `./downloads`, превью — в
`./downloads/previews`. Имя полного трека формируется как
`Исполнитель - Название.mp3`, имя превью — `Исполнитель - Название (preview).mp3`.

<a id="ru-configuration"></a>

## Конфигурация

Для токена Deezer, отдельной папки, таймаутов и собственного экземпляра
загрузчика используйте `FastMusicClient`:

```python
from fastmusic import FastMusicClient

client = FastMusicClient(
    token="YOUR_DEEZER_TOKEN",  # необязательно
    download_dir="music",
    preview_dir="music/previews",
    throttle_interval=0.2,  # пауза между запросами к Deezer
    ffmpeg_path="C:/ffmpeg/bin/ffmpeg.exe",
    timeout=30.0,
)

track = client.search("Daft Punk Get Lucky", limit=1)[0]
result = client.full(track, embed_cover=True)
```

Токен также читается из `DEEZER_TOKEN` или `FASTMUSIC_DEEZER_TOKEN`.
Поддерживаемые переменные окружения:

| Переменная | Назначение |
| --- | --- |
| `DEEZER_TOKEN` | токен Deezer API (необязательно) |
| `FASTMUSIC_DEEZER_TOKEN` | альтернативное имя токена (приоритет выше) |
| `FASTMUSIC_DOWNLOAD_DIR` | папка загрузок по умолчанию |
| `FASTMUSIC_FFMPEG` | явный путь к `ffmpeg` |
| `FFMPEG_PATH` | резервное имя для пути к `ffmpeg` |

Глобальные функции используют лениво создаваемый клиент. Его можно заменить:

```python
from fastmusic import configure, get_client

configure(download_dir="music", throttle_interval=0.1)
print(get_client().download_dir)
```

<a id="ru-api"></a>

## Публичный API

| Функция | Описание |
| --- | --- |
| `search(query, limit=20)` | поиск треков |
| `search_tracks(query, limit=20)` | явный алиас `search` |
| `search_albums(query, limit=20)` | поиск альбомов |
| `search_artists(query, limit=20)` | поиск исполнителей |
| `search_all(query, limit=20)` | треки, альбомы и исполнители за один вызов |
| `charts(limit=20)` | чарт Deezer |
| `artist_top(artist_id, limit=10)` | топ треков исполнителя |
| `related_artists(artist_id, limit=10)` | похожие исполнители |
| `get_track(track_id)` | метаданные трека |
| `get_album(album_id)` | метаданные альбома |
| `get_artist(artist_id)` | метаданные исполнителя |
| `preview(track, destination=None, overwrite=False)` | скачать 30-секундное превью |
| `full(track, destination=None, overwrite=False, embed_tags=True, embed_cover=True, queries=None)` | скачать полный MP3 |
| `download(track, kind="full", ...)` | универсальная загрузка (`"preview"` / `"full"`) |
| `cleanup_previews()` | удалить папку превью и вернуть число файлов |

`track` в `preview`, `full` и `download` — это объект `Track` или числовой ID Deezer.
`destination` может быть папкой или полным путём к файлу `.mp3`.

```python
from fastmusic import artist_top, charts, get_album, related_artists

for track in charts(limit=10):
    print(track.display_name)

album = get_album(302127)
top = artist_top(27, limit=5)
similar = related_artists(27, limit=5)
```

Поведение загрузки:

- если `overwrite=False` и файл уже существует и не пуст, он переиспользуется
  (`DownloadResult.reused_existing == True`);
- превью скачивается напрямую по `track.preview_url` и сохраняется атомарно
  через временный файл `.part`;
- полный трек ищется в YouTube с несколькими запасными запросами; можно передать
  свои через `queries`;
- ошибка записи тегов не удаляет успешно скачанный файл — вернётся
  `DownloadResult.tagged == False`.

<a id="ru-models"></a>

## Модели

Все модели — `@dataclass(frozen=True, slots=True)`.

| Модель | Поля и свойства |
| --- | --- |
| `Track` | `id`, `title`, `artist`, `album`, `duration`, `preview_url`, `cover_url`, `cover_small`, `release_date`; свойства `display_name`, `duration_text`, `deezer_url`, `search_query`, `preview` |
| `Album` | `id`, `title`, `artist`, `cover_url`, `cover_small`, `track_count`, `release_date`, `record_type`; свойства `artist_name`, `deezer_url` |
| `Artist` | `id`, `name`, `picture_url`, `picture_small`, `fans`, `albums`; свойство `deezer_url` |
| `DownloadResult` | `track`, `path`, `kind` (`"preview"` / `"full"`), `tagged`, `cover_embedded`, `reused_existing`, `size_bytes`; свойства `is_preview`, `source` (`"Deezer"` / `"YouTube"`) |
| `SearchResults` | `query`, `tracks`, `albums`, `artists`; свойства `total`, `__len__` |

```python
from fastmusic import Album, Artist, DownloadResult, SearchResults, Track

track: Track
album: Album
artist: Artist
result: DownloadResult
results: SearchResults
```

`Track.cover_url` содержит максимальное доступное качество обложки
(`cover_xl` → `cover_big` → `cover_medium` → `cover`).

<a id="ru-errors"></a>

## Исключения

Все ошибки наследуются от `FastMusicError`:

```text
FastMusicError
├── ConfigurationError
├── DeezerError
├── InvalidQueryError
├── NotFoundError
│   ├── TrackNotFoundError
│   ├── AlbumNotFoundError
│   └── ArtistNotFoundError
├── PreviewUnavailableError
├── DownloadError
│   ├── FFmpegNotFoundError
│   └── YouTubeError
└── TaggingError
```

```python
from fastmusic import FastMusicError, PreviewUnavailableError, preview

try:
    preview(track)
except PreviewUnavailableError:
    print("У трека нет Deezer-превью")
except FastMusicError as exc:
    print(f"Ошибка: {exc}")
```

<a id="ru-cli"></a>

## CLI

```bash
fastmusic search "Daft Punk Get Lucky" --limit 5
fastmusic search "Daft Punk" --kind albums --limit 5
fastmusic charts --limit 10
fastmusic preview 3135556 --output downloads
fastmusic download 3135556
fastmusic download "Daft Punk - Get Lucky" --output music
fastmusic track 3135556
fastmusic album 302127
fastmusic artist 27
fastmusic --json search "Daft Punk" --limit 2
```

Команды:

| Команда | Описание |
| --- | --- |
| `search QUERY [--limit N] [--kind tracks\|albums\|artists\|all]` | поиск в Deezer |
| `charts [--limit N]` | чарт Deezer |
| `preview TRACK [-o PATH] [--overwrite]` | скачать превью |
| `download TRACK [-o PATH] [--overwrite]` | скачать полный трек (алиас `full`) |
| `track ID` | метаданные трека |
| `album ID` | метаданные альбома |
| `artist ID` | метаданные исполнителя |

Глобальные параметры (`--token`, `--download-dir`, `--ffmpeg`, `--throttle`,
`--json`, `-v`, `--verbose`, `--version`) указываются **до** названия команды:

```bash
fastmusic --download-dir music --verbose download 3135556
```

Также работает запуск через модуль:

```bash
python -m fastmusic --version
```

<a id="ru-internals"></a>

## Как это работает

1. **Deezer** используется для поиска, метаданных, чартов и 30-секундных
   превью. Запросы сериализуются с настраиваемым троттлингом.
2. **Превью** скачивается напрямую по `track.preview_url` и сохраняется атомарно.
3. **Полный трек** ищется в YouTube через `yt-dlp` с несколькими запасными
   поисковыми запросами. Скачивается только аудио `bestaudio/best`, затем
   `ffmpeg` конвертирует его в MP3.
4. **Теги** записываются через `mutagen`: `TIT2` (название), `TPE1`
   (исполнитель), `TALB` (альбом), `TPE2` (album artist) и `APIC` (обложка).
   Обложка берётся в максимальном качестве.

Если `ffmpeg` не найден, выбрасывается `FFmpegNotFoundError` ещё до загрузки.
Если не удалось записать теги, файл всё равно возвращается, а
`DownloadResult.tagged` будет `False`.

<a id="ru-development"></a>

## Разработка и тесты

Тесты полностью изолированы от сети: Deezer, HTTP-сессии, `yt-dlp` и
тегирование подменяются моками. Всего **68 тестов**.

```bash
pip install -e ".[dev]"
pytest
pytest --cov=fastmusic --cov-report=term-missing
ruff check .
ruff format --check .
mypy
```

Сборка и публикация:

```bash
python -m build
twine check dist/*
```

Публикация на PyPI автоматизирована в
[`release.yml`](.github/workflows/release.yml) через Trusted Publishing:
workflow запускается при публикации GitHub Release и использует окружение
`pypi`. Для ручной загрузки:

```bash
twine upload dist/*
```

Перед релизом обновите версию в `pyproject.toml` и
`src/fastmusic/__init__.py`, затем создайте тег:

```bash
git tag -a vX.Y.Z -m "fastmusic X.Y.Z"
git push origin vX.Y.Z
```

Участие в разработке описано в [CONTRIBUTING.md](CONTRIBUTING.md), политика
безопасности — в [SECURITY.md](SECURITY.md), история изменений — в
[CHANGELOG.md](CHANGELOG.md).

HTML-документация находится в [`docs/index.html`](docs/index.html), живая
версия — [vlad-abobus.github.io/FastMusicAPI](https://vlad-abobus.github.io/FastMusicAPI/).
Страница двуязычная: переключатель RU/EN находится в шапке; по умолчанию
открывается английская версия.

<a id="ru-legal"></a>

## Правовая заметка

Библиотека — инструмент. Превью предоставляются Deezer, полные треки
загружаются с YouTube. Используйте её только для контента, который вы вправе
скачивать, и соблюдайте условия использования Deezer, YouTube и
законодательство вашей страны. Авторы не несут ответственности за
неправомерное использование.

<a id="ru-license"></a>

## Лицензия

MIT. См. [LICENSE](LICENSE).

Автор — [vlad-abobus](https://github.com/vlad-abobus).
