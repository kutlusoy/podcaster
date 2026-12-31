import hashlib
from pathlib import Path

import numpy as np
import soundfile as sf

from . import mix, script, voices


def render(data, engine, output, voice_dir="voices", cache_dir=".cache", log=print):
    rate = engine.sample_rate
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    refs, clips = {}, []
    for i, turn in enumerate(data["turns"], 1):
        host = data["hosts"][turn["speaker"]]
        if host not in refs:
            refs[host] = voices.reference(engine, host, data["language"], voice_dir)
        style, take = script.style_of(turn), int(turn.get("take", 0))
        parts = []
        for text in script.chunks(turn["text"]):
            key = hashlib.sha256()
            for item in (engine.name, text, style, take):
                key.update(f"{item}\0".encode())
            key.update(refs[host].read_bytes())
            path = cache / f"{key.hexdigest()[:24]}.wav"
            if not path.exists():
                wave = seed = int(hashlib.sha256(text.encode()).hexdigest()[:6], 16) + take
                wave = engine.speak(text, style, seed, refs[host])
                sf.write(path, wave, rate, subtype="FLOAT")
            parts.append(sf.read(path, dtype="float32")[0])
        clips.append((np.concatenate(parts), turn.get("gap", script.DEFAULT_GAP), host))
        log(f"[{i}/{len(data['turns'])}] {host}")
    audio = mix.assemble(clips, rate)
    mix.export(audio, rate, output)
    return len(audio) / rate
