"""Turn a list of episode scripts into the job matrices of the workflow."""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from podcaster import script

ALLOWED = r"(episodes|examples)/[A-Za-z0-9_-]{1,80}\.json"


def plan(paths, parts):
    episodes, work = [], []
    for path in paths:
        if not re.fullmatch(ALLOWED, path):
            raise script.ScriptError(f"expected episodes/<name>.json with letters, digits, - and _: {path}")
        data = script.load(path)
        name = Path(path).stem
        count = max(1, min(parts, len(data["turns"])))
        episodes.append({"name": name, "script": path})
        work += [{"name": name, "script": path, "part": f"{i}/{count}", "index": i} for i in range(1, count + 1)]
    return episodes, work


if __name__ == "__main__":
    try:
        episodes, work = plan(sys.argv[2:], int(sys.argv[1]))
    except (OSError, ValueError) as exc:
        sys.exit(f"error: {exc}")
    print(f"episodes={json.dumps(episodes)}")
    print(f"work={json.dumps(work)}")
