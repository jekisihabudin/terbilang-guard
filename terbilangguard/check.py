"""Check mode: digits and terbilang on one line must agree exactly."""
import re

from .digits import parse_digits
from .errors import ParseError, guard_input
from .words import parse_words

_SHAPE = re.compile(r"^\s*(?P<digits>.+?)\s*\((?P<words>[^()]*)\)\s*$")


def format_sen(sen):
    """Format integer sen as Indonesian digits, e.g. Rp1.500.000,50."""
    sign = "-" if sen < 0 else ""
    rupiah, rest = divmod(abs(sen), 100)
    grouped = f"{rupiah:,}".replace(",", ".")
    return f"{sign}Rp{grouped},{rest:02d}"


def check_line(text):
    text = guard_input(text)
    if not text.strip(" \t"):
        raise ParseError("EMPTY", "empty amount")
    match = _SHAPE.match(text)
    if not match:
        raise ParseError(
            "BAD_SHAPE",
            "expected exactly '<digits> (<terbilang>)', nothing else")
    digits_text = match.group("digits").strip()
    words_text = match.group("words").strip()
    if not digits_text:
        raise ParseError(
            "BAD_SHAPE",
            "expected exactly '<digits> (<terbilang>)', nothing else")
    if not words_text:
        raise ParseError("BAD_SHAPE", "empty terbilang in parentheses")
    if not (digits_text[0].isdigit() or digits_text[:2].lower() == "rp"):
        raise ParseError(
            "BAD_SHAPE",
            "line must start with the digit amount, no surrounding text")
    try:
        digits_sen = parse_digits(digits_text)
    except ParseError as exc:
        if exc.position is not None:
            exc.position += text.index(digits_text)
        raise
    try:
        words_sen = parse_words(words_text, require_rupiah=True)
    except ParseError as exc:
        if exc.position is not None:
            exc.position += text.index("(") + 1 \
                + match.group("words").index(words_text)
        raise
    difference = digits_sen - words_sen
    return {
        "status": "MATCH" if difference == 0 else "MISMATCH",
        "digits_sen": digits_sen,
        "words_sen": words_sen,
        "difference_sen": difference,
        "digits": format_sen(digits_sen),
        "words_value": format_sen(words_sen),
        "difference": format_sen(difference),
    }
