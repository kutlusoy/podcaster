# podcaster

Turns a plot, source documents and a target length into a spoken podcast with several hosts, in German or English.

An agent does the research and writes the dialogue. This repository provides the workflow, the host voices and the audio production.

```
brief + sources -> research -> script.json -> voices -> studio mix -> mp3
     (agent)        (agent)      (agent)       (this repository)
```

Demos: English [audio](examples/demo-en.mp3) / [script](examples/demo-en.json), German [audio](examples/demo-de.mp3) / [script](examples/demo-de.json)

A short story for children: English [audio](examples/story-en.mp3) / [script](examples/story-en.json), German [audio](examples/story-de.mp3) / [script](examples/story-de.json)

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

As a plugin:

```
/plugin marketplace add kutlusoy/podcaster
/plugin install podcaster@podcaster
```

With any other agent that has a terminal, give it the repository URL and your brief. It follows [`AGENTS.md`](AGENTS.md).

A chat model without a terminal can only write the script ([format](docs/script-format.md)). Render it yourself.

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

A reference clip fixes how a host sounds. Approved clips are shipped in [`podcaster/voices/`](podcaster/voices), with their description, seed and measured values in `hosts.json`. A clip of the same name in `voices/` replaces the shipped one. For hosts without a shipped clip, one is created in `voices/` on first use; try `audition en lena --take 1` for another variant.

Shipped so far:

| Host | Character | Languages |
|---|---|---|
| `jonas` | bass baritone, lead host | en, de |
| `noah` | baritone to tenor, storytelling | en, de |
| `lena` | calm and warm, lead host | en, de |
| `emma` | brighter, suspense and curiosity | en, de |
| `mira` | young and bright, curious co-host | en |
| `clara` | calm, measured expert | en |
| `sofia` | clear, engaged expert | en |
| `emil` | young curious co-host | en |
| `david` | deep, adventure storytelling | en |

## Limits

- Turns are recorded one by one and then mixed, so hosts do not react acoustically to each other.
- Emotion control is a style hint to the model. Results vary; re-record single turns with `take`.
- A host has one reference clip per language and may sound slightly different across languages.
- Label published episodes as AI generated. Do not clone voices without consent.
