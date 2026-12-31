from pathlib import Path

import soundfile as sf

from .engine import CALIBRATION
from .script import HOSTS


def reference(engine, host, language, directory, take=0):
    """Design a host voice once and reuse the clip so the voice stays the same."""
    directory = Path(directory)
    path = directory / f"{host}-{language}.wav"
    if path.exists() and not take:
        return path
    directory.mkdir(parents=True, exist_ok=True)
    seed = list(HOSTS).index(host) + 1000 * take
    wave = engine.speak(CALIBRATION[language], HOSTS[host]["voice"], seed)
    sf.write(path, wave, engine.sample_rate)
    return path
