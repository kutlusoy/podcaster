"""MCP server over stdio, standard library only."""

import json
import re
import subprocess
import sys
from pathlib import Path

from . import __version__, script

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output"
PROTOCOL = "2025-06-18"

SCRIPT = {"type": "object", "description": "Episode script, see the guide tool"}
NAME = {"type": "string", "description": "File name without extension: letters, digits, - and _"}


def _tool(name, description, properties=None, required=()):
    schema = {"type": "object", "properties": properties or {}, "required": list(required)}
    return {"name": name, "description": description, "inputSchema": schema}


TOOLS = [
    _tool("guide", "Read this first: how to produce an episode and the script format."),
    _tool("hosts", "List hosts, emotions and content profiles."),
    _tool("profile", "Show the writing rules of one content profile.", {"name": {"type": "string"}}, ["name"]),
    _tool("check_script", "Validate a script and estimate its length.", {"script": SCRIPT}, ["script"]),
    _tool("doctor", "Show what this machine can record with."),
    _tool("render", "Start recording a script in the background. Takes minutes to hours.",
          {"name": NAME, "script": SCRIPT, "quality": {"type": "string", "enum": ["draft", "standard", "high"]}},
          ["name", "script"]),
    _tool("render_status", "Progress of a recording and the path of the finished MP3.", {"name": NAME}, ["name"]),
]

jobs = {}


def python():
    for path in (ROOT / ".venv" / "bin" / "python", ROOT / ".venv" / "Scripts" / "python.exe"):
        if path.exists():
            return str(path)
    return sys.executable


def _paths(name):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", name):
        raise ValueError("name may only contain letters, digits, - and _")
    return [OUTPUT / f"{name}{suffix}" for suffix in (".json", ".mp3", ".log")]


def _check(data):
    script.validate(data)
    lines = [f"valid, {len(data['turns'])} turns, about {script.estimate_minutes(data):.1f} minutes"]
    return "\n".join(lines + [f"warning: {hint}" for hint in script.lint(data)])


def call(tool, args):
    if tool == "guide":
        files = ("skills/podcast/SKILL.md", "docs/script-format.md")
        note = (f"Repository: {ROOT}\nWithout a terminal, use the tools of this server instead of the commands: "
                "hosts, profile, check_script, doctor, render, render_status.")
        return "\n\n".join([note] + [(ROOT / f).read_text(encoding="utf-8") for f in files])
    if tool == "hosts":
        rows = [f"{n}: {h['gender']}, {h['role']}" for n, h in script.HOSTS.items()]
        rows += ["emotions: " + ", ".join(script.EMOTIONS)]
        rows += [f"profile {n}: {p['use_when']}" for n, p in script.PROFILES.items()]
        return "\n".join(rows)
    if tool == "profile":
        if args["name"] not in script.PROFILES:
            raise ValueError("unknown profile, one of: " + ", ".join(script.PROFILES))
        return json.dumps(script.PROFILES[args["name"]], indent=2, ensure_ascii=False)
    if tool == "check_script":
        return _check(args["script"])
    if tool == "doctor":
        run = subprocess.run([python(), "-m", "podcaster", "doctor", "--json"], cwd=ROOT, stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, timeout=120)
        setup = f"Setup, run once in {ROOT}: python -m venv .venv, then pip install -r requirements-voice.txt in it."
        return f"{setup}\n{run.stdout or run.stderr}"
    if tool == "render":
        source, output, log = _paths(args["name"])
        busy = [n for n, job in jobs.items() if job.poll() is None]
        if busy:
            raise ValueError(f"'{busy[0]}' is still recording, one at a time")
        summary = _check(args["script"])
        OUTPUT.mkdir(exist_ok=True)
        source.write_text(json.dumps(args["script"], ensure_ascii=False, indent=2), encoding="utf-8")
        output.unlink(missing_ok=True)
        command = [python(), "-u", "-m", "podcaster", "render", str(source), "-o", str(output),
                   "--quality", args.get("quality", "standard")]
        with log.open("w", encoding="utf-8") as stream:
            jobs[args["name"]] = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=stream,
                                                  stderr=subprocess.STDOUT, start_new_session=True)
        return f"{summary}\nrecording started, ask render_status for '{args['name']}'"
    if tool == "render_status":
        _, output, log = _paths(args["name"])
        if not log.exists():
            raise ValueError("no recording with this name")
        tail = "\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-8:])
        job = jobs.get(args["name"])
        if job and job.poll() is None:
            state = "recording"
        elif output.exists() and (not job or job.returncode == 0):
            state = f"done: {output}"
        else:
            state = "failed" if job else "no finished file, the recording may still run"
        return f"{state}\n{tail}"
    raise ValueError(f"unknown tool: {tool}")


def handle(message):
    """Return the reply to one JSON-RPC message, or None for notifications."""
    if "id" not in message:
        return None
    method, params = message.get("method"), message.get("params") or {}
    reply = {"jsonrpc": "2.0", "id": message["id"]}
    if method == "initialize":
        reply["result"] = {"protocolVersion": params.get("protocolVersion", PROTOCOL), "capabilities": {"tools": {}},
                           "serverInfo": {"name": "podcaster", "version": __version__}}
    elif method == "ping":
        reply["result"] = {}
    elif method == "tools/list":
        reply["result"] = {"tools": TOOLS}
    elif method == "tools/call":
        try:
            text, failed = call(params.get("name"), params.get("arguments") or {}), False
        except KeyError as exc:
            text, failed = f"missing argument: {exc}", True
        except (OSError, ValueError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
            text, failed = f"error: {exc}", True
        reply["result"] = {"content": [{"type": "text", "text": text}], "isError": failed}
    else:
        reply["error"] = {"code": -32601, "message": f"unknown method: {method}"}
    return reply


def serve():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        try:
            reply = handle(json.loads(line))
        except (ValueError, AttributeError, TypeError):
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "invalid message"}}
        if reply:
            print(json.dumps(reply, ensure_ascii=False), flush=True)
