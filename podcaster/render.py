import hashlib
import time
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


RISE = 1.0  # semitones; above this a German statement sounds like a question


def is_statement(text):
    return text.rstrip(' "“”»«\'').endswith((".", "!"))


def record(engine, text, style, seed, reference, whisper, falling=False):
    if not whisper:
        best, score = None, None
        for attempt in range(TRIES):
            wave = engine.speak(text, style, seed + attempt, reference)
            rise = mix.end_slope(wave, engine.sample_rate) if falling else 0.0
            rank = (not plausible(wave, engine.sample_rate, text), max(rise, RISE))
            if score is None or rank < score:
                best, score = wave, rank
            if score == (False, RISE):
                break
        return best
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


class Unfinished(Exception):
    """The time budget ran out. Running again continues from the cache."""


def render(data, engine, output, voice_dir="voices", cache_dir=".cache", log=print, part=None, budget=None):
    """With part=(i, n) only every n-th turn is recorded into the cache, without mixing."""
    rate = engine.sample_rate
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    refs, clips = {}, []
    deadline = None if budget is None else time.monotonic() + budget
    for i, turn in enumerate(data["turns"], 1):
        if part and (i - 1) % part[1] != part[0] - 1:
            continue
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
                falling = data["language"] == "de" and is_statement(text)
                delivery = f"{style}, the sentence ends with falling pitch" if falling else style
                key = hashlib.sha256()
                for item in (engine.name, text, delivery, take):
                    key.update(f"{item}\0".encode())
                key.update(refs[host].read_bytes())
                path = cache / f"{key.hexdigest()[:24]}.wav"
                if not path.exists():
                    seed = int(hashlib.sha256(text.encode()).hexdigest()[:6], 16) + take
                    whisper = segment.get("emotion") == "whisper"
                    wave = record(engine, text, delivery, seed, refs[host], whisper, falling)
                    sf.write(path, wave, rate, subtype="FLOAT")
                    if deadline is not None and time.monotonic() > deadline:
                        raise Unfinished(f"{i - 1} of {len(data['turns'])} turns done, run the same command again")
                wave = sf.read(path, dtype="float32")[0]
                parts.append(mix.fade(wave, rate) * np.float32(volume))
        clips.append((np.concatenate(parts), script.gap_of(data, turn), host))
        log(f"[{i}/{len(data['turns'])}] {host}")
    if part:
        return None
    audio = mix.assemble(clips, rate)
    mix.export(audio, rate, output)
    return len(audio) / rate
