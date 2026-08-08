from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from typing import Iterable

import httpx

from backend.config import OLLAMA_MODEL, OLLAMA_URL


@dataclass
class TranscriptChunk:
    start: float
    end: float
    text: str


def chunk_transcript(transcript: dict, window_seconds: int = 240, overlap_seconds: int = 30) -> list[TranscriptChunk]:
    segments = transcript.get("segments", [])
    if not segments:
        return []

    total_end = max(float(s["end"]) for s in segments)
    chunks: list[TranscriptChunk] = []
    cursor = 0.0
    step = max(1, window_seconds - overlap_seconds)

    while cursor < total_end:
        end = cursor + window_seconds
        selected = [s for s in segments if float(s["end"]) >= cursor and float(s["start"]) <= end]
        if selected:
            lines = [f'[{float(s["start"]):.2f} - {float(s["end"]):.2f}] {s["text"]}' for s in selected]
            chunks.append(TranscriptChunk(cursor, min(end, total_end), "\n".join(lines)))
        cursor += step
    return chunks


class HighlightProvider:
    def __init__(self, model: str = OLLAMA_MODEL, base_url: str = OLLAMA_URL):
        self.model = model
        self.base_url = base_url.rstrip("/")

    def analyze(self, transcript: dict, clip_count: int, min_duration: int, max_duration: int) -> list[dict]:
        chunks = chunk_transcript(transcript)
        candidates: list[dict] = []
        ollama_worked = False

        for chunk in chunks:
            try:
                candidates.extend(self._analyze_chunk(chunk, min_duration, max_duration))
                ollama_worked = True
            except Exception:
                # Local AI is optional for the MVP. A deterministic fallback keeps the pipeline runnable.
                pass

        if not ollama_worked or not candidates:
            candidates = self._heuristic_candidates(transcript, clip_count, min_duration, max_duration)

        cleaned = self._normalize(candidates, min_duration, max_duration)
        deduped = self._deduplicate(cleaned)
        return sorted(deduped, key=lambda c: c.get("overall_score", 0), reverse=True)[:clip_count]

    def _analyze_chunk(self, chunk: TranscriptChunk, min_duration: int, max_duration: int) -> list[dict]:
        prompt = f"""
You select short-form video highlights from timestamped transcripts.
Choose self-contained moments between {min_duration} and {max_duration} seconds.
Return ONLY valid JSON with this exact shape:
{{"clips":[{{"start":125.2,"end":168.4,"hook_score":9,"value_score":8,"emotion_score":7,"standalone_score":9,"payoff_score":8,"clarity_score":8,"title":"Short title","reason":"Why it works"}}]}}
Use timestamps already present in the transcript. Do not invent content.
Transcript:\n{chunk.text}
""".strip()

        response = httpx.post(
            f"{self.base_url}/api/generate",
            json={"model": self.model, "prompt": prompt, "stream": False, "format": "json"},
            timeout=180.0,
        )
        response.raise_for_status()
        payload = response.json()
        raw = payload.get("response", "{}")
        parsed = json.loads(raw)
        return parsed.get("clips", [])

    def _heuristic_candidates(self, transcript: dict, clip_count: int, min_duration: int, max_duration: int) -> list[dict]:
        segments = transcript.get("segments", [])
        if not segments:
            return []

        total_end = float(segments[-1]["end"])
        target = min(max_duration, max(min_duration, 42))
        if total_end <= target:
            starts = [0.0]
        else:
            slots = min(clip_count * 2, max(1, math.floor(total_end / target)))
            spacing = max(target * 0.8, total_end / max(1, slots))
            starts = [i * spacing for i in range(slots)]

        output = []
        hook_words = re.compile(r"\b(why|how|secret|mistake|important|never|best|worst|truth|problem|here's|imagine)\b", re.I)
        for i, start in enumerate(starts):
            end = min(total_end, start + target)
            text = " ".join(s["text"] for s in segments if float(s["end"]) >= start and float(s["start"]) <= end).strip()
            bonus = 1.0 if hook_words.search(text) else 0.0
            score = min(9.0, 6.2 + bonus + min(len(text) / 1200, 1.0))
            output.append({
                "start": start,
                "end": end,
                "hook_score": score,
                "value_score": score,
                "emotion_score": max(5.0, score - 1),
                "standalone_score": score,
                "payoff_score": max(5.0, score - 0.5),
                "clarity_score": 7.0,
                "title": f"Suggested moment {i + 1}",
                "reason": "Deterministic fallback because Ollama was unavailable or returned no usable clips.",
            })
        return output

    def _normalize(self, candidates: Iterable[dict], min_duration: int, max_duration: int) -> list[dict]:
        output = []
        for c in candidates:
            try:
                start = max(0.0, float(c["start"]))
                end = float(c["end"])
            except (KeyError, TypeError, ValueError):
                continue
            duration = end - start
            if duration < min_duration:
                end = start + min_duration
            if end - start > max_duration:
                end = start + max_duration

            hook = float(c.get("hook_score", 0))
            standalone = float(c.get("standalone_score", 0))
            value = float(c.get("value_score", 0))
            emotion = float(c.get("emotion_score", 0))
            payoff = float(c.get("payoff_score", 0))
            clarity = float(c.get("clarity_score", 0))
            overall = hook * .25 + standalone * .20 + value * .20 + emotion * .15 + payoff * .15 + clarity * .05

            output.append({**c, "start": start, "end": end, "overall_score": round(overall, 2)})
        return output

    def _deduplicate(self, candidates: list[dict], threshold: float = 0.60) -> list[dict]:
        kept: list[dict] = []
        for cand in sorted(candidates, key=lambda x: x.get("overall_score", 0), reverse=True):
            overlaps = False
            for existing in kept:
                intersection = max(0.0, min(cand["end"], existing["end"]) - max(cand["start"], existing["start"]))
                smaller = max(0.001, min(cand["end"] - cand["start"], existing["end"] - existing["start"]))
                if intersection / smaller >= threshold:
                    overlaps = True
                    break
            if not overlaps:
                kept.append(cand)
        return kept
