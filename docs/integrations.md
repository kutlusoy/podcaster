# Integrations

The model that writes the episode can be any LLM. Recording always runs on your own machine, so clone the repository and follow the setup in the [README](../README.md) first, with the virtual environment in `.venv` inside the repository.

## MCP server

`scripts/mcp_server.py` is a local MCP server over stdio. It needs no additional packages.

| Tool | Purpose |
|---|---|
| `guide` | workflow and script format |
| `hosts`, `profile` | voices, emotions, content profiles |
| `check_script` | validation and length |
| `doctor` | what the machine can record with |
| `render`, `render_status` | record in the background, get the MP3 path |

Generic configuration, used by most desktop apps and editors. Replace the path, and use `python` instead of `python3` on Windows:

```json
{
  "mcpServers": {
    "podcaster": {
      "command": "python3",
      "args": ["/path/to/podcaster/scripts/mcp_server.py"]
    }
  }
}
```

| App | Where |
|---|---|
| Cursor | `.cursor/mcp.json` in a project, or `~/.cursor/mcp.json` |
| VS Code with Copilot | `.mcp.json` in the workspace or `~/.copilot/mcp-config.json`, add `"type": "stdio"` and `"tools": ["*"]` |
| Codex CLI | `codex mcp add podcaster -- python3 /path/to/podcaster/scripts/mcp_server.py` |
| Grok CLI | `grok mcp add podcaster -- python3 /path/to/podcaster/scripts/mcp_server.py` |
| other apps | their MCP settings |

Then ask for an episode and mention the podcaster tools.

## Plugins

Grok installs the plugin with its skill, `--trust` confirms that you trust this repository. The Codex and Gemini packages bring the skill, the Gemini extension also the MCP server. Both are copies of the repository, so create `.venv` inside the installed copy, or let the agent do it.

Hosted chat apps in a browser cannot start a local server. Use them to write the script and render it on your machine.

## Tested

The Codex plugin and the Gemini extension were installed from a local copy. With the Grok CLI 2.0.31 the plugin was installed from GitHub and the MCP server passed `grok mcp doctor`. The MCP server was tested with the official MCP Python client. The other apps are untested.
