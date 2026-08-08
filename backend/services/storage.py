from __future__ import annotations

import json
import os
import tempfile
import uuid
from pathlib import Path
from typing import Any

from backend.config import PROJECTS_DIR
from backend.models.project import Clip, ProjectCreate, ProjectState


def project_dir(project_id: str) -> Path:
    if not project_id or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for ch in project_id):
        raise ValueError("Invalid project id")
    return PROJECTS_DIR / project_id


def _atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.stem + "_", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def create_project(request: ProjectCreate) -> ProjectState:
    project_id = uuid.uuid4().hex[:8]
    pdir = project_dir(project_id)
    for child in ("captions", "previews", "clips", "exports"):
        (pdir / child).mkdir(parents=True, exist_ok=True)

    project = ProjectState(
        id=project_id,
        source_url=str(request.url),
        clip_count=request.clip_count,
        min_duration=request.min_duration,
        max_duration=request.max_duration,
        captions=request.captions,
    )
    save_project(project)
    return project


def save_project(project: ProjectState) -> None:
    _atomic_write_json(project_dir(project.id) / "project.json", project.model_dump(mode="json"))


def load_project(project_id: str) -> ProjectState:
    path = project_dir(project_id) / "project.json"
    data = read_json(path)
    if data is None:
        raise FileNotFoundError(project_id)
    return ProjectState.model_validate(data)


def save_clips(project_id: str, clips: list[Clip]) -> None:
    _atomic_write_json(
        project_dir(project_id) / "clips.json",
        [clip.model_dump(mode="json") for clip in clips],
    )


def load_clips(project_id: str) -> list[Clip]:
    data = read_json(project_dir(project_id) / "clips.json", [])
    return [Clip.model_validate(item) for item in data]


def find_clip(clip_id: str) -> tuple[ProjectState, Clip, list[Clip]]:
    for pdir in PROJECTS_DIR.iterdir():
        if not pdir.is_dir():
            continue
        clips_path = pdir / "clips.json"
        if not clips_path.exists():
            continue
        clips = [Clip.model_validate(item) for item in read_json(clips_path, [])]
        for clip in clips:
            if clip.id == clip_id:
                return load_project(clip.project_id), clip, clips
    raise FileNotFoundError(clip_id)


def update_clip(updated: Clip, clips: list[Clip]) -> None:
    for i, clip in enumerate(clips):
        if clip.id == updated.id:
            clips[i] = updated
            save_clips(updated.project_id, clips)
            return
    raise FileNotFoundError(updated.id)
