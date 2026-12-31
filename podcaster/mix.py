import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf


def fade(wave, rate, seconds=0.012):
    n = min(int(rate * seconds), len(wave) // 2)
    if n:
        ramp = np.linspace(0, 1, n, dtype=np.float32)
        wave = wave.copy()
        wave[:n] *= ramp
        wave[-n:] *= ramp[::-1]
    return wave


def level(wave, target=0.1):
    """Match speech loudness between voices, ignoring silence."""
    active = wave[np.abs(wave) > 0.01]
    if not len(active):
        return wave
    return wave * min(target / np.sqrt(np.mean(active ** 2)), 4.0)


def assemble(clips, rate):
    """clips: (wave, gap_seconds) pairs; a negative gap overlaps the previous turn."""
    placed, end = [], 0
    for i, (wave, gap) in enumerate(clips):
        start = max(0, end + int(gap * rate)) if i else 0
        placed.append((start, fade(level(wave), rate)))
        end = max(end, start + len(wave))
    mix = np.zeros(end, dtype=np.float32)
    for start, wave in placed:
        mix[start:start + len(wave)] += wave
    return mix


def export(wave, rate, path):
    path = Path(path)
    if path.suffix not in (".wav", ".mp3"):
        raise ValueError("output must end in .wav or .mp3")
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = path.with_name(path.stem + ".raw.wav")
    sf.write(raw, wave, rate, subtype="FLOAT")
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw),
             "-af", "highpass=f=60,acompressor=threshold=-18dB:ratio=2,loudnorm=I=-16:TP=-1.5:LRA=11",
             "-ar", str(rate), str(path)],
            check=True,
        )
    finally:
        raw.unlink()
