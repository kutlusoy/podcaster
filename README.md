# podcaster

Turns a plot, source documents and a target length into a spoken podcast with several hosts, in German or English.

An agent does the research and writes the dialogue. This repository provides the workflow, the host voices and the audio production.

It is a template: clone it, or create your own copy with **Use this template**, and work there. Your episodes do not go into this repository.

```
brief + sources -> research -> script.json -> voices -> studio mix -> mp3
     (agent)        (agent)      (agent)       (this repository)
```

Example scripts: [English](examples/demo-en.json), [German](examples/demo-de.json)

A short story for children: [English](examples/story-en.json), [German](examples/story-de.json)

## Requirements

- Python 3.10 to 3.12
- ffmpeg
- one of the configurations below; a GPU is strongly recommended

## Setup

```bash
git clone https://github.com/kutlusoy/podcaster
cd podcaster
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-voice.txt
```

The voice model [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) (Apache 2.0) is downloaded from Hugging Face on first use. No weights are stored in this repository.

## Configurations

| Name | Hardware | Setup |
|---|---|---|
| `torch-cuda` | NVIDIA GPU, about 8 GB | `pip install -r requirements-voice.txt` |
| `torch-mps` | Apple Silicon | same |
| `torch-cpu` | any | same |
| `cpp-metal` | Apple Silicon | `scripts/setup_cpp.sh metal` |
| `cpp-cuda` | NVIDIA GPU | `scripts/setup_cpp.sh cuda` |
| `cpp-vulkan` | GPU with Vulkan SDK | `scripts/setup_cpp.sh vulkan` |
| `cpp-cpu` | any | `scripts/setup_cpp.sh cpu` |

The `cpp` runtime is [llama.cpp-omni](https://github.com/tc-mb/llama.cpp-omni) (MIT, third party) with [quantized weights](https://huggingface.co/DennisHuang648/VoxCPM2-GGUF). It needs git, cmake, curl, a C++ compiler and only `pip install -r requirements.txt`. Weights are about 3.5 GB.

```bash
python -m podcaster doctor
python -m podcaster doctor --bench
```

`doctor` shows what the machine can run. `--bench` times every installed configuration, and `--backend auto` (default) then uses the fastest. `--quality draft|standard|high` trades speed for quality.

Tested so far: `torch-cpu` and `cpp-cpu` on Linux. `torch-cpu` was as fast or faster there. All GPU configurations are untested.

## Use with an agent

| You use | How |
|---|---|
| an agent with a terminal | give it the repository URL and your brief, it follows [`AGENTS.md`](AGENTS.md) |
| Codex CLI | `codex plugin marketplace add kutlusoy/podcaster`, then `codex plugin add podcaster@podcaster` |
| Gemini CLI | `gemini extensions install https://github.com/kutlusoy/podcaster` |
| Grok CLI | `grok plugin install kutlusoy/podcaster --trust` |
| an agent with slash command plugins | `/plugin marketplace add kutlusoy/podcaster`, then `/plugin install podcaster@podcaster` |
| any app that speaks MCP | add the server, see [integrations](docs/integrations.md) |

A chat model without a terminal or MCP can only write the script ([format](docs/script-format.md)). Render it yourself.

## Local or remote

| Mode | Recorded on | Result |
|---|---|---|
| local | your machine or the agent's container, [if it can](docs/containers.md) | `output/<name>.mp3` |
| remote | GitHub Actions | artifact `episode-<name>` of the workflow run |

For the remote mode, commit a script as `episodes/<name>.json`, then start the workflow `episode` by hand in the Actions tab. It never starts by itself. See [remote mode](docs/remote.md).

## Command line

```bash
python -m podcaster hosts
python -m podcaster audition en
python -m podcaster check examples/demo-en.json
python -m podcaster render examples/demo-en.json -o output/demo.mp3
```

## Profiles

The agent picks a profile to match the content. It sets the writing rules, speaking style, pauses and checks.

| Profile | For |
|---|---|
| `podcast` | lively discussion, the default |
| `news` | bulletins and briefings |
| `explainer` | learning material |
| `interview` | questions to an expert role |
| `debate` | contested questions |
| `documentary` | history and investigations |
| `storytelling` | stories and fiction |
| `children` | programmes for children |
| `audiobook` | reading long texts |
| `meditation` | relaxation and sleep |

Profiles live in [`podcaster/profiles.json`](podcaster/profiles.json) and can be edited or extended.

## Hosts

Five female (`lena`, `emma`, `mira`, `clara`, `sofia`) and four male (`jonas`, `noah`, `emil`, `david`). Their voices are generated from the descriptions in [`podcaster/hosts.json`](podcaster/hosts.json), not cloned from real people.

A reference clip fixes how a host sounds. Approved clips are shipped in [`podcaster/voices/`](podcaster/voices), with their description, seed and measured values in `hosts.json`. A clip of the same name in `voices/` replaces the shipped one. To try another variant of a voice, run `audition en lena --take 1`.

All hosts ship in both languages:

| Host | Character | Languages |
|---|---|---|
| `jonas` | bass baritone, lead host | en, de |
| `noah` | baritone to tenor, storytelling | en, de |
| `lena` | calm and warm, lead host | en, de |
| `emma` | brighter, suspense and curiosity | en, de |
| `mira` | young and bright, curious co-host | en, de |
| `clara` | calm, measured expert | en, de |
| `sofia` | clear, engaged expert | en, de |
| `emil` | young curious co-host | en, de |
| `david` | deep, adventure storytelling | en, de |

## Limits

- Turns are recorded one by one and then mixed, so hosts do not react acoustically to each other.
- Emotion control is a style hint to the model. Results vary; re-record single turns with `take`.
- A host has one reference clip per language and may sound slightly different across languages.
- Label published episodes as AI generated. Do not clone voices without consent.
