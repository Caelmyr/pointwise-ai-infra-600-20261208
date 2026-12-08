"""Decode scalars inside a JSON string, including across token boundaries.

A character's original writing is the complete raw encoding that generates
it: either literal UTF-8 bytes or a JSON escape (``\\t``, ``\\u0020`` and a
surrogate pair such as ``\\uD83D\\uDE42``).  That encoding may be split across
several logger tokens as well as several stdin reads.  While an encoding is
incomplete we remember every token that supplied one of its bytes so the
finished scalar reports all of its owners.
"""

import json
import re

from token_log import Token


# Maximal run of literal ASCII string content bytes.  The class covers
# 0x20-0x21 and 0x23-0x5B and 0x5D-0x7E: printable ASCII except the
# closing quote (0x22) and the escape introducer backslash (0x5C).
_PLAIN_RUN = re.compile(rb"[ -!#-\[\]-~]+")


class Spelling:
    def __init__(self):
        self.pending = bytearray()
        self.width = 0
        self.owners = ()
        self._owner_numbers = set()

    def plain_run(self, payload: bytes, index: int):
        """Return ``(end, text)`` for a plain ASCII run at ``index``.

        Returns ``None`` when a complex encoding is already pending or the
        byte at ``index`` starts a quote, escape or multibyte sequence.
        """
        if self.pending:
            return None
        match = _PLAIN_RUN.match(payload, index)
        if match is None:
            return None
        return match.end(), match.group().decode("ascii")

    def read(self, payload: bytes, index: int, token: Token):
        """Decode the next scalar starting at ``payload[index]``.

        Returns ``(next_index, symbol, owners)``.  ``symbol`` is ``None``
        when the encoding needs bytes from a later token; then
        ``next_index`` is the end of ``payload`` and the partial encoding
        stays in :attr:`pending` with its owner set.
        """
        if not self.pending:
            lead = payload[index]
            if 32 <= lead < 128 and lead != 92 and lead != 34:
                return index + 1, chr(lead), (token,)
            self.width = self._width(lead)
            self._note(token)

        while index < len(payload):
            self.pending.append(payload[index])
            index += 1
            self._note(token)
            if len(self.pending) != self.width:
                continue
            if self.pending[0] == 92:
                if self.pending == b"\\u":
                    self.width = 6
                    continue
                if self.width == 6 and 0xD800 <= int(self.pending[2:], 16) <= 0xDBFF:
                    # High surrogate: the low-surrogate escape follows and
                    # completes one Unicode scalar.
                    self.width = 12
                    continue
                symbol = json.loads(b'"' + self.pending + b'"')
                if len(symbol) != 1 or 0xD800 <= ord(symbol) <= 0xDFFF:
                    raise ValueError("expected a Unicode scalar")
            else:
                symbol = self.pending.decode("utf-8")
            owners = self.owners
            self._reset()
            return index, symbol, owners
        return index, None, ()

    def _note(self, token: Token):
        if token.number not in self._owner_numbers:
            self._owner_numbers.add(token.number)
            self.owners = self.owners + (token,)

    def _reset(self):
        self.pending = bytearray()
        self.width = 0
        self.owners = ()
        self._owner_numbers = set()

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
