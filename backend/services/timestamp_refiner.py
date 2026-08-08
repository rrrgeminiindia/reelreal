from __future__ import annotations


def refine_clip(candidate: dict, transcript: dict, min_duration: int, max_duration: int) -> dict:
    segments = transcript.get("segments", [])
    if not segments:
        return candidate

    requested_start = float(candidate["start"])
    requested_end = float(candidate["end"])

    starts = [float(s["start"]) for s in segments]
    ends = [float(s["end"]) for s in segments]

    # Prefer a sentence/segment boundary at or just before the proposed start.
    before = [t for t in starts if t <= requested_start]
    start = max(before) if before else min(starts)

    # Prefer a boundary at or just after the proposed end.
    after = [t for t in ends if t >= requested_end]
    end = min(after) if after else max(ends)

    duration = end - start
    if duration < min_duration:
        target = start + min_duration
        after = [t for t in ends if t >= target]
        end = min(after) if after else min(max(ends), target)
    if end - start > max_duration:
        target = start + max_duration
        before_end = [t for t in ends if start < t <= target]
        end = max(before_end) if before_end else target

    refined = dict(candidate)
    refined["start"] = round(start, 3)
    refined["end"] = round(max(start + 1, end), 3)
    return refined


def transcript_text_for_range(transcript: dict, start: float, end: float) -> str:
    return " ".join(
        s["text"]
        for s in transcript.get("segments", [])
        if float(s["end"]) >= start and float(s["start"]) <= end
    ).strip()
