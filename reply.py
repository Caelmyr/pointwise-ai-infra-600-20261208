"""Track generated caption-array syntax and reply lifetimes."""

from review import Words
from spelling import Spelling
from token_log import Token


WHITESPACE = b" \t\r\n"


class Reply:
    def __init__(self, number, emit):
        self.number = number
        self.emit = emit
        self.state = "array"
        self.captions = 0
        self.tokens = 0
        self.spelling = Spelling()
        self.words = None

    def _mark(self, start, end, weak_tokens):
        # Marks are receipts for the editor: emit as soon as a word reaches
        # its separator or closing quote.  A later failure of the reply does
        # not retract marks the editor has already received.
        self.emit({"type": "mark", "reply": self.number, "caption": self.captions,
                   "start": start, "end": end, "weak_tokens": weak_tokens})

    def feed(self, score, payload):
        token = Token(self.tokens, score)
        self.tokens += 1
        if self.state == "invalid":
            return
        index = 0
        try:
            while index < len(payload):
                byte = payload[index]
                if self.state == "string":
                    if not self.spelling.pending and byte == 34:
                        # Literal closing quote of this caption.
                        self.words.finish()
                        self.captions += 1
                        self.state = "separator"
                        index += 1
                        continue
                    run = self.spelling.plain_run(payload, index)
                    if run is not None:
                        end, text = run
                        self.words.consume_run(text, token)
                        index = end
                        continue
                    index, symbol, owners = self.spelling.read(payload, index, token)
                    if symbol is not None:
                        self.words.consume(symbol, owners)
                else:
                    self._outside_string(byte)
                    index += 1
        except ValueError:
            self.state = "invalid"

    def _outside_string(self, byte):
        if byte in WHITESPACE:
            return
        if self.state == "array" and byte == 91:
            self.state = "first"
        elif self.state in ("first", "next") and byte == 34:
            self.words = Words(self._mark)
            self.state = "string"
        elif self.state == "separator" and byte == 44:
            self.state = "next"
        elif self.state in ("first", "separator") and byte == 93:
            self.state = "closed"
        else:
            raise ValueError("expected an array of caption strings")

    def finish(self, ended):
        valid = ended and self.state == "closed"
        self.emit({"type": "status", "reply": self.number,
                   "status": "ok" if valid else "invalid", "captions": self.captions})
