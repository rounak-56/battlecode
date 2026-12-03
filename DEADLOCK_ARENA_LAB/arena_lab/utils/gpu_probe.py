"""Environment probe: CPU topology plus optional GPU/CUDA detection.

Standard library only. Nothing here installs or imports PyTorch/TensorFlow, and the
verdict is based on what the simulator actually does with its time: engine.py and
runner.py are pure-Python scalar work (random, collections, threading, subprocess), so
there is no array operation for a GPU to take. The probe reports that plainly instead of
pretending --gpu helped.
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path

from utils.perf import cgroup_cpu_quota, visible_cpus

_ARRAY_LIBS = ("numpy", "cupy", "torch", "tensorflow")


def _run(cmd, timeout=6):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return 127, "", f"{type(exc).__name__}: {exc}"


def nvidia_smi():
    """GPU name/memory pairs, or None when nvidia-smi is absent/unusable."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    rc, out, err = _run([exe, "--query-gpu=name,memory.total,memory.used,driver_version",
                         "--format=csv,noheader,nounits"])
    if rc != 0 or not out:
        return {"error": (err or out or "nvidia-smi returned nothing")[:200]}
    gpus = []
    for line in out.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 3:
            gpus.append({"name": parts[0], "memory_total_mib": parts[1],
                         "memory_used_mib": parts[2], "driver_version": parts[3] if len(parts) > 3 else "unknown"})
    return {"gpus": gpus, "binary": exe}


def nvidia_present():
    """Fallback for runtimes without nvidia-smi on PATH but with a mounted device."""
    return (Path("/proc/driver/nvidia/version").exists()
            or Path("/dev/nvidia0").exists()
            or os.environ.get("COLAB_GPU") == "1")


def cuda_toolkit():
    root = os.environ.get("CUDA_HOME") or os.environ.get("CUDA_PATH")
    if not root:
        for cand in sorted(Path("/usr/local").glob("cuda*"), reverse=True):
            if (cand / "bin" / "nvcc").exists():
                root = str(cand)
                break
    if not root:
        return None
    rc, out, _ = _run([str(Path(root) / "bin" / "nvcc"), "--version"])
    return {"home": root, "version": out.splitlines()[-1].strip()} if rc == 0 and out else {"home": root}


def array_library_status():
    """Which array libs are importable. Reported for context only; the engine uses none."""
    status = {}
    for name in _ARRAY_LIBS:
        try:
            __import__(name)
            status[name] = "importable"
        except ImportError:
            status[name] = "not installed"
    return status


def cpu_info():
    model = platform.processor() or ""
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.lower().startswith("model name"):
                model = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    quota = cgroup_cpu_quota()
    try:
        load1 = round(os.getloadavg()[0], 2)
    except OSError:
        load1 = None
    return {"model": model or "unknown", "logical_cpus_reported": os.cpu_count(),
            "usable_cpus": visible_cpus(), "cgroup_cpu_quota": quota, "load_1m": load1,
            "python": platform.python_version()}


def probe() -> dict:
    """Full environment report, including the explicit GPU verdict."""
    gpu = nvidia_smi()
    detected = bool(gpu and gpu.get("gpus")) or nvidia_present()
    cuda = cuda_toolkit()
    cpu = cpu_info()
    verdict = (
        "This simulator is CPU-bound. engine.py/runner.py are pure-Python scalar work "
        "(random, collections, threading, subprocess pipes); there is no array or tensor "
        "op to offload, so an attached GPU would idle while matches run on CPU cores. "
        "Throughput scales with usable CPU count and worker width, not with a GPU."
    )
    return {
        "cpu": cpu,
        "gpu": {"detected": detected, "nvidia_smi": gpu, "cuda_toolkit": cuda,
                "note": "GPU detected but unused by the simulator" if detected else "no GPU present"},
        "array_libraries": array_library_status(),
        "gpu_acceleration": "not applicable",
        "verdict": verdict,
        "recommended_workers": max(1, cpu["usable_cpus"]),
        "runtime": {"colab_gpu_env": os.environ.get("COLAB_GPU"),
                    "colab_tpu_env": os.environ.get("COLAB_TPU_ADDR"),
                    "in_colab": bool(os.environ.get("COLAB_RUNTIME_VERSION") or Path("/content").exists()),
                    "platform": platform.platform()},
    }


def format_report(data: dict) -> str:
    lines = []
    c = data["cpu"]
    lines.append(f"CPU        : {c['model']}")
    lines.append(f"           : reported {c['logical_cpus_reported']}, usable {c['usable_cpus']}"
                 f" (cgroup quota: {c['cgroup_cpu_quota'] or 'none'}), load1 {c['load_1m']}")
    g = data["gpu"]
    if g["detected"] and g["nvidia_smi"] and g["nvidia_smi"].get("gpus"):
        for one in g["nvidia_smi"]["gpus"]:
            lines.append(f"GPU        : {one['name']}  {one['memory_total_mib']} MiB total / "
                         f"{one['memory_used_mib']} MiB used  driver {one['driver_version']}")
    elif g["detected"]:
        lines.append("GPU        : present (device visible, nvidia-smi query unavailable)")
    else:
        lines.append("GPU        : none detected (CPU-only runtime)")
    lines.append(f"CUDA       : {data['gpu']['cuda_toolkit'] or 'not found'}")
    lines.append(f"Array libs : {', '.join(f'{k}={v}' for k, v in data['array_libraries'].items())}")
    lines.append(f"GPU useful?: {data['gpu_acceleration']} -- {data['verdict']}")
    lines.append(f"Workers    : recommended {data['recommended_workers']}")
    if data["runtime"]["in_colab"]:
        lines.append("Runtime    : Google Colab detected (/content)")
    return "\n".join(lines)


if __name__ == "__main__":
    import json
    d = probe()
    print(format_report(d))
    print("\n--- raw json ---")
    print(json.dumps(d, indent=1, default=str))
