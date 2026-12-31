# Episode script format

One UTF-8 JSON file per episode. Example: [`examples/demo-en.json`](../examples/demo-en.json).

| Field | Required | Meaning |
|---|---|---|
| `language` | yes | `de` or `en` |
| `hosts` | yes | speaker label to host name, see `python -m podcaster hosts` |
| `turns` | yes | list of spoken turns in playback order |
| `profile` | no | content profile, default `podcast`, see `python -m podcaster profiles` |
| `title` | no | episode title |
| `minutes` | no | target length, `check` warns if the estimate is off by more than 15 % |
| `sources` | no | documents and URLs the content is based on |

## Turn

| Field | Required | Meaning |
|---|---|---|
| `speaker` | yes | label from `hosts` |
| `text` | yes, or `segments` | exactly what is spoken |
| `segments` | no | parts of one turn with their own delivery, see below |
| `emotion` | no | `neutral` (default), `warm`, `curious`, `excited`, `surprised`, `amused`, `suspense`, `serious`, `thoughtful`, `skeptical`, `empathetic`, `emphatic`, `hushed`, `whisper` |
| `style` | no | extra delivery hint in English, for example `almost whispering` |
| `gap` | no | seconds before this turn, -1.5 to 5, default from the profile; negative overlaps the previous turn |
| `take` | no | raise it to re-record only this turn |

## Segments

Use segments when the delivery changes within a turn, for example a whispered ending or a slow build-up.

```json
{"speaker": "A", "emotion": "suspense", "segments": [
  {"text": "We checked every record from that night."},
  {"text": "And then we found something.", "style": "slowing down, lower", "gap": 0.4},
  {"text": "One page was missing.", "emotion": "whisper", "gap": 0.6}
]}
```

Each segment takes `text`, `emotion`, `style`, `take`, plus `gap` (pause before it, 0 to 3 s, default 0.12) and `volume` (-12 to 6 dB). `emotion`, `style` and `take` default to the values of the turn.

`whisper` segments are checked after recording and repeated up to five times until they sound whispered. That is not guaranteed; listen to them.

A segment is recorded on its own, so keep it a whole phrase. Single words tend to sound detached. To stress one word, say so in `style`, for example `stressing the word never`.

## Writing text for speech

- Write numbers, dates, units and abbreviations out as words.
- Use punctuation to shape the delivery: commas, ellipses, question marks.
- In German, every statement ends with a full stop or exclamation mark. Such sentences are recorded with a falling ending and repeated if the voice rises like a question.
- Text is spoken literally. Stage directions and `[tags]` do not belong in it.
