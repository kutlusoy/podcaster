import json
import re
from pathlib import Path

LANGUAGES = {"de": 140, "en": 155, "tr": 125}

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
}

HOSTS = json.loads((Path(__file__).parent / "hosts.json").read_text(encoding="utf-8"))

DEFAULT_GAP = 0.25
MAX_CHUNK = 300


class ScriptError(ValueError):
    pass


def _number(value, low, high, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise ScriptError(f"{label} must be a number between {low} and {high}")
    return value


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
        text = turn.get("text")
        if not isinstance(text, str) or not text.strip():
            raise ScriptError(f"turn {i}: text is empty")
        if text.lstrip().startswith("("):
            raise ScriptError(f"turn {i}: text must not start with '(', use emotion or style")
        if turn.get("emotion", "neutral") not in EMOTIONS:
            raise ScriptError(f"turn {i}: emotion must be one of {', '.join(EMOTIONS)}")
        if "style" in turn and (not isinstance(turn["style"], str) or re.search(r"[()]", turn["style"])):
            raise ScriptError(f"turn {i}: style must be text without parentheses")
        _number(turn.get("gap", DEFAULT_GAP), -1.5, 5, f"turn {i}: gap")
        _number(turn.get("take", 0), 0, 999, f"turn {i}: take")
    return data


def load(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ScriptError(f"invalid JSON: {exc}") from exc
    return validate(data)


def estimate_minutes(data):
    words = sum(len(turn["text"].split()) for turn in data["turns"])
    gaps = sum(turn.get("gap", DEFAULT_GAP) for turn in data["turns"])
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
