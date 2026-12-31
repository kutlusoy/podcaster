"""Find out which runtimes this machine can use and pick one."""
import importlib.util
import json
import os
import platform
import shutil
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = Path(".podcaster.json")

# name -> (runtime, device); the order is the preference without a benchmark
CONFIGS = {
    "torch-cuda": ("torch", "cuda"),
    "cpp-metal": ("cpp", "metal"),
    "torch-mps": ("torch", "mps"),
    "cpp-cuda": ("cpp", "cuda"),
    "cpp-vulkan": ("cpp", "vulkan"),
    "torch-cpu": ("torch", "cpu"),
    "cpp-cpu": ("cpp", "cpu"),
}


def hardware():
    mac = platform.system() == "Darwin" and platform.machine() == "arm64"
    return {
        "system": platform.system(),
        "machine": platform.machine(),
        "cpus": os.cpu_count(),
        "apple_gpu": mac,
        "nvidia_gpu": shutil.which("nvidia-smi") is not None,
        "vulkan": any(shutil.which(tool) for tool in ("vulkaninfo", "glslc")),
    }


def cpp_binary(device):
    override = os.getenv("PODCASTER_CPP_BIN")
    if override:
        return Path(override)
    # The CPU path can run from any build.
    builds = [device] if device != "cpu" else ["cpu", "metal", "cuda", "vulkan"]
    for build in builds:
        path = ROOT / "third_party" / f"build-{build}" / "bin" / "voxcpm2-cli"
        if path.exists():
            return path
    return None


def cpp_models():
    folder = Path(os.getenv("PODCASTER_CPP_MODELS", ROOT / "models"))
    base = [folder / f"VoxCPM2-BaseLM-{q}.gguf" for q in ("Q8_0", "F16")]
    base = next((p for p in base if p.exists()), None)
    acoustic = folder / "VoxCPM2-Acoustic-F16.gguf"
    return (base, acoustic) if base and acoustic.exists() else None


def _supported(device, hw):
    return {
        "cpu": True,
        "cuda": hw["nvidia_gpu"],
        "mps": hw["apple_gpu"],
        "metal": hw["apple_gpu"],
        "vulkan": hw["vulkan"],
    }[device]


def survey():
    hw = hardware()
    torch_ready = all(importlib.util.find_spec(m) for m in ("torch", "voxcpm"))
    configs = []
    for name, (runtime, device) in CONFIGS.items():
        if not _supported(device, hw):
            continue
        if runtime == "torch":
            missing = [] if torch_ready else ["pip install -r requirements-voice.txt"]
        else:
            ready = cpp_binary(device) and cpp_models()
            missing = [] if ready else [f"scripts/setup_cpp.sh {device}"]
        configs.append({"name": name, "ready": not missing, "setup": missing})
    try:
        measured = json.loads(RESULTS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        measured = {}
    ready = [c["name"] for c in configs if c["ready"]]
    fastest = sorted((v, k) for k, v in measured.items() if k in ready)
    use = fastest[0][1] if fastest else (ready[0] if ready else None)
    return {
        "hardware": hw,
        "ffmpeg": shutil.which("ffmpeg") is not None,
        "configs": configs,
        "seconds_per_audio_second": measured,
        "use": use,
        "suggest": configs[0]["name"],
    }


def resolve(name):
    report = survey()
    if name == "auto":
        if not report["use"]:
            setup = next(c["setup"][0] for c in report["configs"] if c["name"] == report["suggest"])
            raise RuntimeError(f"no voice runtime installed, run: {setup}")
        return report["use"]
    known = {c["name"]: c for c in report["configs"]}
    if name not in known:
        raise RuntimeError(f"{name} is not supported on this machine")
    if not known[name]["ready"]:
        raise RuntimeError(f"{name} is not installed, run: {known[name]['setup'][0]}")
    return name


def benchmark(create, log=print):
    """Time one sentence with every installed configuration and remember the results."""
    text = "This short sentence is only here to measure how fast this computer can speak."
    results = {}
    for config in (c["name"] for c in survey()["configs"] if c["ready"]):
        try:
            engine = create(config)
            start = time.perf_counter()
            wave = engine.speak(text, "natural conversational tone", 1)
            results[config] = round((time.perf_counter() - start) / (len(wave) / engine.sample_rate), 2)
            log(f"{config}: {results[config]} seconds per second of audio")
        except (OSError, RuntimeError, ValueError) as exc:
            log(f"{config}: failed ({exc})")
    if results:
        RESULTS.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results
