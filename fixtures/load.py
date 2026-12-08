"""Generate a synthetic reply with a single very long word."""

import json
import sys


def frame(score, data):
    return (json.dumps({"score": score, "hex": data.hex()}, separators=(",", ":")) + "\n").encode()


def chunks():
    yield frame(92, b'["') + frame(40, b'a') + frame(42, b'b') + frame(95, b' ')
    yield frame(41, b'l')
    line = frame(90, b'x' * 1024)
    for _ in range(512):
        yield line * 64
    yield frame(43, b'r') + frame(90, b' ') + frame(41, b'c') + frame(42, b'd')
    yield frame(90, b'"]') + b'{"end":true}\n'


if __name__ == "__main__":
    for chunk in chunks():
        sys.stdout.buffer.write(chunk)
