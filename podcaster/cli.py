import argparse
import json
import sys

from . import backends, script

QUALITY = {"draft": 6, "standard": 10, "high": 16}


def _engine(args):
    from .engine import DummyEngine, create

    if args.dummy:
        return DummyEngine()
    config = backends.resolve(args.backend)
    print(f"backend: {config}", file=sys.stderr)
    return create(config, QUALITY[args.quality], args.device)


def _part(value):
    i, _, n = value.partition("/")
    if not (i.isdigit() and n.isdigit() and 1 <= int(i) <= int(n)):
        raise argparse.ArgumentTypeError("expected i/n with 1 <= i <= n")
    return int(i), int(n)


def _parser():
    parser = argparse.ArgumentParser(prog="podcaster")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("hosts", help="list available hosts and emotions")
    profiles = sub.add_parser("profiles", help="list content profiles or show one")
    profiles.add_argument("name", nargs="?", choices=list(script.PROFILES))
    check = sub.add_parser("check", help="validate a script and estimate its length")
    check.add_argument("script")
    preflight = sub.add_parser("preflight", help="can this machine or container record, and how")
    preflight.add_argument("--json", action="store_true")
    doctor = sub.add_parser("doctor", help="show what this machine can run")
    doctor.add_argument("--json", action="store_true")
    doctor.add_argument("--bench", action="store_true", help="time every installed configuration")

    engine = argparse.ArgumentParser(add_help=False)
    engine.add_argument("--backend", default="auto", choices=["auto", *backends.CONFIGS])
    engine.add_argument("--quality", default="standard", choices=list(QUALITY), help="higher is slower")
    engine.add_argument("--device", help="torch device override, for example cuda:1")
    engine.add_argument("--voices", default="voices", help="directory for host reference clips")
    engine.add_argument("--dummy", action="store_true", help="tones instead of speech")

    render = sub.add_parser("render", parents=[engine], help="create the audio file")
    render.add_argument("script")
    render.add_argument("-o", "--output", default="output/episode.mp3")
    render.add_argument("--budget", type=float, help="seconds; stop with exit code 3 and continue on the next run")
    render.add_argument("--part", type=_part, help="i/n: only record every n-th turn, for parallel jobs")

    audition = sub.add_parser("audition", parents=[engine], help="create host voice samples")
    audition.add_argument("language", choices=list(script.LANGUAGES))
    audition.add_argument("hosts", nargs="*")
    audition.add_argument("--take", type=int, default=0, help="change to get another voice variant")
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        if args.command == "hosts":
            for name, host in script.HOSTS.items():
                print(f"{name:8}{host['gender']:8}{host['role']}")
            print("emotions:", ", ".join(script.EMOTIONS))
        elif args.command == "profiles":
            if args.name:
                print(json.dumps(script.PROFILES[args.name], indent=2, ensure_ascii=False))
            else:
                for name, profile in script.PROFILES.items():
                    print(f"{name:14}{profile['use_when']}")
        elif args.command == "preflight":
            from .preflight import check

            report = check()
            if args.json:
                print(json.dumps(report, indent=2))
            elif report["installed"]:
                print(f"ready: {report['installed']}")
            elif report["can_record"]:
                print("this machine can record, set up with:", *report["setup"], sep="\n  ")
            else:
                for runtime, reasons in report["reasons"].items():
                    print(f"{runtime}: {'; '.join(reasons)}")
                print("cannot record here, use the remote mode (docs/remote.md)")
            return 0 if report["can_record"] else 2
        elif args.command == "doctor":
            if args.bench:
                from .engine import create

                backends.benchmark(create, log=lambda line: print(line, file=sys.stderr))
            report = backends.survey()
            if args.json:
                print(json.dumps(report, indent=2))
            else:
                print("ffmpeg:", "found" if report["ffmpeg"] else "missing")
                for config in report["configs"]:
                    state = "ready" if config["ready"] else "setup: " + config["setup"][0]
                    speed = report["seconds_per_audio_second"].get(config["name"], "")
                    print(f"{config['name']:12}{state}  {speed}")
                print("auto uses:", report["use"] or f"nothing yet, suggested: {report['suggest']}")
        elif args.command == "check":
            data = script.load(args.script)
            minutes = script.estimate_minutes(data)
            print(f"valid, {len(data['turns'])} turns, about {minutes:.1f} minutes")
            target = data.get("minutes")
            if target and abs(minutes - target) > 0.15 * target:
                print(f"warning: target is {target} minutes")
            for hint in script.lint(data):
                print(f"warning: {hint}")
        elif args.command == "audition":
            unknown = set(args.hosts) - set(script.HOSTS)
            if unknown:
                raise script.ScriptError(f"unknown host: {', '.join(sorted(unknown))}")
            from .voices import reference

            engine = _engine(args)
            voice_dir = args.voices + "-dummy" if args.dummy else args.voices
            for host in args.hosts or script.HOSTS:
                print(reference(engine, host, args.language, voice_dir, args.take))
        else:
            data = script.load(args.script)
            from .render import Unfinished, render

            # Dummy tones must never end up as real host references.
            voice_dir = args.voices + "-dummy" if args.dummy else args.voices
            try:
                seconds = render(data, _engine(args), args.output, voice_dir, part=args.part, budget=args.budget)
            except Unfinished as exc:
                print(exc)
                return 3
            if args.part:
                print(f"part {args.part[0]}/{args.part[1]} recorded")
            else:
                print(f"{args.output}: {seconds / 60:.1f} minutes")
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0
