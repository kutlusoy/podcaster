"""Can this machine or container record? Standard library only, runs before any setup."""

import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from . import backends

# Measured peak memory and space for packages plus weights, in GB.
NEEDS = {"torch": {"ram": 12.0, "disk": 8.0}, "cpp": {"ram": 7.5, "disk": 5.0}}
HF = "https://huggingface.co/"
WEIGHTS = {"torch": [HF + "openbmb/VoxCPM2/resolve/main/model.safetensors"],
           "cpp": [HF + "DennisHuang648/VoxCPM2-GGUF/resolve/main/VoxCPM2-Acoustic-F16.gguf",
                   "https://github.com/tc-mb/llama.cpp-omni"]}


def ram_gb():
    limits = []
    try:
        limits.append(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
    except (AttributeError, ValueError, OSError):
        return None
    # Containers are often limited far below what the host has.
    for path in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        try:
            limits.append(int(Path(path).read_text()))
        except (OSError, ValueError):
            pass
    return round(min(limits) / 1e9, 1)


def reachable(url):
    # Repositories are tested the way setup fetches them; some proxies block the web page only.
    if url.startswith("https://github.com/"):
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        try:
            return subprocess.run(["git", "ls-remote", url, "HEAD"], env=env, capture_output=True,
                                  timeout=60).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False
    # One byte through all redirects, so a blocked download host shows up too.
    request = urllib.request.Request(url, headers={"Range": "bytes=0-0", "User-Agent": "podcaster"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            response.read(1)
        return True
    except (OSError, ValueError):
        return False


def packages_reachable():
    with tempfile.TemporaryDirectory() as tmp:
        command = [sys.executable, "-m", "pip", "download", "--no-deps", "-q", "-d", tmp, "soundfile"]
        try:
            return subprocess.run(command, capture_output=True, timeout=120).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False


def problems(runtime, facts):
    need, found = NEEDS[runtime], []
    if facts["ram_gb"] is not None and facts["ram_gb"] < need["ram"]:
        found.append(f"{facts['ram_gb']} GB memory, {need['ram']} needed")
    if facts["disk_gb"] < need["disk"]:
        found.append(f"{facts['disk_gb']} GB free disk, {need['disk']} needed")
    if not facts["ffmpeg"]:
        found.append("ffmpeg is missing")
    if runtime == "torch" and not (3, 10) <= facts["python"] <= (3, 12):
        found.append("Python 3.10 to 3.12 needed")
    if runtime == "cpp" and facts["missing_tools"]:
        found.append("missing tools: " + ", ".join(facts["missing_tools"]))
    found += [f"cannot reach {url}" for url in facts["blocked"].get(runtime, [])]
    if not facts["packages"]:
        found.append("cannot download Python packages")
    return found


def commands(runtime, nvidia, system):
    if runtime == "cpp":
        return ["pip install -r requirements.txt", f"scripts/setup_cpp.sh {'cuda' if nvidia else 'cpu'}"]
    steps = []
    if system == "Linux" and not nvidia:
        steps.append('pip install "torch>=2.5,<2.9" "torchaudio>=2.5,<2.9" '
                     "--index-url https://download.pytorch.org/whl/cpu")
    return steps + ["pip install -r requirements-voice.txt"]


def check():
    report = backends.survey()
    hw = report["hardware"]
    facts = {"ram_gb": ram_gb(), "disk_gb": round(shutil.disk_usage(backends.ROOT).free / 1e9, 1),
             "ffmpeg": report["ffmpeg"], "python": tuple(sys.version_info[:2]),
             "missing_tools": [t for t in ("git", "cmake", "curl", "c++") if not shutil.which(t)]}
    if report["use"]:
        return {"can_record": True, "installed": report["use"], "setup": [], "reasons": {}, "facts": facts}
    facts["blocked"] = {name: [u for u in urls if not reachable(u)] for name, urls in WEIGHTS.items()}
    facts["packages"] = packages_reachable()
    reasons = {name: problems(name, facts) for name in NEEDS}
    fits = next((name for name in NEEDS if not reasons[name]), None)
    setup = commands(fits, hw["nvidia_gpu"], hw["system"]) if fits else []
    return {"can_record": bool(fits), "installed": None, "setup": setup, "reasons": reasons, "facts": facts}
