from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, HTTPException

from backend.models.project import ProjectCreate
from backend.services.hardware import detect_hardware
from backend.services.storage import create_project, load_clips, load_project
from backend.workers.pipeline import process_project

router = APIRouter()


@router.get("/health")
def health():
    return {"ok": True, "hardware": detect_hardware()}


@router.post("/projects")
def create(request: ProjectCreate):
    return create_project(request)


@router.get("/projects/{project_id}")
def get_project(project_id: str):
    try:
        return load_project(project_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Project not found")


@router.get("/projects/{project_id}/status")
def get_status(project_id: str):
    try:
        project = load_project(project_id)
        return {
            "id": project.id,
            "stage": project.status,
            "progress": project.progress,
            "message": project.message,
            "error": project.error,
        }
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Project not found")


@router.post("/projects/{project_id}/process")
def start_processing(project_id: str, background_tasks: BackgroundTasks):
    try:
        project = load_project(project_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Project not found")

    if project.status not in {"CREATED", "FAILED", "COMPLETE"}:
        return {"started": False, "message": f"Project is already {project.status}"}

    background_tasks.add_task(process_project, project_id)
    return {"started": True, "project_id": project_id}


@router.get("/projects/{project_id}/clips")
def get_clips(project_id: str):
    try:
        load_project(project_id)
        return load_clips(project_id)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Project not found")
