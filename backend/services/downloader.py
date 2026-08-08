from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

from yt_dlp import YoutubeDL


class VideoDownloader:
    ALLOWED_HOSTS = {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "youtu.be",
        "music.youtube.com",
    }

    def _validate_url(self, url: str) -> None:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in self.ALLOWED_HOSTS:
            raise ValueError("Please provide a valid YouTube URL")

    def download(self, url: str, project_dir: Path) -> dict:
        self._validate_url(url)
        output_path = project_dir / "source.mp4"
        if output_path.exists() and output_path.stat().st_size > 0:
            return {"video_path": str(output_path), "cached": True}

        options = {
            "format": "bv*[height<=1080]+ba/b[height<=1080]/b",
            "outtmpl": str(project_dir / "source.%(ext)s"),
            "merge_output_format": "mp4",
            "postprocessors": [{"key": "FFmpegVideoConvertor", "preferedformat": "mp4"}],
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
        }

        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True)

        # yt-dlp normally produces source.mp4 after merge. If not, normalize it.
        if not output_path.exists():
            candidates = sorted(project_dir.glob("source.*"))
            media = [p for p in candidates if p.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov"}]
            if not media:
                raise RuntimeError("yt-dlp completed but no downloaded video was found")
            raise RuntimeError(f"Downloaded video was not normalized to MP4. Found: {media[0].name}")

        return {
            "title": info.get("title"),
            "duration": info.get("duration"),
            "width": info.get("width"),
            "height": info.get("height"),
            "fps": info.get("fps"),
            "video_path": str(output_path),
            "cached": False,
        }
