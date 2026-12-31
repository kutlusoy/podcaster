import re
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf


def pitch_track(wave, rate, hop=0.01):
    """Pitch in Hz per frame, 0 where there is no voice."""
    wave, rate = wave[::3], rate // 3
    size, step, track = int(rate * 0.04), int(rate * hop), []
    for i in range(0, len(wave) - size, step):
        frame = wave[i:i + size] - wave[i:i + size].mean()
        pitch = 0.0
        if np.sqrt(np.mean(frame ** 2)) >= 0.01:
            corr = np.correlate(frame, frame, "full")[size - 1:]
            low, high = rate // 330, rate // 65
            lag = low + int(corr[low:high].argmax())
            if corr[lag] / corr[0] > 0.5:
                pitch = rate / lag
        track.append(pitch)
    return np.array(track)


def end_slope(wave, rate):
    """Semitones the voice moves at the very end: positive rises like a question."""
    voiced = pitch_track(wave, rate)
    voiced = voiced[voiced > 0][-45:]
    if len(voiced) < 30:
        return 0.0
    return float(12 * np.log2(np.median(voiced[-12:]) / np.median(voiced[:-12])))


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


def noise_floor(wave, rate):
    """Level of the quietest moments relative to speech, in dB. Lower is cleaner."""
    size = rate // 50
    frames = wave[:len(wave) // size * size].reshape(-1, size)
    level = 20 * np.log10(np.sqrt(np.mean(frames ** 2, axis=1)) + 1e-9)
    return float(np.percentile(level, 8) - np.percentile(level, 90))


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


def assemble(clips, rate):
    """clips: (wave, gap_seconds, speaker); a negative gap overlaps the previous turn."""
    gains = {who: gain([w for w, _, s in clips if s == who]) for who in {c[2] for c in clips}}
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


def export(wave, rate, path):
    path = Path(path)
    if path.suffix not in (".wav", ".mp3"):
        raise ValueError("output must end in .wav or .mp3")
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = path.with_name(path.stem + ".raw.wav")
    sf.write(raw, wave, rate, subtype="FLOAT")
    try:
        # Static gain plus a peak limiter keeps the dynamic range of the voices.
        boost = min(-16 - loudness(raw), 24)
        codec = ["-b:a", "192k"] if path.suffix == ".mp3" else ["-c:a", "pcm_s24le"]
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw),
             "-af", f"volume={boost:.2f}dB,alimiter=limit=0.84:level=false",
             "-ar", str(rate), *codec, str(path)],
            check=True,
        )
    finally:
        raw.unlink()
