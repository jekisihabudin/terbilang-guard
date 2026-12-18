"""Indonesian digit-format parser. Returns exact integer sen.

Grammar is locked in SPEC.md: '.' thousands, ',' decimal with exactly
two sen digits (or ',-'), en-US format rejected as ambiguous.
"""
import re

from .errors import MAX_RUPIAH, ParseError, guard_input

_PREFIX = re.compile(r"^[Rr][Pp](\.)?(?=[0-9 ]|$) ?")


def parse_digits(text):
    text = guard_input(text)
    stripped = text.strip(" \t")
    if not stripped:
        raise ParseError("EMPTY", "empty amount")
    offset = len(text) - len(text.lstrip(" \t"))
    body = stripped

    if body[0] in "rR":
        match = _PREFIX.match(body)
        if not match:
            raise ParseError("BAD_PREFIX",
                             "prefix must be 'Rp' or 'Rp.'", offset)
        rest = body[match.end():]
        if rest.startswith(" "):
            raise ParseError("BAD_PREFIX",
                             "at most one space after 'Rp'", offset)
        offset += match.end()
        body = rest
        if not body:
            raise ParseError("EMPTY", "no digits after 'Rp'", offset)

    for i, ch in enumerate(body):
        if ch not in "0123456789.,-":
            raise ParseError("BAD_CHARACTER",
                             "unexpected character %r" % ch, offset + i)
    if body[0] == "-":
        raise ParseError("BAD_CHARACTER",
                         "negative amounts are out of scope", offset)

    sen = 0
    int_part = body
    if "," in body:
        if body.count(",") > 1:
            raise ParseError("AMBIGUOUS_FORMAT",
                             "more than one comma: not Indonesian format",
                             offset + body.index(","))
        int_part, sen_part = body.split(",")
        if "." in sen_part:
            raise ParseError(
                "AMBIGUOUS_FORMAT",
                "comma before dot looks like en-US format (1,500.00); "
                "refusing to guess", offset + body.index(","))
        if sen_part == "-":
            sen = 0
        elif sen_part.isdigit() and len(sen_part) == 2:
            sen = int(sen_part)
        elif sen_part.isdigit() and len(sen_part) == 3 \
                and "." not in int_part:
            raise ParseError(
                "AMBIGUOUS_FORMAT",
                "comma with three digits looks like en-US grouping "
                "(1,500); refusing to guess", offset + body.index(","))
        else:
            raise ParseError(
                "BAD_SEN",
                "sen part must be exactly two digits or '-'",
                offset + body.index(",") + 1)
    elif "-" in body:
        raise ParseError("BAD_SEN", "'-' is only allowed as ',-'",
                         offset + body.index("-"))

    if not int_part:
        raise ParseError("BAD_GROUPING", "no digits before comma", offset)
    if "." in int_part:
        groups = int_part.split(".")
        if not (1 <= len(groups[0]) <= 3) or not groups[0].isdigit() \
                or any(len(g) != 3 or not g.isdigit() for g in groups[1:]):
            raise ParseError(
                "BAD_GROUPING",
                "thousands groups must be a 1-3 digit head then "
                "groups of exactly 3", offset)
        digits = "".join(groups)
    else:
        if not int_part.isdigit():
            raise ParseError("BAD_GROUPING", "malformed digits", offset)
        digits = int_part

    if len(digits) > 1 and digits[0] == "0":
        raise ParseError("LEADING_ZERO",
                         "leading zeros are not allowed", offset)
    rupiah = int(digits)
    if rupiah > MAX_RUPIAH:
        raise ParseError("OVERFLOW",
                         "amount is 1 kuadriliun or more (out of scope)",
                         offset)
    return rupiah * 100 + sen
