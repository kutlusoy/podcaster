# Episode script format

One UTF-8 JSON file per episode. Example: [`examples/demo-de.json`](../examples/demo-de.json).

| Field | Required | Meaning |
|---|---|---|
| `language` | yes | `de`, `en` or `tr` |
| `hosts` | yes | speaker label to host name, see `python -m podcaster hosts` |
| `turns` | yes | list of spoken turns in playback order |
| `title` | no | episode title |
| `minutes` | no | target length, `check` warns if the estimate is off by more than 15 % |
| `sources` | no | documents and URLs the content is based on |

## Turn

| Field | Required | Meaning |
|---|---|---|
| `speaker` | yes | label from `hosts` |
| `text` | yes | exactly what is spoken |
| `emotion` | no | `neutral` (default), `warm`, `curious`, `excited`, `surprised`, `amused`, `suspense`, `serious`, `thoughtful`, `skeptical`, `empathetic`, `emphatic` |
| `style` | no | extra delivery hint in English, for example `almost whispering` |
| `gap` | no | seconds before this turn, -1.5 to 5, default 0.25; negative overlaps the previous turn |
| `take` | no | raise it to re-record only this turn |

## Writing text for speech

- Write numbers, dates, units and abbreviations out as words.
- Use punctuation to shape the delivery: commas, ellipses, question marks.
- Text is spoken literally. Stage directions and `[tags]` do not belong in it.
