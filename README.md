# Local AI Reel Maker — runnable MVP

This repository implements the practical MVP described in the supplied GTX 960M implementation plan:

`YouTube URL -> download -> 16 kHz audio -> faster-whisper -> local highlight selection -> timestamp refinement -> 9:16 preview -> burned captions -> edit -> 1080x1920 export`

The application is intentionally local-first and processes heavy stages sequentially. Whisper defaults to CPU for reliability on older CUDA hardware. Rendering automatically tests NVIDIA NVENC and falls back to CPU H.264.

## 1. What is implemented

- FastAPI backend.
- React + Vite + TypeScript frontend.
- YouTube download with `yt-dlp`.
- FFmpeg audio extraction.
- `faster-whisper` transcription with word timestamps.
- Four-minute overlapping transcript chunks.
- Ollama highlight selection using strict JSON.
- Deterministic highlight fallback when Ollama is not available.
- Weighted highlight scoring and overlap removal.
- Transcript-boundary timestamp refinement.
- 540x960 vertical previews.
- ASS burned captions: clean, bold, karaoke-style grouping.
- Manual clip start/end/title/caption-preset editing.
- 1080x1920 H.264/AAC export.
- Project JSON/file persistence.
- Intermediate artifact caching.
- One heavy pipeline job at a time.
- NVENC capability test with CPU fallback.

Not yet implemented from the larger roadmap:

- PySceneDetect integration.
- Face tracking / smart reframing.
- Active speaker detection.
- Advanced animated per-word karaoke coloring.
- Silence removal / jump cuts / B-roll.

Those are intentionally later-stage features in the source plan.

---

# 2. Folder structure

```text
reel-maker/
|
+-- backend/
|   +-- main.py                 FastAPI application
|   +-- config.py               Environment/config values
|   +-- api/
|   |   +-- projects.py         Project endpoints
|   |   +-- clips.py            Edit/render/export endpoints
|   +-- models/
|   |   +-- project.py          Pydantic data models
|   +-- services/
|   |   +-- storage.py          FILE HANDLING + JSON persistence
|   |   +-- downloader.py       yt-dlp
|   |   +-- audio.py            FFmpeg audio extraction
|   |   +-- transcription.py    faster-whisper
|   |   +-- highlights.py       Ollama + fallback
|   |   +-- timestamp_refiner.py
|   |   +-- captions.py         ASS creation
|   |   +-- renderer.py         FFmpeg 9:16 rendering
|   |   +-- hardware.py
|   +-- workers/
|       +-- pipeline.py         Runs stages sequentially
|
+-- frontend/
|   +-- src/App.tsx
|
+-- data/projects/              Runtime project files
+-- docs/implementation_plan.md Original supplied plan
+-- doctor.py                   Environment checker
+-- requirements.txt
+-- run_backend.ps1
+-- run_frontend.ps1
```

---

# 3. Windows prerequisites

Install these before running the app.

## Python 3.11

Check:

```powershell
py -3.11 --version
```

If that command fails, install Python 3.11 and enable the installer option that adds Python/launcher support.

## FFmpeg

You need both `ffmpeg` and `ffprobe` available on PATH.

Check:

```powershell
ffmpeg -version
ffprobe -version
```

If Windows says the command is not recognized, install FFmpeg and add its `bin` directory to the PATH environment variable.

## Node.js

Check:

```powershell
node --version
npm --version
```

A current Node LTS release is sufficient.

## Optional: Ollama

The app works without Ollama, but without it highlight selection uses a simple deterministic fallback.

After installing Ollama:

```powershell
ollama pull qwen2.5:1.5b
ollama run qwen2.5:1.5b
```

Press `Ctrl+C` after confirming the model starts. The normal Ollama background service can then answer the backend.

---

# 4. First environment check

Open PowerShell inside the `reel-maker` folder:

```powershell
python doctor.py
```

You want at minimum:

```text
Python       OK
ffmpeg       OK
ffprobe      OK
node         OK
npm          OK
```

`nvidia-smi` and `ollama` are optional.

---

# 5. Run the backend

Open **PowerShell window 1**.

Go to the project directory:

```powershell
cd C:\path\to\reel-maker
```

If PowerShell prevents local scripts from running, you can enable scripts for only the current PowerShell session:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

Then:

```powershell
.\run_backend.ps1
```

The script does four things:

1. Creates `.venv` if it does not exist.
2. Activates the virtual environment.
3. Installs Python dependencies.
4. Runs FastAPI/Uvicorn.

Backend address:

```text
http://127.0.0.1:8000
```

FastAPI interactive API docs:

```text
http://127.0.0.1:8000/docs
```

Health check:

```text
http://127.0.0.1:8000/health
```

---

# 6. Run the frontend

Keep the backend window open.

Open **PowerShell window 2**:

```powershell
cd C:\path\to\reel-maker
Set-ExecutionPolicy -Scope Process Bypass
.\run_frontend.ps1
```

The first run installs Node packages.

Open:

```text
http://127.0.0.1:5173
```

Paste a YouTube URL, choose 3 clips for the first test, and click **Generate Reels**.

---

# 7. Recommended first test on a GTX 960M

Do not begin with a two-hour podcast.

Use a 3–10 minute spoken-English video first.

Recommended configuration:

```text
clip count:      3
minimum:         25 sec
maximum:         60 sec
captions:        enabled
Whisper model:   base
Whisper device:  CPU
video encoder:   auto
```

The first Whisper run downloads its model files, so it will take longer than later runs.

---

# 8. Environment variables

The safe defaults are already in `backend/config.py`.

For temporary PowerShell overrides, set variables before starting the backend.

CPU Whisper:

```powershell
$env:TRANSCRIPTION_MODEL="base"
$env:TRANSCRIPTION_DEVICE="cpu"
$env:TRANSCRIPTION_COMPUTE_TYPE="int8"
```

Try CUDA only after CPU mode works:

```powershell
$env:TRANSCRIPTION_DEVICE="cuda"
$env:TRANSCRIPTION_COMPUTE_TYPE="float16"
```

If the 960M/CUDA runtime fails, return to CPU:

```powershell
$env:TRANSCRIPTION_DEVICE="cpu"
$env:TRANSCRIPTION_COMPUTE_TYPE="int8"
```

Force CPU video encoding:

```powershell
$env:VIDEO_ENCODER="cpu"
```

Force NVENC:

```powershell
$env:VIDEO_ENCODER="nvenc"
```

Normally use:

```powershell
$env:VIDEO_ENCODER="auto"
```

With `auto`, the backend renders a tiny 64x64 test frame with `h264_nvenc`. If the test fails, it selects `libx264` automatically.

---

# 9. File handling — the important concept

The application does **not** keep an entire video project in Python memory.

Each video receives a project ID, for example:

```text
8a12d2f1
```

The backend creates:

```text
data/projects/8a12d2f1/
|
+-- project.json
+-- source.mp4
+-- audio.wav
+-- transcript.json
+-- highlights.json
+-- clips.json
+-- captions/
+-- previews/
+-- exports/
```

That directory is the project's persistent state.

## `project.json`

Tracks general project state:

```json
{
  "id": "8a12d2f1",
  "source_url": "https://youtube.com/...",
  "status": "TRANSCRIBING",
  "progress": 35,
  "message": "Transcribing speech with word timestamps"
}
```

## `source.mp4`

Downloaded source video.

## `audio.wav`

Mono 16 kHz PCM audio generated by FFmpeg for Whisper.

## `transcript.json`

Whisper output:

```json
{
  "language": "en",
  "segments": [
    {
      "start": 12.4,
      "end": 16.8,
      "text": "Most people make this mistake.",
      "words": []
    }
  ]
}
```

## `highlights.json`

Raw candidate highlight decisions.

## `clips.json`

Editable application state for the final candidate clips.

This is important: **the MP4 itself is not your edit state**. `clips.json` contains the timestamps/title/settings, and FFmpeg generates a new preview or export from those settings.

---

# 10. How Python file handling works here

The main file is:

```text
backend/services/storage.py
```

Python's `pathlib.Path` is used instead of manually concatenating strings.

Example:

```python
from pathlib import Path

project_directory = Path("data") / "projects" / "abc123"
transcript_file = project_directory / "transcript.json"
```

On Windows that can resolve to something like:

```text
C:\code\reel-maker\data\projects\abc123\transcript.json
```

On Linux it becomes:

```text
/home/me/reel-maker/data/projects/abc123/transcript.json
```

That is why `Path` is better than hard-coding `/` or `\\`.

## Create a folder

```python
project_directory.mkdir(parents=True, exist_ok=True)
```

Meaning:

- `parents=True`: create missing parent folders too.
- `exist_ok=True`: do not crash if the folder already exists.

## Write ordinary text

```python
file = Path("hello.txt")
file.write_text("hello", encoding="utf-8")
```

## Read ordinary text

```python
text = file.read_text(encoding="utf-8")
```

## Write JSON

Basic example:

```python
import json

with Path("project.json").open("w", encoding="utf-8") as f:
    json.dump({"status": "CREATED"}, f, indent=2)
```

## Read JSON

```python
with Path("project.json").open("r", encoding="utf-8") as f:
    data = json.load(f)

print(data["status"])
```

---

# 11. Why `storage.py` uses atomic JSON writes

A naive write does this:

```text
open project.json
truncate old content
write new content
close file
```

If the app crashes halfway through, `project.json` may become corrupt.

This project instead does:

```text
write project_xxx.tmp
        ↓
flush file
        ↓
os.replace(temp, project.json)
```

The important implementation is `_atomic_write_json()` in `backend/services/storage.py`.

This is a good general pattern for small local state files.

---

# 12. Caching behavior

Before expensive work, the service checks whether the expected output already exists.

Examples:

```text
source.mp4 exists?      -> do not download again
transcript.json exists? -> do not run Whisper again
highlights.json exists? -> do not ask the LLM again
```

Therefore if rendering fails, you can fix rendering and restart processing without throwing away the expensive transcription result.

To force a completely fresh run for one project, delete its entire directory:

```powershell
Remove-Item -Recurse -Force .\data\projects\8a12d2f1
```

Do this only when you intentionally want to remove that project and its generated files.

---

# 13. Follow one request through the code

When you click **Generate Reels**:

### Step A — frontend

`frontend/src/App.tsx`

sends:

```http
POST /projects
```

The backend creates a project folder and `project.json`.

### Step B

Frontend sends:

```http
POST /projects/{id}/process
```

### Step C

`backend/workers/pipeline.py`

runs sequentially:

```text
download
   ↓
extract audio
   ↓
transcribe
   ↓
analyze highlights
   ↓
refine timestamps
   ↓
render preview 1
   ↓
render preview 2
   ↓
render preview 3
```

This is deliberately sequential for older hardware.

### Step D

Frontend polls:

```http
GET /projects/{id}/status
```

and displays the progress bar.

### Step E

When complete:

```http
GET /projects/{id}/clips
```

returns `clips.json` as API JSON.

### Step F

The browser loads the generated MP4 through:

```text
/media/projects/<project_id>/previews/<clip_id>.mp4
```

---

# 14. Manual clip editing

Changing start/end/title/caption style calls:

```http
PATCH /clips/{clip_id}
```

The backend updates `clips.json`.

It does **not** alter `source.mp4`.

The old preview becomes invalid because its timestamps/style no longer match the new edit state.

Click **Render Preview** to generate a fresh 540x960 MP4.

Click **Export 1080x1920** for the final version.

---

# 15. Useful developer commands

Activate the Python environment manually:

```powershell
.\.venv\Scripts\Activate.ps1
```

Start backend manually:

```powershell
python -m uvicorn backend.main:app --reload
```

Install Python dependencies:

```powershell
pip install -r requirements.txt
```

Frontend manually:

```powershell
cd frontend
npm install
npm run dev
```

Check Python syntax for the backend:

```powershell
python -m compileall backend
```

---

# 16. Debugging errors

## `FFmpeg is not installed or not on PATH`

Run:

```powershell
ffmpeg -version
```

Fix your Windows PATH until that works in a brand-new PowerShell window.

## Whisper/CUDA error

Use CPU mode:

```powershell
$env:TRANSCRIPTION_DEVICE="cpu"
$env:TRANSCRIPTION_COMPUTE_TYPE="int8"
.\run_backend.ps1
```

## Ollama connection error

The pipeline will use its fallback highlight selector, so this does not prevent an end-to-end test.

For AI-selected highlights, verify:

```powershell
ollama list
```

and make sure `qwen2.5:1.5b` is available.

## NVENC error

Use:

```powershell
$env:VIDEO_ENCODER="cpu"
```

Then restart the backend.

## YouTube download fails

Update `yt-dlp`:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -U yt-dlp
```

---

# 17. What to learn first in this codebase

Read the files in this order:

```text
1. backend/models/project.py
2. backend/services/storage.py
3. backend/api/projects.py
4. backend/workers/pipeline.py
5. backend/services/downloader.py
6. backend/services/audio.py
7. backend/services/transcription.py
8. backend/services/highlights.py
9. backend/services/renderer.py
10. frontend/src/App.tsx
```

The most important architecture lesson is:

```text
API receives request
      ↓
models validate data
      ↓
services do one specific job
      ↓
pipeline coordinates services
      ↓
storage writes durable state
      ↓
frontend reads API state
```

Do not put download, Whisper, FFmpeg, LLM and file-storage logic directly inside one API endpoint.

---

# 18. Recommended development progression

First prove this works:

```text
URL -> download -> audio -> transcript
```

Then test:

```text
transcript -> highlights
```

Then:

```text
highlight -> preview
```

Then editing and export.

That isolates failures and is far easier to learn than trying to debug every subsystem at once.
