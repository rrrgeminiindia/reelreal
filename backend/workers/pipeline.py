from __future__ import annotations

import threading
import uuid
from pathlib import Path

from backend.models.project import Clip, JobStatus
from backend.services.audio import extract_audio
from backend.services.downloader import VideoDownloader
from backend.services.highlights import HighlightProvider
from backend.services.renderer import VideoRenderer
from backend.services.storage import (
    _atomic_write_json,
    load_project,
    project_dir,
    read_json,
    save_clips,
    save_project,
)
from backend.services.timestamp_refiner import refine_clip, transcript_text_for_range
from backend.services.transcription import FasterWhisperTranscriber


PIPELINE_LOCK = threading.Lock()


def _update(project_id: str, status: JobStatus, progress: int, message: str, error: str | None = None):
    project = load_project(project_id)
    project.status = status
    project.progress = progress
    project.message = message
    project.error = error
    save_project(project)
    return project


def process_project(project_id: str) -> None:
    # One expensive job at a time, matching the low-VRAM design.
    with PIPELINE_LOCK:
        try:
            project = load_project(project_id)
            pdir = project_dir(project_id)

            _update(project_id, JobStatus.DOWNLOADING, 5, "Downloading video")
            video_meta = VideoDownloader().download(project.source_url, pdir)
            project = load_project(project_id)
            project.title = video_meta.get("title") or project.title
            project.duration = video_meta.get("duration") or project.duration
            project.source_path = "source.mp4"
            project.metadata.update({k: v for k, v in video_meta.items() if k != "video_path"})
            save_project(project)

            source_path = pdir / "source.mp4"
            _update(project_id, JobStatus.EXTRACTING_AUDIO, 20, "Extracting 16 kHz mono audio")
            audio_path = extract_audio(source_path, pdir / "audio.wav")

            _update(project_id, JobStatus.TRANSCRIBING, 35, "Transcribing speech with word timestamps")
            transcript_path = pdir / "transcript.json"
            transcript = FasterWhisperTranscriber().transcribe(audio_path, transcript_path)

            _update(project_id, JobStatus.ANALYZING, 60, "Finding candidate highlights")
            highlight_path = pdir / "highlights.json"
            candidates = read_json(highlight_path)
            if not candidates:
                candidates = HighlightProvider().analyze(
                    transcript,
                    clip_count=project.clip_count,
                    min_duration=project.min_duration,
                    max_duration=project.max_duration,
                )
                _atomic_write_json(highlight_path, candidates)

            _update(project_id, JobStatus.REFINING_CLIPS, 72, "Refining clip boundaries")
            clips: list[Clip] = []
            for candidate in candidates[: project.clip_count]:
                refined = refine_clip(candidate, transcript, project.min_duration, project.max_duration)
                clip = Clip(
                    id=uuid.uuid4().hex[:10],
                    project_id=project_id,
                    start=refined["start"],
                    end=refined["end"],
                    title=refined.get("title", "Suggested clip"),
                    transcript=transcript_text_for_range(transcript, refined["start"], refined["end"]),
                    hook_score=float(refined.get("hook_score", 0)),
                    value_score=float(refined.get("value_score", 0)),
                    emotion_score=float(refined.get("emotion_score", 0)),
                    standalone_score=float(refined.get("standalone_score", 0)),
                    payoff_score=float(refined.get("payoff_score", 0)),
                    clarity_score=float(refined.get("clarity_score", 0)),
                    overall_score=float(refined.get("overall_score", 0)),
                    reason=refined.get("reason", ""),
                )
                clips.append(clip)
            save_clips(project_id, clips)

            _update(project_id, JobStatus.RENDERING_PREVIEWS, 80, "Rendering vertical previews")
            renderer = VideoRenderer()
            for index, clip in enumerate(clips, start=1):
                preview = pdir / "previews" / f"{clip.id}.mp4"
                captions = pdir / "captions" / f"{clip.id}.ass"
                renderer.render_preview(
                    source_path=source_path,
                    transcript=transcript,
                    start=clip.start,
                    end=clip.end,
                    output_path=preview,
                    captions_path=captions,
                    caption_preset=clip.caption_preset,
                    burn_captions=project.captions,
                )
                clip.preview_path = str(preview.relative_to(pdir))
                save_clips(project_id, clips)
                progress = 80 + int(18 * index / max(1, len(clips)))
                _update(project_id, JobStatus.RENDERING_PREVIEWS, progress, f"Rendered preview {index}/{len(clips)}")

            _update(project_id, JobStatus.COMPLETE, 100, "Processing complete")
        except Exception as exc:
            _update(project_id, JobStatus.FAILED, 100, "Processing failed", str(exc))
