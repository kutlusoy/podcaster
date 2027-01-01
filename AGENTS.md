# Instructions for agents

To create a podcast episode with this repository, follow [`skills/podcast/SKILL.md`](skills/podcast/SKILL.md). It covers brief, research and script for everyone. How to get audio depends on what you can do, take the first that applies:

| You can | Do |
|---|---|
| run commands | `python -m podcaster preflight`, then record where you are |
| use MCP tools | the server [`scripts/mcp_server.py`](scripts/mcp_server.py), start with its `guide` tool |
| write to the user's copy of this repository | add `episodes/<name>.json`, the user starts the workflow, see [`docs/remote.md`](docs/remote.md) |
| only read and chat | give the user the script as JSON ([format](docs/script-format.md)) and the steps from [`docs/remote.md`](docs/remote.md) |

Never claim that audio exists when you have not produced it.

Changes to the code: keep comments minimal and run `python -m unittest discover tests`.
