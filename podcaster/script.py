import json
import re
from pathlib import Path

from .mix import MICS

LANGUAGES = {"de": 140, "en": 155}

EMOTIONS = {
    "neutral": "natural conversational tone",
    "warm": "warm, friendly, smiling",
    "curious": "curious, leaning in, rising intonation",
    "excited": "excited, energetic, slightly faster",
    "surprised": "genuinely surprised",
    "amused": "amused, with a light chuckle in the voice",
    "suspense": "building suspense, slower, quiet and intense",
    "serious": "serious, grounded, measured",
    "thoughtful": "thoughtful, slower, reflecting",
    "skeptical": "skeptical, questioning",
    "empathetic": "soft, empathetic",
    "emphatic": "emphatic, stressing the key words",
    "hushed": "lowering the voice, soft, breathy and close to the microphone, mysterious",
    "whisper": "speaking in a whisper, no voice, only breath",
}

HOSTS = json.loads((Path(__file__).parent / "hosts.json").read_text(encoding="utf-8"))

PROFILES = json.loads((Path(__file__).parent / "profiles.json").read_text(encoding="utf-8"))
DEFAULT_PROFILE = "podcast"
MARKERS = {
    "en": ["you know", "i mean", "like,", "right?", "right,", "yeah", "okay", "oh,", "wow", "well,", "so,", "hmm", "exactly"],
    "de": ["weißt du", "ich meine", "also,", "oder?", "genau", "okay", "oh,", "wow", "na ja", "naja", "hmm", "ach", "stimmt"],
}
SEGMENT_GAP = 0.12
MAX_GAP = 5
MAX_CHUNK = 300


class ScriptError(ValueError):
    pass


def _number(value, low, high, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ScriptError(f"{label} must be a number between {low} and {high}")
    return value


def profile_of(data):
    return PROFILES[data.get("profile", DEFAULT_PROFILE)]


def gap_of(data, turn):
    return turn.get("gap", profile_of(data)["gap"])


def segments(turn):
    """A turn is one segment, or several that inherit its delivery settings."""
    if "segments" not in turn:
        return [{**turn, "gap": 0}]
    shared = {k: turn[k] for k in ("emotion", "style", "take") if k in turn}
    return [{**shared, "gap": SEGMENT_GAP if n else 0, **part} for n, part in enumerate(turn["segments"])]


def _delivery(part, label):
    text = part.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ScriptError(f"{label}: text is empty")
    if text.lstrip().startswith("("):
        raise ScriptError(f"{label}: text must not start with '(', use emotion or style")
    if part.get("emotion", "neutral") not in EMOTIONS:
        raise ScriptError(f"{label}: emotion must be one of {', '.join(EMOTIONS)}")
    if "style" in part and (not isinstance(part["style"], str) or re.search(r"[()]", part["style"])):
        raise ScriptError(f"{label}: style must be text without parentheses")
    _number(part.get("take", 0), 0, 999, f"{label}: take")


def validate(data):
    if not isinstance(data, dict):
        raise ScriptError("script must be a JSON object")
    if data.get("language") not in LANGUAGES:
        raise ScriptError(f"language must be one of {', '.join(LANGUAGES)}")
    if data.get("profile", DEFAULT_PROFILE) not in PROFILES:
        raise ScriptError(f"profile must be one of {', '.join(PROFILES)}")
    if data.get("mic") not in (None, *MICS):
        raise ScriptError(f"mic must be one of {', '.join(MICS)}")
    hosts = data.get("hosts")
    if not isinstance(hosts, dict) or not hosts:
        raise ScriptError("hosts must map speaker labels to host names")
    for label, name in hosts.items():
        if name not in HOSTS:
            raise ScriptError(f"unknown host '{name}' for speaker '{label}'")
    if "minutes" in data:
        _number(data["minutes"], 1, 120, "minutes")
    turns = data.get("turns")
    if not isinstance(turns, list) or not turns:
        raise ScriptError("turns must be a non-empty list")
    for i, turn in enumerate(turns, 1):
        if not isinstance(turn, dict):
            raise ScriptError(f"turn {i} must be an object")
        if turn.get("speaker") not in hosts:
            raise ScriptError(f"turn {i}: speaker is not listed in hosts")
        _number(gap_of(data, turn), -1.5, MAX_GAP, f"turn {i}: gap")
        if "segments" not in turn:
            _delivery(turn, f"turn {i}")
            continue
        parts = turn["segments"]
        if "text" in turn or not isinstance(parts, list) or not parts:
            raise ScriptError(f"turn {i}: use either text or a non-empty segments list")
        if not all(isinstance(part, dict) for part in parts):
            raise ScriptError(f"turn {i}: segments must be objects")
        for n, part in enumerate(segments(turn), 1):
            _delivery(part, f"turn {i} segment {n}")
            _number(part["gap"], 0, 3, f"turn {i} segment {n}: gap")
            _number(part.get("volume", 0), -12, 6, f"turn {i} segment {n}: volume")
    return data


def load(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ScriptError(f"invalid JSON: {exc}") from exc
    return validate(data)


def estimate_minutes(data):
    parts = [part for turn in data["turns"] for part in segments(turn)]
    words = sum(len(part["text"].split()) for part in parts)
    gaps = sum(gap_of(data, turn) for turn in data["turns"])
    gaps += sum(part["gap"] for part in parts)
    return words / LANGUAGES[data["language"]] + gaps / 60


def lint(data):
    """Hints where a script drifts from its profile. They do not block rendering."""
    name = data.get("profile", DEFAULT_PROFILE)
    profile, hints = PROFILES[name], []
    low, high = profile["hosts"]
    if not low <= len(data["hosts"]) <= high:
        hints.append(f"{name} works best with {low} to {high} hosts")
    parts = [part for turn in data["turns"] for part in segments(turn)]
    odd = sorted({part.get("emotion", "neutral") for part in parts} - set(profile["emotions"]) - {"neutral"})
    if odd:
        hints.append(f"unusual emotions for {name}: {', '.join(odd)}")
    texts = [" ".join(part["text"] for part in segments(turn)).lower() for turn in data["turns"]]
    if len(texts) < 4:
        return hints
    words = sorted(len(text.split()) for text in texts)
    median, (shortest, longest) = words[len(words) // 2], profile["turn_words"]
    if not shortest <= median <= longest:
        hints.append(f"typical turn has {median} words, {name} expects {shortest} to {longest}")
    markers = MARKERS[data["language"]]
    share = sum(any(re.search(rf"(?<!\w){re.escape(m)}", text) for m in markers) for text in texts) / len(texts)
    least, most = profile["markers"]
    if share < least:
        hints.append(f"sounds read out: add spoken markers, reactions or handovers ({share:.0%} of turns, aim {least:.0%} or more)")
    if share > most:
        hints.append(f"too many spoken markers for {name} ({share:.0%} of turns, at most {most:.0%})")
    return hints


def style_of(turn, profile=DEFAULT_PROFILE):
    parts = [EMOTIONS[turn.get("emotion", "neutral")], turn.get("style", "")]
    # A whisper has no voice, so a general speaking style would pull against it.
    if turn.get("emotion") != "whisper":
        parts.append(PROFILES[profile]["style"])
    return ", ".join(p for p in parts if p)


def chunks(text, limit=MAX_CHUNK):
    """Split long turns at sentence ends; the model gets unstable on long input."""
    out = []
    for sentence in re.split(r"(?<=[.!?…])\s+", " ".join(text.split())):
        if out and len(out[-1]) + len(sentence) < limit:
            out[-1] += " " + sentence
        else:
            out.append(sentence)
    return out
