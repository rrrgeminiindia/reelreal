from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.api.clips import router as clips_router
from backend.api.projects import router as projects_router
from backend.config import DATA_DIR

app = FastAPI(title="Local AI Reel Maker", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(projects_router)
app.include_router(clips_router)
app.mount("/media", StaticFiles(directory=str(DATA_DIR)), name="media")
