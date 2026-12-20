"""Structured parse errors: stable code, message, character position."""

MAX_INPUT_LENGTH = 500
MAX_RUPIAH = 999_999_999_999_999  # just under 1 kuadriliun

_ZERO_WIDTH = {"\u200b", "\u200c", "\u200d", "\ufeff", "\u2060"}
_BIDI_CONTROLS = {chr(c) for c in
                  list(range(0x202A, 0x202F)) + list(range(0x2066, 0x206A))
                  + [0x061C]}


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
    """Length cap and hostile-character rejection, before any parsing.

    Only space, tab and NBSP (normalised to space) count as whitespace;
    every other Unicode space, control, zero-width, bidi-control or
    surrogate character is rejected by position, in every mode alike.
    """
    if not isinstance(text, str):
        raise ParseError("BAD_CHARACTER", "input must be text")
    if len(text) > MAX_INPUT_LENGTH:
        raise ParseError(
            "TOO_LONG",
            "input longer than %d characters" % MAX_INPUT_LENGTH)
    for i, ch in enumerate(text):
        code = ord(ch)
        if ch in _ZERO_WIDTH or ch in _BIDI_CONTROLS \
                or (code < 32 and ch not in "\t") \
                or 127 <= code <= 159 or code in (0x2028, 0x2029) \
                or 0xD800 <= code <= 0xDFFF \
                or (ch.isspace() and ch not in " \t\u00a0"):
            raise ParseError(
                "BAD_CHARACTER",
                "control, zero-width or non-ASCII-space character "
                "U+%04X" % code, i)
    return text.replace("\u00a0", " ")
