from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.models.project import ClipUpdate
from backend.services.renderer import VideoRenderer
from backend.services.storage import find_clip, project_dir, read_json, update_clip

router = APIRouter()


@router.patch("/clips/{clip_id}")
def patch_clip(clip_id: str, request: ClipUpdate):
    try:
        project, clip, clips = find_clip(clip_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Clip not found")

    changes = request.model_dump(exclude_none=True)
    for key, value in changes.items():
        setattr(clip, key, value)
    if clip.end <= clip.start:
        raise HTTPException(status_code=400, detail="end must be greater than start")
    if project.duration and clip.end > project.duration:
        raise HTTPException(status_code=400, detail="end exceeds source video duration")

    # Any edit invalidates the old preview/export.
    clip.preview_path = None
    clip.export_path = None
    update_clip(clip, clips)
    return clip


@router.post("/clips/{clip_id}/render")
def render_preview(clip_id: str):
    try:
        project, clip, clips = find_clip(clip_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Clip not found")

    pdir = project_dir(project.id)
    transcript = read_json(pdir / "transcript.json")
    if not transcript:
        raise HTTPException(status_code=409, detail="Transcript is missing")

    try:
        preview = pdir / "previews" / f"{clip.id}.mp4"
        captions = pdir / "captions" / f"{clip.id}.ass"
        VideoRenderer().render_preview(
            source_path=pdir / "source.mp4",
            transcript=transcript,
            start=clip.start,
            end=clip.end,
            output_path=preview,
            captions_path=captions,
            caption_preset=clip.caption_preset,
            burn_captions=project.captions,
        )
        clip.preview_path = str(preview.relative_to(pdir))
        update_clip(clip, clips)
        return clip
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/clips/{clip_id}/export")
def export_clip(clip_id: str):
    try:
        project, clip, clips = find_clip(clip_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Clip not found")

    pdir = project_dir(project.id)
    transcript = read_json(pdir / "transcript.json")
    if not transcript:
        raise HTTPException(status_code=409, detail="Transcript is missing")

    try:
        export = pdir / "exports" / f"{clip.id}_1080x1920.mp4"
        captions = pdir / "captions" / f"{clip.id}_export.ass"
        VideoRenderer().render_export(
            source_path=pdir / "source.mp4",
            transcript=transcript,
            start=clip.start,
            end=clip.end,
            output_path=export,
            captions_path=captions,
            caption_preset=clip.caption_preset,
            burn_captions=project.captions,
        )
        clip.export_path = str(export.relative_to(pdir))
        update_clip(clip, clips)
        return clip
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
