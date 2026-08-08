from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("REEL_MAKER_DATA_DIR", ROOT_DIR / "data")).resolve()
PROJECTS_DIR = DATA_DIR / "projects"
LOGS_DIR = ROOT_DIR / "logs"

PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

TRANSCRIPTION_MODEL = os.getenv("TRANSCRIPTION_MODEL", "base")
# GTX 960M-era CUDA stacks can be awkward with newer CTranslate2 builds.
# CPU is the safe default. Set TRANSCRIPTION_DEVICE=cuda after CPU mode works.
TRANSCRIPTION_DEVICE = os.getenv("TRANSCRIPTION_DEVICE", "cpu")
TRANSCRIPTION_COMPUTE_TYPE = os.getenv(
    "TRANSCRIPTION_COMPUTE_TYPE",
    "int8" if TRANSCRIPTION_DEVICE == "cpu" else "float16",
)

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b")

PREVIEW_WIDTH = int(os.getenv("PREVIEW_WIDTH", "540"))
PREVIEW_HEIGHT = int(os.getenv("PREVIEW_HEIGHT", "960"))
EXPORT_WIDTH = int(os.getenv("EXPORT_WIDTH", "1080"))
EXPORT_HEIGHT = int(os.getenv("EXPORT_HEIGHT", "1920"))

VIDEO_ENCODER = os.getenv("VIDEO_ENCODER", "auto")
