from __future__ import annotations

import platform
import shutil
import subprocess

import psutil


def detect_hardware() -> dict:
    profile = {
        "platform": platform.system().lower(),
        "gpu_name": None,
        "cuda_available": False,
        "gpu_vram_mb": None,
        "system_ram_mb": int(psutil.virtual_memory().total / (1024 * 1024)),
        "recommended_mode": "CPU_ONLY",
    }

    if shutil.which("nvidia-smi"):
        try:
            cmd = [
                "nvidia-smi",
                "--query-gpu=name,memory.total",
                "--format=csv,noheader,nounits",
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            if result.returncode == 0 and result.stdout.strip():
                first = result.stdout.strip().splitlines()[0]
                name, memory = [x.strip() for x in first.rsplit(",", 1)]
                profile["gpu_name"] = name
                profile["gpu_vram_mb"] = int(float(memory))
                profile["cuda_available"] = True
                profile["recommended_mode"] = "CUDA_LOW_VRAM" if profile["gpu_vram_mb"] <= 4096 else "CUDA_FAST"
        except Exception:
            pass

    return profile
