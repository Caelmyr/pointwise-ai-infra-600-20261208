"""Keep decoded editing coordinates and apply the word review rule."""


SEPARATORS = " \t\r\n"


class Words:
    def __init__(self, emit):
        self.emit = emit
        self.position = 0
        self.start = 0
        self.weak_tokens = 0
        self.last_weak = -1

    def consume(self, symbol, owners):
        if symbol in SEPARATORS:
            self.finish()
            self.position += 1
            self.start = self.position
            return
        for token in owners:
            if token.score < 60 and token.number > self.last_weak:
                self.weak_tokens += 1
                self.last_weak = token.number
        self.position += 1

    def finish(self):
        if self.weak_tokens >= 1:
            self.emit(self.start, self.position, self.weak_tokens)
        self.weak_tokens = 0
        self.last_weak = -1
