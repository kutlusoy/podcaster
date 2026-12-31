import json
import re
from pathlib import Path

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

DEFAULT_GAP = 0.25
SEGMENT_GAP = 0.12
MAX_CHUNK = 300


class ScriptError(ValueError):
    pass


def _number(value, low, high, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ScriptError(f"{label} must be a number between {low} and {high}")
    return value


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
        _number(turn.get("gap", DEFAULT_GAP), -1.5, 5, f"turn {i}: gap")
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
    gaps = sum(turn.get("gap", DEFAULT_GAP) for turn in data["turns"])
    gaps += sum(part["gap"] for part in parts)
    return words / LANGUAGES[data["language"]] + gaps / 60


def style_of(turn):
    parts = [EMOTIONS[turn.get("emotion", "neutral")], turn.get("style", "")]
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
