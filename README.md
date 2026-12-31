# podcaster

Turns a plot, source documents and a target length into a spoken podcast with several hosts, in German, English or Turkish.

An agent does the research and writes the dialogue. This repository provides the workflow, the host voices and the audio production.

```
brief + sources -> research -> script.json -> voices -> studio mix -> mp3
     (agent)        (agent)      (agent)       (this repository)
```

Demos: English [audio](examples/demo-en.mp3) / [script](examples/demo-en.json), German [audio](examples/demo-de.mp3) / [script](examples/demo-de.json)

A short story for children: English [audio](examples/story-en.mp3) / [script](examples/story-en.json), German [audio](examples/story-de.mp3) / [script](examples/story-de.json), Turkish [audio](examples/story-tr.mp3) / [script](examples/story-tr.json)

## Requirements

- Python 3.10 to 3.12
- ffmpeg
- NVIDIA GPU with about 8 GB of memory, local or rented. A CPU works with `--device cpu` but is much slower

## Setup

```bash
git clone https://github.com/kutlusoy/podcaster
cd podcaster
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-voice.txt
```

The voice model [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2) (Apache 2.0) is downloaded from Hugging Face on first use. No weights are stored in this repository.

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

## Hosts

Three female (`lena`, `mira`, `clara`) and three male (`jonas`, `emil`, `david`). Their voices are generated from the descriptions in [`podcaster/hosts.json`](podcaster/hosts.json), not cloned from real people.

The first use of a host saves a reference clip in `voices/`. Keep these files: they make a host sound the same in every episode. If you dislike a voice, try `audition en lena --take 1`.

## Limits

- Turns are recorded one by one and then mixed, so hosts do not react acoustically to each other.
- Emotion control is a style hint to the model. Results vary; re-record single turns with `take`.
- A host has one reference clip per language and may sound slightly different across languages.
- Label published episodes as AI generated. Do not clone voices without consent.
