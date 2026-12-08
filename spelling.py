"""Decode one scalar inside a JSON string, including across token boundaries."""

import json
from token_log import Token


class Spelling:
    def __init__(self):
        self.pending = bytearray()
        self.width = 0

    def read(self, payload: bytes, index: int, token: Token):
        if not self.pending:
            lead = payload[index]
            if 32 <= lead < 128 and lead != 92:
                return index + 1, chr(lead), (token,)
            self.width = self._width(lead)

        while index < len(payload):
            self.pending.append(payload[index])
            index += 1
            if len(self.pending) != self.width:
                continue
            if self.pending[0] == 92:
                if self.pending == b"\\u":
                    self.width = 6
                    continue
                if self.width == 6 and 0xD800 <= int(self.pending[2:], 16) <= 0xDBFF:
                    self.width = 12
                    continue
                symbol = json.loads(b'"' + self.pending + b'"')
                if len(symbol) != 1 or 0xD800 <= ord(symbol) <= 0xDFFF:
                    raise ValueError("expected a Unicode scalar")
            else:
                symbol = self.pending.decode("utf-8")
            self.pending.clear()
            return index, symbol, (token,)
        return index, None, ()

    @staticmethod
    def _width(lead):
        if lead == 92:
            return 2
        if 0xC2 <= lead <= 0xDF:
            return 2
        if 0xE0 <= lead <= 0xEF:
            return 3
        if 0xF0 <= lead <= 0xF4:
            return 4
        raise ValueError("invalid JSON string byte")
