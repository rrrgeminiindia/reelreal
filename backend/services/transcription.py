from __future__ import annotations

from pathlib import Path

from backend.config import (
    TRANSCRIPTION_COMPUTE_TYPE,
    TRANSCRIPTION_DEVICE,
    TRANSCRIPTION_MODEL,
)
from backend.services.storage import _atomic_write_json, read_json


class FasterWhisperTranscriber:
    def __init__(
        self,
        model_name: str = TRANSCRIPTION_MODEL,
        device: str = TRANSCRIPTION_DEVICE,
        compute_type: str = TRANSCRIPTION_COMPUTE_TYPE,
    ):
        self.model_name = model_name
        self.device = device
        self.compute_type = compute_type

    def transcribe(self, audio_path: Path, output_path: Path) -> dict:
        cached = read_json(output_path)
        if cached:
            return cached

        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RuntimeError("faster-whisper is not installed") from exc

        try:
            model = WhisperModel(
                self.model_name,
                device=self.device,
                compute_type=self.compute_type,
            )
        except Exception as exc:
            if self.device == "cuda":
                raise RuntimeError(
                    "CUDA transcription failed to initialize. Set TRANSCRIPTION_DEVICE=cpu and try again. "
                    f"Original error: {exc}"
                ) from exc
            raise

        segments_iter, info = model.transcribe(
            str(audio_path),
            word_timestamps=True,
            vad_filter=True,
            beam_size=5,
        )

        segments = []
        for segment in segments_iter:
            words = []
            if segment.words:
                for word in segment.words:
                    words.append({
                        "word": word.word.strip(),
                        "start": float(word.start or segment.start),
                        "end": float(word.end or segment.end),
                    })
            segments.append({
                "start": float(segment.start),
                "end": float(segment.end),
                "text": segment.text.strip(),
                "words": words,
            })

        result = {
            "language": info.language,
            "language_probability": float(info.language_probability),
            "segments": segments,
        }
        _atomic_write_json(output_path, result)
        del model
        return result
