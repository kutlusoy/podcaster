from pathlib import Path

import soundfile as sf

from . import mix
from .engine import CALIBRATION
from .script import HOSTS

SHIPPED = Path(__file__).parent / "voices"
TRIES = 4
CLEAN = -45
MAX_FLOOR = -30  # shipped clips must stay below this


def reference(engine, host, language, directory, take=0):
    """A local clip wins over the shipped one; a new voice is designed only if neither exists."""
    directory = Path(directory)
    path = directory / f"{host}-{language}.wav"
    if not take:
        for clip in (path, SHIPPED / path.name):
            if clip.exists():
                return clip
    directory.mkdir(parents=True, exist_ok=True)
    seed = list(HOSTS).index(host) + 1000 * take
    # A noisy reference is copied into every sentence, so keep the cleanest candidate.
    best, floor = None, 0.0
    for attempt in range(TRIES):
        wave = engine.speak(CALIBRATION[language], HOSTS[host]["voice"], seed + 100 * attempt)
        level = mix.noise_floor(wave, engine.sample_rate)
        if best is None or level < floor:
            best, floor = wave, level
        if floor < CLEAN:
            break
    sf.write(path, best, engine.sample_rate)
    return path
