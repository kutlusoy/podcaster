import hashlib
import subprocess
import tempfile
from pathlib import Path

import numpy as np

MODEL_ID = "openbmb/VoxCPM2"

CALIBRATION = {
    "de": "Schön, dass du dabei bist. Heute schauen wir uns gemeinsam an, was wirklich hinter diesem Thema steckt.",
    "en": "It is great to have you with us. Today we are going to look at what is really behind this topic.",
    "tr": "Aramızda olmanız çok güzel. Bugün bu konunun arkasında gerçekte ne olduğuna birlikte bakacağız.",
}


class VoxCPMEngine:
    name = MODEL_ID

    def __init__(self, device=None, steps=10, cfg=2.0):
        try:
            import torch
            from voxcpm import VoxCPM
        except ImportError as exc:
            raise RuntimeError("Voice dependencies missing: pip install -r requirements-voice.txt") from exc
        self.torch = torch
        self.model = VoxCPM.from_pretrained(MODEL_ID, load_denoiser=False, device=device,
                                            optimize=torch.cuda.is_available())
        self.sample_rate = self.model.tts_model.sample_rate
        self.steps = steps
        self.cfg = cfg
        if steps != 10:
            self.name = f"{MODEL_ID}-{steps}"

    def speak(self, text, style, seed, reference=None):
        self.torch.manual_seed(seed)
        args = {"text": f"({style}){text}", "cfg_value": self.cfg, "inference_timesteps": self.steps}
        if reference:
            args["reference_wav_path"] = str(reference)
        return np.asarray(self.model.generate(**args), dtype=np.float32)


class CppEngine:
    """VoxCPM2 in C++ (llama.cpp-omni) with quantized weights. No Python ML stack needed."""

    sample_rate = 48000

    def __init__(self, binary, models, device, steps=10, cfg=2.0):
        self.binary = Path(binary)
        self.base, self.acoustic = models
        self.name = f"cpp-{self.base.stem}-{steps}"
        self.flags = ["--timesteps", str(steps), "--cfg", str(cfg)]
        if device == "cpu":
            self.flags.append("--cpu")

    def speak(self, text, style, seed, reference=None):
        import soundfile as sf

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.wav"
            command = [str(self.binary), "-t", f"({style}){text}", "-o", str(out),
                       "--seed", str(seed), *self.flags]
            if reference:
                command += ["-r", str(reference)]
            done = subprocess.run(command + [str(self.base), str(self.acoustic)], capture_output=True)
            if done.returncode or not out.exists():
                log = done.stderr.decode(errors="replace").strip().splitlines()[-3:]
                raise RuntimeError("voxcpm2-cli failed: " + " | ".join(log))
            wave, rate = sf.read(out, dtype="float32")
        if rate != self.sample_rate:
            raise RuntimeError(f"unexpected sample rate {rate}")
        return wave


def create(config, steps=10, device=None):
    from . import backends

    runtime, target = backends.CONFIGS[config]
    if runtime == "torch":
        return VoxCPMEngine(device or target, steps)
    return CppEngine(backends.cpp_binary(target), backends.cpp_models(), target, steps)


class DummyEngine:
    """Tones instead of speech, to test timing and mixing without a GPU."""

    name = "dummy"
    sample_rate = 48000

    def speak(self, text, style, seed, reference=None):
        pitch = 180 + int(hashlib.sha1(str(reference or style).encode()).hexdigest(), 16) % 200
        t = np.arange(int(self.sample_rate * 0.3 * max(1, len(text.split())))) / self.sample_rate
        return (0.2 * np.sin(2 * np.pi * pitch * t)).astype(np.float32)
