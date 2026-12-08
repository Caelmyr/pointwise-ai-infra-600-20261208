# Caption Mark

Caption Mark reads a model logger stream from stdin and writes editing receipts to stdout. Run with CPython 3.11 or newer. The CLI, fixtures, and smoke tests use only the Python standard library. There is no build or setup step.

```sh
python3 -B -m unittest -v
python3 -B caption_mark.py --chunk-size 7 < fixtures/legacy.ndjson
python3 -B caption_mark.py --chunk-size 7 < fixtures/review.ndjson
python3 -B fixtures/load.py | python3 -B caption_mark.py --chunk-size 4096
```

The input logger writes one JSON object per LF. A token has `score` (integer 0 through 100) and `hex` (1 through 1024 bytes of model output, in hexadecimal with no spaces). `{"end":true}` ends a reply. The next token starts the next reply, beginning with reply `0`. Model bytes form one UTF-8 JSON array of strings per reply. Standard JSON whitespace is accepted around the array and its members. Use valid outer log rows. An invalid outer row ends the command with code 2 and a diagnostic on stderr. Malformed generated text belongs to its reply and is reported on stdout.

A `mark` names a zero-based `reply`, a zero-based `caption` inside it, a half-open span `start`/`end` in decoded Unicode scalar positions, and the `weak_tokens` count for that span. The editor treats space, tab, carriage return, and line feed as word boundaries. Punctuation belongs to the surrounding word. A `status` row records `ok` or `invalid` and the number of fully closed `captions` in that reply. Empty stdin produces no rows. The all-high-score legacy fixture contains two closed captions in its first reply and an empty array in its second.

`--chunk-size` sets the maximum input read size (1 through 65536 bytes, default 4096). Short reads are normal on a pipe. The load generator writes 32 MiB of ordinary word characters inside one caption, with low-score sentinels before and after that region and two nearby short words.
