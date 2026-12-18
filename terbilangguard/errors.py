"""Structured parse errors: stable code, message, character position."""

MAX_INPUT_LENGTH = 500
MAX_RUPIAH = 999_999_999_999_999  # just under 1 kuadriliun

_ZERO_WIDTH = {"\u200b", "\u200c", "\u200d", "\ufeff", "\u2060"}


class ParseError(ValueError):
    """A named, positioned parse failure. Never a stack trace to users."""

    def __init__(self, code, message, position=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.position = position

    def to_dict(self):
        return {"status": "PARSE_ERROR", "error_code": self.code,
                "message": self.message, "position": self.position}


def guard_input(text):
    """Length cap and hostile-character rejection, before any parsing."""
    if not isinstance(text, str):
        raise ParseError("BAD_CHARACTER", "input must be text")
    if len(text) > MAX_INPUT_LENGTH:
        raise ParseError(
            "TOO_LONG",
            "input longer than %d characters" % MAX_INPUT_LENGTH)
    for i, ch in enumerate(text):
        if ch in _ZERO_WIDTH or (ord(ch) < 32 and ch not in "\t") \
                or 127 <= ord(ch) <= 159 or ord(ch) in (0x2028, 0x2029):
            raise ParseError(
                "BAD_CHARACTER",
                "control or zero-width character U+%04X" % ord(ch), i)
    return text.replace("\u00a0", " ")
