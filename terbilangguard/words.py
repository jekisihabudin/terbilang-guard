"""Terbilang (spelled-out Indonesian amount) parser. Returns integer sen.

Grammar locked in SPEC.md: scales strictly descending, standard se-
forms only (seratus/seribu/sebelas/sepuluh), sejuta and friends are
unknown words, ambiguity is an error.
"""
import re

from .errors import MAX_RUPIAH, ParseError, guard_input

UNITS = {"satu": 1, "dua": 2, "tiga": 3, "empat": 4, "lima": 5,
         "enam": 6, "tujuh": 7, "delapan": 8, "sembilan": 9}
SCALES = {"ribu": 1_000, "juta": 1_000_000, "miliar": 1_000_000_000,
          "triliun": 1_000_000_000_000}
VOCAB = set(UNITS) | set(SCALES) | {
    "nol", "sepuluh", "sebelas", "belas", "puluh", "ratus", "seratus",
    "seribu", "rupiah", "sen"}


class _Tokens:
    def __init__(self, text):
        cleaned = text.replace("-", " ").lower()
        self.words = cleaned.split()
        self.positions = []
        cursor = 0
        lowered = text.lower()
        for word in self.words:
            idx = lowered.find(word, cursor)
            self.positions.append(idx if idx >= 0 else cursor)
            cursor = (idx if idx >= 0 else cursor) + len(word)
        self.i = 0

    def peek(self):
        return self.words[self.i] if self.i < len(self.words) else None

    def next(self):
        word = self.peek()
        self.i += 1
        return word

    def error(self, code, message):
        pos = self.positions[self.i] if self.i < len(self.positions) \
            else None
        return ParseError(code, message, pos)


def _parse_group(tok):
    """Parse a 1-999 group. Caller guarantees a group starts here."""
    value = 0
    word = tok.peek()
    if word == "seratus":
        tok.next()
        value += 100
    elif word in UNITS and tok.i + 1 < len(tok.words) \
            and tok.words[tok.i + 1] == "ratus":
        if word == "satu":
            raise tok.error("BAD_GRAMMAR",
                            "'satu ratus' is not standard; use 'seratus'")
        value += UNITS[word] * 100
        tok.next()
        tok.next()
    word = tok.peek()
    if word == "sepuluh":
        tok.next()
        value += 10
    elif word == "sebelas":
        tok.next()
        value += 11
    elif word in UNITS:
        nxt = tok.words[tok.i + 1] if tok.i + 1 < len(tok.words) else None
        if nxt == "belas":
            if word == "satu":
                raise tok.error(
                    "BAD_GRAMMAR",
                    "'satu belas' is not standard; use 'sebelas'")
            value += 10 + UNITS[word]
            tok.next()
            tok.next()
        elif nxt == "puluh":
            if word == "satu":
                raise tok.error(
                    "BAD_GRAMMAR",
                    "'satu puluh' is not standard; use 'sepuluh'")
            value += UNITS[word] * 10
            tok.next()
            tok.next()
            if tok.peek() in UNITS:
                value += UNITS[tok.next()]
        else:
            value += UNITS[word]
            tok.next()
    if value == 0:
        raise tok.error("BAD_GRAMMAR",
                        "expected a number word, got %r" % (tok.peek(),))
    return value


def _parse_rupiah_part(tok):
    """Parse scaled groups until tokens run out. Returns rupiah int."""
    if tok.peek() == "nol":
        tok.next()
        if tok.peek() is not None:
            raise tok.error("BAD_GRAMMAR",
                            "'nol' is only allowed as the whole amount")
        return 0
    total = 0
    last_scale = None
    while tok.peek() is not None:
        word = tok.peek()
        if word == "seribu":
            scale = SCALES["ribu"]
            if last_scale is not None and scale >= last_scale:
                code = "REPEATED_SCALE" if scale == last_scale \
                    else "SCALE_OUT_OF_ORDER"
                raise tok.error(code, "'seribu' scale out of order")
            tok.next()
            total += scale
            last_scale = scale
            continue
        if word in SCALES:
            scale = SCALES[word]
            if last_scale is not None and scale == last_scale:
                raise tok.error("REPEATED_SCALE",
                                "scale %r repeated" % word)
            if last_scale is not None and scale > last_scale:
                raise tok.error("SCALE_OUT_OF_ORDER",
                                "scales must descend triliun>miliar>"
                                "juta>ribu")
            raise tok.error("BAD_GRAMMAR",
                            "scale %r needs a number before it" % word)
        group = _parse_group(tok)
        word = tok.peek()
        if word in SCALES:
            scale = SCALES[word]
            if last_scale is not None and scale == last_scale:
                raise tok.error("REPEATED_SCALE",
                                "scale %r repeated" % word)
            if last_scale is not None and scale > last_scale:
                raise tok.error("SCALE_OUT_OF_ORDER",
                                "scales must descend triliun>miliar>"
                                "juta>ribu")
            tok.next()
            total += group * scale
            last_scale = scale
        else:
            total += group
            if tok.peek() is not None:
                raise tok.error(
                    "BAD_GRAMMAR",
                    "unexpected word %r after complete group"
                    % (tok.peek(),))
    if total > MAX_RUPIAH:
        raise ParseError("OVERFLOW",
                         "amount is 1 kuadriliun or more (out of scope)")
    return total


def _parse_sen_part(words):
    if not words:
        raise ParseError("BAD_SEN", "missing sen amount before 'sen'")
    if words == ["nol"]:
        raise ParseError("BAD_SEN", "'nol sen' is not a sen amount")
    tok = _Tokens(" ".join(words))
    value = _parse_group(tok)
    if tok.peek() is not None:
        raise tok.error("BAD_GRAMMAR",
                        "unexpected word %r in sen amount" % (tok.peek(),))
    if value > 99:
        raise ParseError("BAD_SEN", "sen amount must be 1-99")
    return value


def parse_words(text, require_rupiah=False):
    text = guard_input(text)
    if not text.strip(" \t"):
        raise ParseError("EMPTY", "empty amount")
    for i, ch in enumerate(text):
        if not (ch.isalpha() or ch in " \t-"):
            raise ParseError("BAD_CHARACTER",
                             "unexpected character %r" % ch, i)
    if text.strip().startswith("-") or text.strip().endswith("-") \
            or "--" in text or " - " in text:
        raise ParseError("BAD_CHARACTER", "misplaced hyphen")
    words = text.replace("-", " ").lower().split()
    for word in words:
        if word not in VOCAB:
            found = re.search(r"(?<![a-z])" + re.escape(word)
                              + r"(?![a-z])", text.lower())
            raise ParseError("UNKNOWN_WORD",
                             "unknown word %r" % word,
                             found.start() if found else None)
    if words.count("rupiah") > 1:
        raise ParseError("BAD_GRAMMAR", "'rupiah' appears more than once")
    if words.count("sen") > 1:
        raise ParseError("BAD_GRAMMAR", "'sen' appears more than once")

    sen = 0
    if "rupiah" in words:
        idx = words.index("rupiah")
        rupiah_words, rest = words[:idx], words[idx + 1:]
        if rest:
            if rest[-1] != "sen":
                raise ParseError(
                    "BAD_GRAMMAR",
                    "only a sen amount may follow 'rupiah'")
            sen = _parse_sen_part(rest[:-1])
        if rupiah_words == ["nol"] and rest:
            raise ParseError(
                "BAD_GRAMMAR",
                "sen-only amounts are written without 'nol rupiah'")
        if not rupiah_words:
            raise ParseError("BAD_GRAMMAR",
                             "missing amount before 'rupiah'")
        rupiah = _parse_rupiah_part(_Tokens(" ".join(rupiah_words)))
    elif words[-1] == "sen":
        sen_words = words[:-1]
        if not sen_words:
            raise ParseError("BAD_GRAMMAR", "missing amount before 'sen'")
        if any(w in SCALES or w == "seribu" for w in sen_words):
            raise ParseError(
                "BAD_GRAMMAR",
                "sen amount needs 'rupiah' before it when the rupiah "
                "part is non-zero")
        sen = _parse_sen_part(sen_words)
        rupiah = 0
    else:
        if "sen" in words:
            raise ParseError("BAD_GRAMMAR", "'sen' must end the amount")
        rupiah = _parse_rupiah_part(_Tokens(" ".join(words)))
        if require_rupiah and rupiah == 0:
            raise ParseError(
                "BAD_GRAMMAR",
                "'rupiah' suffix is required in check mode")
        if require_rupiah and rupiah > 0:
            raise ParseError(
                "BAD_GRAMMAR",
                "'rupiah' suffix is required in check mode")
    return rupiah * 100 + sen
