# Local AI Reel Maker — NVIDIA GTX 960M Implementation Plan

## 1. Goal

Build a local-first application that accepts a YouTube URL and automatically:

1. Downloads the video.
2. Extracts audio.
3. Transcribes speech with timestamps.
4. Finds engaging 25–60 second moments using a small local LLM.
5. Cuts the selected clips.
6. Converts them to 9:16 vertical format.
7. Adds animated/burned-in captions.
8. Lets the user preview and adjust clips.
9. Exports final MP4 Reels/Shorts.

The application should run on older hardware such as an NVIDIA GTX 960M, typically with 2–4 GB VRAM, by using CPU fallbacks and processing one expensive task at a time.

---

# 2. Hardware Target

Target baseline:

- NVIDIA GTX 960M
- 2–4 GB VRAM
- 16 GB system RAM recommended
- Intel mobile CPU
- Windows 10/11 or Linux
- SSD recommended

The GTX 960M should be treated as an optional accelerator rather than the main compute device.

Design principle:

> The application must still work if CUDA acceleration is unavailable.

---

# 3. Recommended Technology Stack

## Frontend

- React
- Vite
- TypeScript
- Tailwind CSS optional

## Backend

- Python 3.11
- FastAPI
- Uvicorn
- Pydantic

## Video

- FFmpeg
- ffprobe
- yt-dlp

## Speech-to-text

Primary implementation:

- faster-whisper

Fallback:

- CPU inference

Recommended starting model:

- `base`
- or `small`

Avoid starting with `medium` or `large` on this hardware.

## Highlight selection

- Ollama
- Small quantized local LLM

Recommended development target:

- 1.5B–4B parameter model
- Q4 quantization

Do not assume the full model fits inside GTX 960M VRAM.

## Scene detection

- PySceneDetect

## Face tracking

Start with:

- OpenCV

Optional later:

- MediaPipe

## Captions

- ASS subtitle format
- pysubs2
- FFmpeg subtitle burn-in

## Local persistence

MVP:

- JSON files
- Local project folders

Later:

- SQLite

---

# 4. High-Level Architecture

```text
React UI
   |
   | HTTP + SSE/WebSocket
   v
FastAPI Backend
   |
   +-- Downloader
   |
   +-- Audio Extractor
   |
   +-- Transcriber
   |
   +-- Scene Detector
   |
   +-- Highlight Analyzer
   |
   +-- Clip Processor
   |
   +-- Caption Generator
   |
   +-- Renderer
   |
   +-- Hardware Manager
```

Pipeline:

```text
YouTube URL
    |
    v
yt-dlp
    |
    v
source.mp4
    |
    v
FFmpeg audio extraction
    |
    v
audio.wav
    |
    v
faster-whisper
    |
    v
transcript.json
    |
    v
Local LLM
    |
    v
highlights.json
    |
    v
Timestamp validation
    |
    v
FFmpeg clip cut
    |
    v
9:16 crop
    |
    v
ASS captions
    |
    v
Final MP4
```

---

# 5. Core Design Rule for GTX 960M

Never run several heavy stages at the same time.

Use:

```text
Download
   ↓
Transcribe
   ↓
Release transcription resources
   ↓
Run LLM
   ↓
Release LLM resources if possible
   ↓
Render clip 1
   ↓
Render clip 2
   ↓
Render clip 3
```

Avoid:

```text
Whisper
+
LLM
+
Face detection
+
3 FFmpeg renders
```

all running simultaneously.

Recommended worker concurrency:

```text
AI tasks:      1
Render tasks:  1
Download:      1
```

---

# 6. Project Structure

```text
reel-maker/
|
+-- backend/
|   |
|   +-- main.py
|   +-- config.py
|   |
|   +-- api/
|   |   +-- projects.py
|   |   +-- clips.py
|   |   +-- exports.py
|   |
|   +-- services/
|   |   +-- downloader.py
|   |   +-- audio.py
|   |   +-- transcription.py
|   |   +-- scenes.py
|   |   +-- highlights.py
|   |   +-- timestamp_refiner.py
|   |   +-- crop.py
|   |   +-- captions.py
|   |   +-- renderer.py
|   |   +-- hardware.py
|   |
|   +-- providers/
|   |   +-- transcription/
|   |   |   +-- base.py
|   |   |   +-- faster_whisper_cpu.py
|   |   |   +-- faster_whisper_cuda.py
|   |   |
|   |   +-- llm/
|   |       +-- base.py
|   |       +-- ollama.py
|   |
|   +-- models/
|   |   +-- project.py
|   |   +-- transcript.py
|   |   +-- clip.py
|   |   +-- job.py
|   |
|   +-- workers/
|       +-- pipeline.py
|
+-- frontend/
|
+-- data/
|   +-- projects/
|   +-- cache/
|   +-- exports/
|
+-- logs/
|
+-- requirements.txt
+-- README.md
```

---

# 7. Project Storage Layout

Each imported video receives one project directory.

```text
data/projects/<project_id>/
|
+-- project.json
+-- source.mp4
+-- audio.wav
+-- transcript.json
+-- scenes.json
+-- highlights.json
|
+-- captions/
|
+-- previews/
|
+-- clips/
|
+-- exports/
```

Example:

```text
data/projects/8a12d2/
|
+-- source.mp4
+-- audio.wav
+-- transcript.json
+-- highlights.json
|
+-- exports/
    +-- reel_001.mp4
    +-- reel_002.mp4
    +-- reel_003.mp4
```

---

# 8. Milestone 1 — Backend Foundation

Create a FastAPI backend.

Initial endpoints:

```text
GET  /health
POST /projects
GET  /projects/{id}
GET  /projects/{id}/status
POST /projects/{id}/process
GET  /projects/{id}/clips
```

Project creation request:

```json
{
  "url": "https://youtube.com/watch?v=...",
  "clip_count": 5,
  "min_duration": 25,
  "max_duration": 60
}
```

Initial project state:

```json
{
  "id": "abc123",
  "status": "CREATED",
  "progress": 0
}
```

---

# 9. Milestone 2 — Frontend Foundation

Create a React UI with:

```text
YouTube URL

[________________________________]

Number of clips
[ 5 ]

Clip duration
[ 25 ] to [ 60 ]

Captions
[x]

[ Generate Reels ]
```

Processing screen:

```text
Downloading          ✓
Extracting audio     ✓
Transcribing         37%
Finding highlights   waiting
Rendering            waiting
```

Result screen:

```text
Clip 1
Score: 9.1
[Preview]

Clip 2
Score: 8.7
[Preview]

Clip 3
Score: 8.3
[Preview]
```

---

# 10. Milestone 3 — YouTube Download

Use `yt-dlp`.

Service interface:

```python
class VideoDownloader:
    def download(self, url: str, project_dir: str):
        ...
```

Return normalized metadata:

```json
{
  "title": "Video title",
  "duration": 1820.4,
  "width": 1920,
  "height": 1080,
  "fps": 30,
  "video_path": "source.mp4"
}
```

Responsibilities:

- Validate URL.
- Download media.
- Merge audio/video when required.
- Normalize final filename.
- Store metadata.
- Catch unavailable/private videos.
- Report progress.

Do not repeatedly download the same project video.

---

# 11. Milestone 4 — Audio Extraction

Extract a transcription-friendly WAV file.

Target:

```text
16 kHz
mono
PCM WAV
```

Example:

```bash
ffmpeg -i source.mp4 -vn -ac 1 -ar 16000 audio.wav
```

Service:

```python
def extract_audio(video_path: str, output_path: str) -> str:
    ...
```

Cache the generated audio.

---

# 12. Milestone 5 — Hardware Detection

Create:

```text
backend/services/hardware.py
```

Return a hardware profile:

```json
{
  "platform": "windows",
  "gpu_name": "NVIDIA GeForce GTX 960M",
  "cuda_available": true,
  "gpu_vram_mb": 4096,
  "system_ram_mb": 16384,
  "recommended_mode": "legacy_gpu"
}
```

Profiles:

```text
CUDA_FAST
CUDA_LOW_VRAM
CPU_ONLY
```

For GTX 960M:

```text
CUDA_LOW_VRAM
```

Use hardware detection to choose model size and backend.

Never hard-code GPU usage.

---

# 13. Milestone 6 — Transcription

Create a provider abstraction.

```python
class Transcriber:
    def transcribe(self, audio_path: str):
        raise NotImplementedError
```

Implement:

```text
FasterWhisperCPUTranscriber
FasterWhisperCUDATranscriber
```

Recommended default for GTX 960M:

```text
model: base
compute: CPU or tested CUDA mode
word timestamps: enabled
```

Optional quality mode:

```text
model: small
```

Avoid relying on a large model.

Output:

```json
{
  "language": "en",
  "segments": [
    {
      "start": 12.42,
      "end": 16.84,
      "text": "Most people make this mistake.",
      "words": [
        {
          "word": "Most",
          "start": 12.42,
          "end": 12.71
        }
      ]
    }
  ]
}
```

Save:

```text
transcript.json
```

---

# 14. Transcription Configuration

Development configuration:

```yaml
transcription:
  model: base
  device: auto
  word_timestamps: true
  vad_filter: true
```

Provide modes:

```text
FAST
base

BALANCED
small

QUALITY
small + stricter decoding
```

Do not expose unsupported presets simply because newer machines can run them.

---

# 15. Milestone 7 — Transcript Chunking

Do not send an entire long transcript to the LLM.

Create overlapping windows.

Example:

```text
Chunk 1
00:00 → 04:00

Chunk 2
03:30 → 07:30

Chunk 3
07:00 → 11:00
```

Recommended:

```text
window size: 4 minutes
overlap: 30 seconds
```

Chunk representation:

```text
[125.20 - 127.50]
Here is the thing nobody tells you.

[127.50 - 132.10]
Most people focus on the wrong problem.
```

---

# 16. Milestone 8 — Local LLM Highlight Selection

Create:

```python
class HighlightProvider:
    def analyze(self, transcript_chunk):
        ...
```

Use Ollama initially.

Recommended target:

```text
1.5B–4B
Q4 quantized
```

Treat GPU use as optional.

The app should work even if Ollama places most layers in system RAM.

Request strict JSON.

Example response:

```json
{
  "clips": [
    {
      "start": 125.2,
      "end": 168.4,
      "hook_score": 9,
      "value_score": 8,
      "emotion_score": 7,
      "standalone_score": 9,
      "payoff_score": 8,
      "overall_score": 8.6,
      "title": "The mistake most beginners make",
      "reason": "Strong hook and self-contained explanation"
    }
  ]
}
```

---

# 17. Highlight Scoring

Recommended weighted score:

```text
Hook              25%
Standalone value  20%
Useful insight    20%
Emotion           15%
Payoff            15%
Clarity            5%
```

Formula:

```text
score =
  hook * 0.25
+ standalone * 0.20
+ value * 0.20
+ emotion * 0.15
+ payoff * 0.15
+ clarity * 0.05
```

Important:

A clip should make sense without requiring viewers to watch the previous five minutes.

---

# 18. Milestone 9 — Timestamp Refinement

Do not use LLM timestamps directly as final edit boundaries.

Example AI output:

```text
128.3 → 171.8
```

Use transcript boundaries to refine:

```text
nearest full sentence start:
127.74

nearest full sentence end:
172.31
```

Final:

```text
127.74 → 172.31
```

Validation:

- Minimum clip duration.
- Maximum clip duration.
- Complete sentence at start.
- Complete sentence at end.
- Audio exists.
- Not mostly silence.
- No major duplicate overlap.

---

# 19. Duplicate Removal

Candidates may overlap.

Example:

```text
01:10 → 01:50
01:14 → 01:55
01:17 → 01:49
```

Compute intersection-over-union or overlap ratio.

If overlap is above a threshold such as 60%, keep only the highest-scoring clip.

---

# 20. Milestone 10 — Scene Detection

Use PySceneDetect.

Store:

```json
[
  {
    "start": 0.0,
    "end": 7.42
  },
  {
    "start": 7.42,
    "end": 16.91
  }
]
```

Scene detection is used to:

- Avoid cuts immediately before/after hard visual changes.
- Detect topic or camera changes.
- Improve crop decisions later.

This can initially run on CPU.

---

# 21. Milestone 11 — Clip Cutting

Cut selected ranges with FFmpeg.

Function:

```python
def cut_clip(
    source_path: str,
    start: float,
    end: float,
    output_path: str
):
    ...
```

For accurate cuts, re-encode when necessary rather than assuming keyframes occur exactly at the requested timestamp.

---

# 22. Milestone 12 — First 9:16 Renderer

Do not build face tracking first.

Start with a deterministic center crop.

Target output:

```text
1080 x 1920
9:16
MP4
H.264
AAC
```

Pipeline:

```text
source clip
    ↓
scale
    ↓
center crop
    ↓
1080x1920
```

For previews:

```text
540x960
```

For final exports:

```text
1080x1920
```

---

# 23. Encoding Strategy

Create an encoder abstraction.

```python
class VideoEncoder:
    def render(self, edit_spec):
        ...
```

Implement:

```text
CPUH264Encoder
NVENCEncoder
```

Hardware manager chooses which one works.

Do not assume NVENC support works correctly simply because CUDA is available.

At startup, run a tiny FFmpeg capability test.

Pseudo logic:

```python
if ffmpeg_nvenc_test_passes():
    encoder = NVENCEncoder()
else:
    encoder = CPUH264Encoder()
```

For an older laptop, CPU H.264 is a valid fallback.

---

# 24. Milestone 13 — Caption Generation

Use Whisper word timestamps.

Create subtitle groups such as:

```text
MOST PEOPLE

MAKE THIS

ONE MISTAKE
```

Recommended:

```text
2–5 words per group
```

Use `.ass`, not plain `.srt`, for final captions.

ASS allows:

- Positioning.
- Font styling.
- Outline.
- Shadow.
- Current-word emphasis.
- Simple animation.

---

# 25. Caption Presets

Start with three presets.

## Clean

```text
normal case
3–5 words
medium size
```

## Bold

```text
uppercase
2–4 words
large outline
```

## Karaoke

```text
2–4 words
current spoken word highlighted
```

Store preset settings in JSON.

Example:

```json
{
  "name": "Bold",
  "font_size": 88,
  "max_words": 4,
  "uppercase": true,
  "outline": 6,
  "position_y": 0.68
}
```

---

# 26. Milestone 14 — Preview Screen

After AI processing, show candidate clips before final export.

```text
Generated Clips

Clip 1
Score: 9.1

[ Video Preview ]

Title:
The mistake most beginners make

Start: 02:07.74
End:   02:52.31

[Change Start]
[Change End]
[Caption Style]
[Render Preview]
[Export]
```

The user should be able to adjust AI decisions.

---

# 27. Edit Specification

Do not repeatedly destroy/rebuild application state around rendered files.

Store an edit specification.

Example:

```json
{
  "source": "source.mp4",
  "start": 127.74,
  "end": 172.31,
  "crop": {
    "mode": "center"
  },
  "captions": {
    "enabled": true,
    "preset": "bold"
  },
  "effects": []
}
```

Later:

```json
{
  "crop": {
    "mode": "face_tracking"
  }
}
```

The renderer consumes this JSON and produces the video.

---

# 28. Milestone 15 — Smart Crop

Only implement after the MVP works.

Pipeline:

```text
video frame
   ↓
face/person detection
   ↓
subject center
   ↓
crop center
   ↓
temporal smoothing
   ↓
crop keyframes
   ↓
FFmpeg render
```

Do not analyze every frame.

For 30 FPS footage, sample approximately:

```text
every 5–10 frames
```

Then interpolate between detections.

---

# 29. Crop Smoothing

Raw detections move too much.

Use an exponential moving average.

```python
smoothed_x = alpha * detected_x + (1 - alpha) * previous_x
```

Suggested starting value:

```text
alpha = 0.10
```

Example:

```text
detected:
420
470
405
480

smoothed:
420
425
423
429
```

This creates a smoother virtual camera.

---

# 30. Multi-Person Crop Rules

Start with simple rules.

```text
0 faces
→ center crop

1 face
→ follow face

2 nearby faces
→ frame both

2 distant faces
→ center between them

3+ faces
→ group center
```

Do not implement active-speaker recognition until the rest of the product is stable.

---

# 31. Job State Machine

Use explicit job states.

```text
CREATED
DOWNLOADING
EXTRACTING_AUDIO
TRANSCRIBING
DETECTING_SCENES
ANALYZING
REFINING_CLIPS
RENDERING_PREVIEWS
COMPLETE
FAILED
```

Progress payload:

```json
{
  "stage": "TRANSCRIBING",
  "progress": 42,
  "message": "Transcribing audio"
}
```

Frontend can receive updates using:

- Server-Sent Events
- or WebSocket

SSE is enough for a simple MVP.

---

# 32. Cache Strategy

Cache every expensive intermediate artifact.

```text
source.mp4
audio.wav
transcript.json
scenes.json
highlights.json
face_tracking.json
captions.ass
preview.mp4
```

Never restart from download if only the final render failed.

Pipeline restart example:

```text
Download             cached
Audio                cached
Transcript           cached
Highlights           cached
Preview              failed
                     ↓
restart here only
```

---

# 33. Memory Strategy

For a 16 GB RAM + GTX 960M system:

## During transcription

Run:

```text
Whisper
+
backend
+
frontend
```

Avoid loading the LLM if not required.

## During LLM analysis

Run:

```text
Ollama
+
backend
```

Transcription model should be unloaded if possible.

## During rendering

Run:

```text
FFmpeg
+
backend
```

No reason to actively run Whisper.

---

# 34. Low-VRAM Rules

Treat the GTX 960M as a low-VRAM GPU.

Rules:

1. Never require the entire LLM to fit in VRAM.
2. Never run several CUDA-heavy models concurrently.
3. Prefer small transcription models.
4. Use CPU fallbacks.
5. Limit render concurrency to one.
6. Use low-resolution previews.
7. Avoid keeping large decoded video frames in Python memory.
8. Stream/process frames where possible.
9. Cache to disk.
10. Monitor memory before starting expensive jobs.

---

# 35. Error Handling

Handle these explicitly:

```text
Invalid YouTube URL
Video unavailable
Private video
Download failure
FFmpeg missing
ffprobe missing
CUDA unavailable
Unsupported CUDA runtime
GPU out of memory
Ollama unavailable
Model missing
Transcription failure
Disk full
Render failure
Subtitle render failure
```

User-facing example:

```text
CUDA acceleration is unavailable.

The app will continue using CPU mode.

[Continue]
```

Better than:

```text
CUDA_ERROR_UNKNOWN
```

---

# 36. Configuration File

Example:

```yaml
app:
  data_dir: "./data"

processing:
  concurrent_ai_jobs: 1
  concurrent_render_jobs: 1

transcription:
  provider: "faster-whisper"
  model: "base"
  device: "auto"
  word_timestamps: true

llm:
  provider: "ollama"
  model: "small-local-model"
  max_chunk_minutes: 4
  overlap_seconds: 30

video:
  preview_width: 540
  preview_height: 960
  export_width: 1080
  export_height: 1920
  encoder: "auto"

clips:
  count: 5
  min_duration: 25
  max_duration: 60
```

---

# 37. API Design

## Create project

```text
POST /projects
```

Request:

```json
{
  "url": "https://youtube.com/watch?v=...",
  "clip_count": 5,
  "min_duration": 25,
  "max_duration": 60
}
```

## Start processing

```text
POST /projects/{id}/process
```

## Project state

```text
GET /projects/{id}
```

## Status

```text
GET /projects/{id}/status
```

## Candidate clips

```text
GET /projects/{id}/clips
```

## Update clip

```text
PATCH /clips/{clip_id}
```

## Render clip

```text
POST /clips/{clip_id}/render
```

## Export

```text
POST /clips/{clip_id}/export
```

---

# 38. Core Data Models

## Project

```python
class Project:
    id: str
    source_url: str
    title: str | None
    source_path: str | None
    status: str
    progress: int
```

## Clip

```python
class Clip:
    id: str
    project_id: str

    start: float
    end: float

    title: str
    transcript: str

    hook_score: float
    value_score: float
    engagement_score: float

    crop_mode: str
    caption_preset: str

    preview_path: str | None
    export_path: str | None
```

---

# 39. Pipeline Orchestrator

Keep orchestration simple.

```python
async def process_project(project):

    video = await downloader.download(project.url)

    audio = await audio_service.extract(video)

    transcript = await transcriber.transcribe(audio)

    save_transcript(transcript)

    scenes = await scene_detector.detect(video)

    candidates = await highlight_provider.analyze(
        transcript=transcript,
        scenes=scenes
    )

    clips = refine_and_rank(
        candidates,
        transcript,
        scenes
    )

    save_clips(clips)

    for clip in clips:
        await renderer.render_preview(clip)

    return clips
```

Do not place all logic inside this function.

Each stage must be independently testable.

---

# 40. MVP Scope

The MVP should support:

```text
✓ YouTube URL
✓ Download
✓ Audio extraction
✓ Local transcription
✓ Word timestamps
✓ Local AI highlight detection
✓ 3–5 candidate clips
✓ Timestamp cleanup
✓ Basic 9:16 center crop
✓ Burned captions
✓ Preview
✓ Start/end adjustment
✓ MP4 export
```

Do not include yet:

```text
× B-roll generation
× automatic music
× social media upload
× advanced transitions
× active-speaker detection
× full timeline editor
× cloud accounts
× team collaboration
```

---

# 41. MVP Acceptance Test

The MVP is complete when:

Input:

```text
1 YouTube URL
```

Processing:

```text
Download            ✓
Transcribe          ✓
Find highlights     ✓
Cut clips           ✓
Vertical crop       ✓
Captions            ✓
Render              ✓
```

Output:

```text
3–5 MP4 clips
25–60 seconds
9:16
1080x1920
burned captions
H.264 video
AAC audio
```

User actions:

```text
Preview
Change start
Change end
Change caption preset
Re-render
Export
```

---

# 42. Recommended Development Order

Follow this order.

```text
1. FastAPI setup
        ↓
2. React setup
        ↓
3. Project creation
        ↓
4. yt-dlp download
        ↓
5. FFmpeg audio extraction
        ↓
6. Hardware detection
        ↓
7. faster-whisper transcription
        ↓
8. Transcript viewer
        ↓
9. Ollama integration
        ↓
10. Highlight JSON
        ↓
11. Timestamp refinement
        ↓
12. FFmpeg clip cutting
        ↓
13. Basic 9:16 center crop
        ↓
14. Caption generation
        ↓
15. Preview rendering
        ↓
16. Manual start/end editing
        ↓
17. Final export
```

At this point:

```text
========== MVP COMPLETE ==========
```

Then continue:

```text
18. Scene detection
        ↓
19. Face detection
        ↓
20. Smart reframing
        ↓
21. Animated word captions
        ↓
22. Silence removal
        ↓
23. Automatic punch-ins
        ↓
24. Jump cuts
        ↓
25. B-roll system
```

---

# 43. Recommended Initial Settings for GTX 960M

```text
Transcription model:
base

Optional quality model:
small

LLM:
1.5B–4B quantized

Preview:
540x960

Final:
1080x1920

AI concurrency:
1

Render concurrency:
1

Clip count:
3–5

Clip duration:
25–60 seconds

Scene detection:
CPU

Face analysis:
CPU initially

Video encoder:
auto-detect NVENC
fallback to CPU H.264
```

---

# 44. Portability Architecture

Do not design only for the GTX 960M.

Create interchangeable backends.

## Transcription

```text
Transcriber
|
+-- FasterWhisperCPU
+-- FasterWhisperCUDA
+-- future MLXWhisper
```

## LLM

```text
LLMProvider
|
+-- Ollama
+-- future llama.cpp
+-- future cloud provider
```

## Video encoding

```text
VideoEncoder
|
+-- CPUH264
+-- NVENC
+-- future VideoToolbox
```

This allows the same project to later run on:

```text
GTX 960M
RTX laptops
desktop NVIDIA GPUs
CPU-only PCs
Apple Silicon Macs
```

---

# 45. Important Engineering Principle

The LLM should decide **what should be edited**.

Deterministic software should perform the actual edit.

Correct:

```text
LLM
  ↓
JSON edit decisions
  ↓
Python validation
  ↓
FFmpeg
```

Avoid:

```text
LLM
  ↓
arbitrary shell command
```

Example edit plan:

```json
{
  "start": 127.74,
  "end": 172.31,
  "title": "The mistake beginners make",
  "crop": "center",
  "caption_preset": "bold"
}
```

Python validates it.

FFmpeg executes it.

This architecture is safer, easier to debug, and much more predictable.

---

# 46. Suggested First Sprint

Build only this:

```text
URL
 ↓
download
 ↓
audio
 ↓
transcription
 ↓
display timestamped transcript
```

Do not begin AI highlight selection until this works reliably.

First sprint acceptance criteria:

```text
Paste URL
     ↓
video downloads
     ↓
audio extracts
     ↓
transcription completes
     ↓
browser displays transcript
with timestamps
```

Once that is stable, start highlight detection.

---

# 47. Suggested Second Sprint

Implement:

```text
transcript
   ↓
chunking
   ↓
Ollama
   ↓
structured candidates
   ↓
ranking
   ↓
timestamp refinement
```

Display:

```text
Suggested Clip 1
02:07 → 02:51
Score 9.1

Suggested Clip 2
08:20 → 09:02
Score 8.7
```

No rendering required yet.

---

# 48. Suggested Third Sprint

Implement:

```text
candidate clip
     ↓
FFmpeg cut
     ↓
center 9:16 crop
     ↓
ASS captions
     ↓
540x960 preview
```

Once this works, the application has an end-to-end usable workflow.

---

# 49. Suggested Fourth Sprint

Add:

```text
manual timestamps
caption presets
re-render
1080x1920 export
cache cleanup
error recovery
```

This is a good V1 release boundary.

---

# 50. Final Target

The finished local workflow should feel like:

```text
Paste YouTube URL

        ↓

Generate

        ↓

AI Reel Maker

Downloading...
Transcribing...
Analyzing...
Rendering...

        ↓

5 Suggested Reels

        ↓

Preview / Edit

        ↓

Export
```

The GTX 960M does not need to be fast enough to run every AI workload entirely on the GPU.

The application succeeds if it:

- uses the GPU when useful,
- falls back to CPU safely,
- uses small models,
- performs expensive stages sequentially,
- caches completed work,
- renders lightweight previews,
- and remains usable on 16 GB system RAM.
