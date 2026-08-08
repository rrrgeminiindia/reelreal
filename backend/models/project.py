from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, HttpUrl, model_validator


class JobStatus(StrEnum):
    CREATED = "CREATED"
    DOWNLOADING = "DOWNLOADING"
    EXTRACTING_AUDIO = "EXTRACTING_AUDIO"
    TRANSCRIBING = "TRANSCRIBING"
    ANALYZING = "ANALYZING"
    REFINING_CLIPS = "REFINING_CLIPS"
    RENDERING_PREVIEWS = "RENDERING_PREVIEWS"
    COMPLETE = "COMPLETE"
    FAILED = "FAILED"


class ProjectCreate(BaseModel):
    url: HttpUrl
    clip_count: int = Field(default=5, ge=1, le=10)
    min_duration: int = Field(default=25, ge=10, le=120)
    max_duration: int = Field(default=60, ge=15, le=180)
    captions: bool = True

    @model_validator(mode="after")
    def validate_duration_range(self):
        if self.min_duration >= self.max_duration:
            raise ValueError("min_duration must be smaller than max_duration")
        return self


class ProjectState(BaseModel):
    id: str
    source_url: str
    clip_count: int
    min_duration: int
    max_duration: int
    captions: bool = True
    title: str | None = None
    duration: float | None = None
    source_path: str | None = None
    status: JobStatus = JobStatus.CREATED
    progress: int = 0
    message: str = "Project created"
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class Clip(BaseModel):
    id: str
    project_id: str
    start: float
    end: float
    title: str
    transcript: str = ""
    hook_score: float = 0
    value_score: float = 0
    emotion_score: float = 0
    standalone_score: float = 0
    payoff_score: float = 0
    clarity_score: float = 0
    overall_score: float = 0
    reason: str = ""
    crop_mode: str = "center"
    caption_preset: str = "bold"
    preview_path: str | None = None
    export_path: str | None = None


class ClipUpdate(BaseModel):
    start: float | None = Field(default=None, ge=0)
    end: float | None = Field(default=None, ge=0)
    title: str | None = None
    caption_preset: str | None = None
