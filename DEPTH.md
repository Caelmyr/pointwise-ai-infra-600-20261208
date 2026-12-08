# Runtime design

`token_log.py` frames the logger's UTF-8 NDJSON. A token's score goes with the raw byte fragment from that row even when the fragment is divided among several stdin reads. `reply.py` tracks the generated JSON array and when a caption opens or closes. It associates edit ranges with a reply and caption and records how far each reply got.

`spelling.py` advances through raw bytes inside a JSON string. Escaped scalar values and literal UTF-8 can cross logger token boundaries as well as stdin read boundaries. `review.py` owns decoded edit offsets, word boundaries, and distinct-token evidence. `caption_mark.py` is the stdin/stdout entry point and emits newline-delimited receipts for the editor.
