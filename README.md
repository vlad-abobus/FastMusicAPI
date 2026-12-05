# fastmusic

[![PyPI](https://img.shields.io/pypi/v/fastmusic.svg)](https://pypi.org/project/fastmusic/)
[![Python](https://img.shields.io/pypi/pyversions/fastmusic.svg)](https://pypi.org/project/fastmusic/)
[![CI](https://github.com/vlad-abobus/FastMusicAPI/actions/workflows/ci.yml/badge.svg)](https://github.com/vlad-abobus/FastMusicAPI/actions/workflows/ci.yml)
[![Docs](https://img.shields.io/badge/docs-online-22d3ee)](https://vlad-abobus.github.io/FastMusicAPI/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Typed](https://img.shields.io/badge/typing-py.typed-blue.svg)](src/fastmusic/py.typed)
[![GitHub](https://img.shields.io/badge/GitHub-FastMusicAPI-181717?logo=github)](https://github.com/vlad-abobus/FastMusicAPI)

**Документация:** [Русский](#russian) · [English](#english) · [HTML-версия](https://vlad-abobus.github.io/FastMusicAPI/)

---

<a id="russian"></a>

# 🇷🇺 Русский

`fastmusic` — высокоуровневая Python-библиотека для работы с музыкой:

- поиск треков, альбомов и исполнителей через **Deezer API**;
- чарты, топ треков исполнителя и похожие исполнители;
- скачивание **30-секундных превью** напрямую с серверов Deezer;
- поиск и скачивание **полного трека** с YouTube через `yt-dlp`;
- конвертация в **MP3** через `ffmpeg`;
- автоматическая запись чистых **ID3-тегов** (название, исполнитель, альбом) и
  **обложки в высоком качестве** из Deezer через `mutagen`;
- готовый **CLI** с точкой входа `fastmusic`.


## Проект 
Библиотека выросла из проекта **[FastMusic](https://github.com/vlad-abobus/FastMusic)** — настольного и Android-плеера. Само приложение использует встроенную реализацию, а этот пакет выносит ту же логику поиска, скачивания и записи метаданных в чистый и переиспользуемый Python API + CLI.
<img src="https://github.com/vlad-abobus/FastMusic/blob/main/image.png?raw=true">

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
cd FastMusicAPI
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

## Полная документация 

Полную документацию вы можете найти на удобном сайте https://vlad-abobus.github.io/FastMusicAPI/
