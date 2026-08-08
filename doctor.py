from __future__ import annotations

import shutil
import subprocess
import sys


def version(command: list[str]) -> str:
    try:
        r = subprocess.run(command, capture_output=True, text=True, timeout=10)
        text = (r.stdout or r.stderr).strip().splitlines()
        return text[0] if text else "installed"
    except Exception as exc:
        return f"error: {exc}"


def main() -> int:
    print("Local AI Reel Maker - environment check\n")
    print(f"Python: {sys.version.split()[0]} ({sys.executable})")

    for executable, args in [
        ("ffmpeg", ["ffmpeg", "-version"]),
        ("ffprobe", ["ffprobe", "-version"]),
        ("node", ["node", "--version"]),
        ("npm", ["npm", "--version"]),
        ("nvidia-smi", ["nvidia-smi"]),
        ("ollama", ["ollama", "--version"]),
    ]:
        path = shutil.which(executable)
        if path:
            print(f"{executable:12} OK   {version(args)}")
        else:
            optional = executable in {"nvidia-smi", "ollama"}
            print(f"{executable:12} {'OPTIONAL/MISSING' if optional else 'MISSING'}")

    print("\nRequired: Python, FFmpeg/ffprobe, Node/npm")
    print("Optional: NVIDIA driver tools, Ollama")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
