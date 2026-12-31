# Recording inside an agent's container

```bash
python -m podcaster preflight
```

It checks memory, disk, tools and downloads, and prints the setup commands or what is missing.

| Runtime | Memory | Free disk |
|---|---|---|
| `torch` | 12 GB | 8 GB |
| `cpp` | 7.5 GB | 5 GB |

A GPU is not required. On 4 CPU cores one second of audio takes about 7 (`torch`) to 10 (`cpp`) seconds.

## Network

Some containers block downloads until you allow them in their settings:

- `huggingface.co` and `*.hf.co` for the model
- `pypi.org` and `files.pythonhosted.org` for packages, `download.pytorch.org` for the CPU build of torch
- `github.com` for the `cpp` runtime

A sandbox without any access to the model cannot record, whatever the repository does. This applies to many chat apps. Use the [remote mode](remote.md) then.

## Time limits

```bash
python -m podcaster render output/name.json -o output/name.mp3 --budget 500
```

Exit code 3 means unfinished: run the same command again. Recorded lines are kept, as long as the container keeps its files.
