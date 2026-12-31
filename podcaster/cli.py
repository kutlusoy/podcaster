import argparse
import sys

from . import script


def _engine(args):
    from .engine import DummyEngine, VoxCPMEngine

    return DummyEngine() if args.dummy else VoxCPMEngine(args.device, args.steps)


def _parser():
    parser = argparse.ArgumentParser(prog="podcaster")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("hosts", help="list available hosts and emotions")
    check = sub.add_parser("check", help="validate a script and estimate its length")
    check.add_argument("script")

    engine = argparse.ArgumentParser(add_help=False)
    engine.add_argument("--device", help="cuda, cuda:1, cpu (default: auto)")
    engine.add_argument("--steps", type=int, default=10, help="inference steps, more is slower")
    engine.add_argument("--voices", default="voices", help="directory for host reference clips")
    engine.add_argument("--dummy", action="store_true", help="tones instead of speech")

    render = sub.add_parser("render", parents=[engine], help="create the audio file")
    render.add_argument("script")
    render.add_argument("-o", "--output", default="output/episode.mp3")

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
        elif args.command == "check":
            data = script.load(args.script)
            minutes = script.estimate_minutes(data)
            print(f"valid, {len(data['turns'])} turns, about {minutes:.1f} minutes")
            target = data.get("minutes")
            if target and abs(minutes - target) > 0.15 * target:
                print(f"warning: target is {target} minutes")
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
            from .render import render

            # Dummy tones must never end up as real host references.
            voice_dir = args.voices + "-dummy" if args.dummy else args.voices
            seconds = render(data, _engine(args), args.output, voice_dir)
            print(f"{args.output}: {seconds / 60:.1f} minutes")
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0
