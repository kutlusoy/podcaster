import re
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf


def voiced_share(wave, rate):
    """Share of audible frames with a pitch; close to 0 for real whispering."""
    wave, rate = wave[::3], rate // 3
    size, frames = int(rate * 0.04), []
    for i in range(0, len(wave) - size, size):
        frame = wave[i:i + size] - wave[i:i + size].mean()
        if np.sqrt(np.mean(frame ** 2)) < 0.01:
            continue
        corr = np.correlate(frame, frame, "full")[size - 1:]
        frames.append(corr[rate // 400:rate // 70].max() / corr[0] > 0.45)
    return float(np.mean(frames)) if frames else 0.0


# Band centres in Hz and the level of each band relative to the whole voice, in dB.
CENTRES = [75, 150, 300, 600, 1200, 2300, 4000, 6500, 10000, 14000]
MICS = {
    "radio": {"strength": 0.8, "noise": 10, "target": [-10, -6, -6, -7, -12, -15, -21, -22, -29, -44]},
    "studio": {"strength": 0.6, "noise": 8, "target": [-14, -8, -6, -7, -10, -12, -17, -19, -26, -40]},
    "natural": None,
}


def band_levels(wave, rate, size=4096):
    frames = [wave[i:i + size] for i in range(0, len(wave) - size, size // 2)]
    frames = [f for f in frames if np.sqrt(np.mean(f ** 2)) > 0.02]
    if not frames:
        return None
    power = np.mean(np.abs(np.fft.rfft(np.array(frames) * np.hanning(size))) ** 2, axis=0)
    freq = np.fft.rfftfreq(size, 1 / rate)
    edges = [50] + [np.sqrt(a * b) for a, b in zip(CENTRES, CENTRES[1:])] + [min(17000, rate / 2)]
    bands = np.array([power[(freq >= lo) & (freq < hi)].sum() for lo, hi in zip(edges, edges[1:])])
    return 10 * np.log10(bands / bands.sum() + 1e-12)


def correction(wave, rate, mic):
    """EQ curve in dB that moves one voice towards the microphone's target tone."""
    preset, levels = MICS[mic], None
    if preset:
        levels = band_levels(wave, rate)
    if levels is None:
        return None
    gains = np.clip((np.array(preset["target"]) - levels) * preset["strength"], -12, 5)
    gains[0] = min(gains[0], 0)  # boosting below the voice only adds rumble
    return gains


def equalize(wave, rate, gains):
    size = len(wave) + rate // 10
    freq = np.fft.rfftfreq(size, 1 / rate)
    curve = np.interp(np.log(np.maximum(freq, 20)), np.log(CENTRES), gains)
    out = np.fft.irfft(np.fft.rfft(wave, size) * 10 ** (curve / 20), size)[:len(wave)]
    return out.astype(np.float32)


def fade(wave, rate, seconds=0.012):
    n = min(int(rate * seconds), len(wave) // 2)
    if n:
        ramp = np.linspace(0, 1, n, dtype=np.float32)
        wave = wave.copy()
        wave[:n] *= ramp
        wave[-n:] *= ramp[::-1]
    return wave


def gain(waves, target=0.1):
    """One gain per speaker: voices match, quiet and loud moments stay apart."""
    active = np.concatenate([w[np.abs(w) > 0.01] for w in waves])
    if not len(active):
        return 1.0
    return min(target / np.sqrt(np.mean(active ** 2)), 4.0)


def assemble(clips, rate, mic="natural"):
    """clips: (wave, gap_seconds, speaker); a negative gap overlaps the previous turn."""
    voices = {who: np.concatenate([w for w, _, s in clips if s == who]) for who in {c[2] for c in clips}}
    curves = {who: correction(wave, rate, mic) for who, wave in voices.items()}
    if any(curve is not None for curve in curves.values()):
        clips = [(w if curves[s] is None else equalize(w, rate, curves[s]), g, s) for w, g, s in clips]
    gains = {who: gain([w for w, _, s in clips if s == who]) for who in voices}
    placed, end = [], 0
    for i, (wave, gap, who) in enumerate(clips):
        start = max(0, end + int(gap * rate)) if i else 0
        placed.append((start, fade(wave * gains[who], rate)))
        end = max(end, start + len(wave))
    mix = np.zeros(end, dtype=np.float32)
    for start, wave in placed:
        mix[start:start + len(wave)] += wave
    return mix


def loudness(path):
    report = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    ).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", report)[-1])


def export(wave, rate, path, mic="natural"):
    path = Path(path)
    if path.suffix not in (".wav", ".mp3"):
        raise ValueError("output must end in .wav or .mp3")
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = path.with_name(path.stem + ".raw.wav")
    sf.write(raw, wave, rate, subtype="FLOAT")
    try:
        # Static gain plus a peak limiter keeps the dynamic range of the voices.
        boost = min(-16 - loudness(raw), 24)
        preset = MICS[mic]
        clean = ["highpass=f=45", f"afftdn=nr={preset['noise']}:nf=-55"] if preset else []
        codec = ["-b:a", "192k"] if path.suffix == ".mp3" else ["-c:a", "pcm_s24le"]
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw),
             "-af", ",".join(clean + [f"volume={boost:.2f}dB", "alimiter=limit=0.84:level=false"]),
             "-ar", str(rate), *codec, str(path)],
            check=True,
        )
    finally:
        raw.unlink()
