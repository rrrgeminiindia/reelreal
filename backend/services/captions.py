from __future__ import annotations

from pathlib import Path


def _ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hours}:{minutes:02d}:{secs:05.2f}"


def _escape(text: str) -> str:
    return text.replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}").replace("\n", r"\N")


def generate_ass(transcript: dict, clip_start: float, clip_end: float, output_path: Path, preset: str = "bold") -> Path:
    words = []
    for seg in transcript.get("segments", []):
        for word in seg.get("words", []):
            w_start = float(word["start"])
            w_end = float(word["end"])
            if w_end >= clip_start and w_start <= clip_end:
                words.append({"word": word["word"], "start": w_start, "end": w_end})

    if preset == "clean":
        font_size, max_words, bold = 54, 5, 0
    elif preset == "karaoke":
        font_size, max_words, bold = 70, 3, 1
    else:
        font_size, max_words, bold = 72, 4, 1

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{font_size},&H00FFFFFF,&H0000FFFF,&H00000000,&H64000000,{bold},0,0,0,100,100,0,0,1,6,2,2,60,60,380,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    lines = [header]
    if words:
        for i in range(0, len(words), max_words):
            group = words[i:i + max_words]
            start = max(0.0, group[0]["start"] - clip_start)
            end = min(clip_end - clip_start, group[-1]["end"] - clip_start + 0.08)
            text = " ".join(w["word"] for w in group).strip()
            if preset == "bold":
                text = text.upper()
            lines.append(f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},Default,,0,0,0,,{_escape(text)}\n")
    else:
        # Segment-level fallback if word timestamps were unavailable.
        for seg in transcript.get("segments", []):
            s = float(seg["start"])
            e = float(seg["end"])
            if e < clip_start or s > clip_end:
                continue
            start = max(0.0, s - clip_start)
            end = min(clip_end - clip_start, e - clip_start)
            text = seg["text"].upper() if preset == "bold" else seg["text"]
            lines.append(f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},Default,,0,0,0,,{_escape(text)}\n")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("".join(lines), encoding="utf-8")
    return output_path
