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
    """(word, position) pairs sliced from the original text, so error
    positions stay exact through extra spaces, hyphens and the
    rupiah/sen split (never rebuilt from a normalised string)."""

    def __init__(self, pairs):
        self.words = [w for w, _ in pairs]
        self.positions = [pos for _, pos in pairs]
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


def _parse_sen_part(pairs, sen_position=None):
    if not pairs:
        raise ParseError("BAD_SEN", "missing sen amount before 'sen'",
                         sen_position)
    if [w for w, _ in pairs] == ["nol"]:
        raise ParseError("BAD_SEN", "'nol sen' is not a sen amount",
                         pairs[0][1])
    tok = _Tokens(pairs)
    value = _parse_group(tok)
    if tok.peek() is not None:
        raise tok.error("BAD_GRAMMAR",
                        "unexpected word %r in sen amount" % (tok.peek(),))
    if value > 99:
        raise ParseError("BAD_SEN", "sen amount must be 1-99",
                         pairs[0][1])
    return value


def parse_words(text, require_rupiah=False):
    text = guard_input(text)
    if not text.strip(" \t"):
        raise ParseError("EMPTY", "empty amount")
    for i, ch in enumerate(text):
        if not (ch.isalpha() or ch in " \t-"):
            raise ParseError("BAD_CHARACTER",
                             "unexpected character %r" % ch, i)
    # A hyphen is only a word joiner: exactly between two letters.
    # "satu-juta" ok; "satu - juta", "satu -juta", "satu- juta",
    # "satu--juta", "-satu", "satu-" are all misplaced, alike.
    for i, ch in enumerate(text):
        if ch == "-" and not (0 < i < len(text) - 1
                              and text[i - 1].isalpha()
                              and text[i + 1].isalpha()):
            raise ParseError("BAD_CHARACTER", "misplaced hyphen", i)
    pairs = [(m.group().lower(), m.start())
             for m in re.finditer(r"[^ \t-]+", text)]
    words = [w for w, _ in pairs]
    for word, pos in pairs:
        if word not in VOCAB:
            raise ParseError("UNKNOWN_WORD",
                             "unknown word %r" % word, pos)
    for marker in ("rupiah", "sen"):
        if words.count(marker) > 1:
            second = [pos for w, pos in pairs if w == marker][1]
            raise ParseError("BAD_GRAMMAR",
                             "%r appears more than once" % marker, second)

    sen = 0
    if "rupiah" in words:
        idx = words.index("rupiah")
        rupiah_pairs, rest = pairs[:idx], pairs[idx + 1:]
        if rest:
            if rest[-1][0] != "sen":
                raise ParseError(
                    "BAD_GRAMMAR",
                    "only a sen amount may follow 'rupiah'", rest[0][1])
            sen = _parse_sen_part(rest[:-1], rest[-1][1])
        if [w for w, _ in rupiah_pairs] == ["nol"] and rest:
            raise ParseError(
                "BAD_GRAMMAR",
                "sen-only amounts are written without 'nol rupiah'",
                rupiah_pairs[0][1])
        if not rupiah_pairs:
            raise ParseError("BAD_GRAMMAR",
                             "missing amount before 'rupiah'",
                             pairs[idx][1])
        rupiah = _parse_rupiah_part(_Tokens(rupiah_pairs))
    elif words[-1] == "sen":
        sen_pairs = pairs[:-1]
        if not sen_pairs:
            raise ParseError("BAD_GRAMMAR", "missing amount before 'sen'",
                             pairs[-1][1])
        for word, pos in sen_pairs:
            if word in SCALES or word == "seribu":
                raise ParseError(
                    "BAD_GRAMMAR",
                    "sen amount needs 'rupiah' before it when the rupiah "
                    "part is non-zero", pos)
        sen = _parse_sen_part(sen_pairs, pairs[-1][1])
        rupiah = 0
    else:
        if "sen" in words:
            raise ParseError("BAD_GRAMMAR", "'sen' must end the amount",
                             pairs[words.index("sen")][1])
        rupiah = _parse_rupiah_part(_Tokens(pairs))
        if require_rupiah:
            raise ParseError(
                "BAD_GRAMMAR",
                "'rupiah' suffix is required in check mode",
                pairs[-1][1] + len(pairs[-1][0]))
    return rupiah * 100 + sen
