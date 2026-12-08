"""Keep decoded editing coordinates and apply the word review rule."""


SEPARATORS = " \t\r\n"
WEAK_SCORE = 60
MIN_WEAK_TOKENS = 2


class Words:
    """Accumulate evidence for the word currently being read in one caption.

    Positions are zero-based decoded Unicode scalar positions inside the
    caption.  Evidence is the set of distinct token numbers whose raw bytes
    form the word's characters; only tokens with score below 60 count as
    weak.  A token contributes at most once to a word even when it supplies
    many characters (for example a whole run of ``x`` bytes).
    """

    def __init__(self, emit):
        self.emit = emit
        self.position = 0
        self.start = 0
        self.weak_tokens = set()

    def consume(self, symbol, owners):
        """Consume one decoded scalar and the tokens that built its encoding."""
        if symbol in SEPARATORS:
            self.finish()
            self.position += 1
            self.start = self.position
            return
        for token in owners:
            if token.score < WEAK_SCORE:
                self.weak_tokens.add(token.number)
        self.position += 1

    def consume_run(self, text, token):
        """Consume a maximal run of literal ASCII content bytes.

        Every byte of the run comes from the same logger ``token``.  The run
        may contain literal spaces (the only separator that can occur in a
        plain ASCII run); tab, CR and LF only arrive as JSON escapes and go
        through :meth:`consume`.
        """
        if " " not in text:
            if token.score < WEAK_SCORE:
                self.weak_tokens.add(token.number)
            self.position += len(text)
            return
        for symbol in text:
            if symbol == " ":
                self.finish()
                self.position += 1
                self.start = self.position
            else:
                if token.score < WEAK_SCORE:
                    self.weak_tokens.add(token.number)
                self.position += 1

    def finish(self):
        count = len(self.weak_tokens)
        if count >= MIN_WEAK_TOKENS:
            self.emit(self.start, self.position, count)
        self.weak_tokens.clear()
