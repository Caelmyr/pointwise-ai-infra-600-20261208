"""Read score and byte-fragment frames from the inference logger."""

from binascii import unhexlify
from collections.abc import Iterator
import json
import os
from typing import NamedTuple


MAX_TOKEN_BYTES = 1024
MAX_LINE_BYTES = 4096


class Token(NamedTuple):
    number: int
    score: int


def _lines(fd: int, chunk_size: int) -> Iterator[bytes]:
    tail = bytearray()
    while chunk := os.read(fd, chunk_size):
        lines = chunk.split(b"\n")
        tail.extend(lines[0])
        if len(tail) > MAX_LINE_BYTES:
            raise ValueError("token log line exceeds 4096 bytes")
        if len(lines) == 1:
            continue
        yield bytes(tail)
        for line in lines[1:-1]:
            if len(line) > MAX_LINE_BYTES:
                raise ValueError("token log line exceeds 4096 bytes")
            yield line
        tail = bytearray(lines[-1])
        if len(tail) > MAX_LINE_BYTES:
            raise ValueError("token log line exceeds 4096 bytes")
    if tail:
        yield bytes(tail)


def frames(fd: int, chunk_size: int) -> Iterator[tuple[int, bytes] | None]:
    for line in _lines(fd, chunk_size):
        row = json.loads(line)
        if type(row) is not dict:
            raise ValueError("expected a token or end frame")
        if row.keys() == {"end"} and row["end"] is True:
            yield None
            continue
        if row.keys() != {"score", "hex"}:
            raise ValueError("expected a token or end frame")
        score, spelling = row["score"], row["hex"]
        if type(score) is not int or not 0 <= score <= 100 or type(spelling) is not str:
            raise ValueError("invalid token score or byte spelling")
        payload = unhexlify(spelling)
        if not 1 <= len(payload) <= MAX_TOKEN_BYTES:
            raise ValueError("token must carry 1 to 1024 bytes")
        yield score, payload
