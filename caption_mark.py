"""Write caption editing receipts as newline-delimited JSON."""

import argparse
import json
import sys
from reply import Reply
from token_log import frames


def emit(row):
    print(json.dumps(row, separators=(",", ":")), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunk-size", type=int, default=4096)
    args = parser.parse_args()
    if not 1 <= args.chunk_size <= 65536:
        parser.error("--chunk-size must be between 1 and 65536")

    reply = Reply(0, emit)
    try:
        for frame in frames(sys.stdin.fileno(), args.chunk_size):
            if frame is None:
                reply.finish(ended=True)
                reply = Reply(reply.number + 1, emit)
            else:
                reply.feed(*frame)
    except ValueError as error:
        print(f"token log: {error}", file=sys.stderr)
        return 2
    if reply.tokens:
        reply.finish(ended=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
