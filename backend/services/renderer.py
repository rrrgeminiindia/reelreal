from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from backend.config import EXPORT_HEIGHT, EXPORT_WIDTH, PREVIEW_HEIGHT, PREVIEW_WIDTH, VIDEO_ENCODER
from backend.services.captions import generate_ass


def _ffmpeg_subtitle_path(path: Path) -> str:
    # FFmpeg filter syntax on Windows needs escaped drive colon and forward slashes.
    value = str(path.resolve()).replace("\\", "/")
    value = value.replace(":", r"\:").replace("'", r"\'")
    return value


def ffmpeg_nvenc_test_passes() -> bool:
    if shutil.which("ffmpeg") is None:
        return False
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "color=size=64x64:rate=1:color=black",
        "-frames:v", "1", "-c:v", "h264_nvenc", "-f", "null", "-",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        return result.returncode == 0
    except Exception:
        return False


class VideoRenderer:
    def __init__(self):
        if shutil.which("ffmpeg") is None:
            raise RuntimeError("FFmpeg is not installed or not on PATH")
        requested = VIDEO_ENCODER.lower()
        if requested == "nvenc":
            if not ffmpeg_nvenc_test_passes():
                raise RuntimeError("VIDEO_ENCODER=nvenc was requested, but the FFmpeg NVENC capability test failed")
            self.encoder = "h264_nvenc"
        elif requested == "cpu":
            self.encoder = "libx264"
        else:
            self.encoder = "h264_nvenc" if ffmpeg_nvenc_test_passes() else "libx264"

    def render(
        self,
        source_path: Path,
        transcript: dict,
        start: float,
        end: float,
        output_path: Path,
        captions_path: Path | None,
        caption_preset: str = "bold",
        width: int = PREVIEW_WIDTH,
        height: int = PREVIEW_HEIGHT,
        burn_captions: bool = True,
    ) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        duration = max(0.1, end - start)

        filters = [
            f"scale='if(gt(a,{width}/{height}),-2,{width})':'if(gt(a,{width}/{height}),{height},-2)'",
            f"crop={width}:{height}",
        ]

        if burn_captions and captions_path is not None:
            generate_ass(transcript, start, end, captions_path, caption_preset)
            filters.append(f"subtitles='{_ffmpeg_subtitle_path(captions_path)}'")

        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{start:.3f}",
            "-t", f"{duration:.3f}",
            "-i", str(source_path),
            "-vf", ",".join(filters),
            "-c:v", self.encoder,
        ]
        if self.encoder == "libx264":
            cmd += ["-preset", "veryfast", "-crf", "23"]
        else:
            cmd += ["-preset", "fast", "-cq", "23"]
        cmd += [
            "-c:a", "aac",
            "-b:a", "160k",
            "-movflags", "+faststart",
            str(output_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg render failed: {result.stderr[-2000:]}")
        return output_path

    def render_preview(self, *args, **kwargs) -> Path:
        return self.render(*args, **kwargs, width=PREVIEW_WIDTH, height=PREVIEW_HEIGHT)

    def render_export(self, *args, **kwargs) -> Path:
        return self.render(*args, **kwargs, width=EXPORT_WIDTH, height=EXPORT_HEIGHT)
