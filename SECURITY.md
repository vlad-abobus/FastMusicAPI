# Security Policy

## Supported versions

Security fixes are provided for the latest released `0.1.x` version.

## Reporting a vulnerability

Please do not open a public issue for security problems.

Use GitHub private vulnerability reporting:

https://github.com/vlad-abobus/FastMusicAPI/security/advisories/new

Include the affected version, a description of the issue and, when possible, a
minimal reproduction. You can expect an initial response within seven days.
Please allow time for a fix to be released before disclosing the issue
publicly.

## Scope

fastmusic downloads previews from Deezer and full tracks from YouTube through
`yt-dlp`. Vulnerabilities in those third-party services, in `yt-dlp`, `ffmpeg`
or `mutagen`, should be reported to their respective projects.
