import hashlib
from pathlib import Path

import numpy as np
import soundfile as sf

from . import mix, script, voices


WHISPER_TRIES = 5
TRIES = 3


def plausible(wave, rate, text):
    """Catch takes where the model stalled, babbled on or swallowed text."""
    words = len(text.split())
    return words < 4 or 0.18 <= len(wave) / rate / words <= 1.1


def record(engine, text, style, seed, reference, whisper):
    if not whisper:
        for attempt in range(TRIES):
            wave = engine.speak(text, style, seed + attempt, reference)
            if plausible(wave, engine.sample_rate, text):
                break
        return wave
    # The model does not always obey, so keep the most whispered of a few tries.
    best, score = None, 2.0
    for attempt in range(WHISPER_TRIES):
        wave = engine.speak(text, style, seed + attempt, reference)
        share = mix.voiced_share(wave, engine.sample_rate)
        if share < score:
            best, score = wave, share
        if score < 0.25:
            break
    return best


def render(data, engine, output, voice_dir="voices", cache_dir=".cache", log=print, mic=None):
    mic = mic or data.get("mic") or script.profile_of(data)["mic"]
    rate = engine.sample_rate
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    refs, clips = {}, []
    for i, turn in enumerate(data["turns"], 1):
        host = data["hosts"][turn["speaker"]]
        if host not in refs:
            refs[host] = voices.reference(engine, host, data["language"], voice_dir)
        parts = []
        for segment in script.segments(turn):
            parts.append(np.zeros(int(segment["gap"] * rate), dtype=np.float32))
            style = script.style_of(segment, data.get("profile", script.DEFAULT_PROFILE))
            take = int(segment.get("take", 0))
            volume = 10 ** (segment.get("volume", 0) / 20)
            for text in script.chunks(segment["text"]):
                key = hashlib.sha256()
                for item in (engine.name, text, style, take):
                    key.update(f"{item}\0".encode())
                key.update(refs[host].read_bytes())
                path = cache / f"{key.hexdigest()[:24]}.wav"
                if not path.exists():
                    seed = int(hashlib.sha256(text.encode()).hexdigest()[:6], 16) + take
                    whisper = segment.get("emotion") == "whisper"
                    wave = record(engine, text, style, seed, refs[host], whisper)
                    sf.write(path, wave, rate, subtype="FLOAT")
                wave = sf.read(path, dtype="float32")[0]
                parts.append(mix.fade(wave, rate) * np.float32(volume))
        clips.append((np.concatenate(parts), script.gap_of(data, turn), host))
        log(f"[{i}/{len(data['turns'])}] {host}")
    audio = mix.assemble(clips, rate, mic)
    mix.export(audio, rate, output, mic)
    return len(audio) / rate
