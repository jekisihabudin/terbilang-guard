"""Known-value tables for the digit grammar, written from SPEC.md."""
import unittest

from terbilangguard import ParseError, parse_digits

# (input, exact value in sen)
VALID = [
    ("0", 0), ("0,00", 0), ("0,50", 50), ("0,01", 1), ("9", 900),
    ("10", 1000), ("99", 9900), ("100", 10000), ("999", 99900),
    ("1.000", 100000), ("1.001", 100100), ("1.500.000", 150000000),
    ("Rp1.500.000,00", 150000000), ("Rp.1.500.000", 150000000),
    ("rp1.000", 100000), ("RP 1.000", 100000), ("Rp 1.000", 100000),
    ("1500000", 150000000), ("1.000,-", 100000), ("1.000,99", 100099),
    ("999.999", 99999900), ("1.000.000.000", 100000000000),
    ("999.999.999.999.999,99", 99999999999999999),
    (" 1.000 ", 100000), ("Rp0,50", 50),
]

# (input, expected error code)
INVALID = [
    ("", "EMPTY"), ("   ", "EMPTY"),
    ("1,500.00", "AMBIGUOUS_FORMAT"), ("1,500", "AMBIGUOUS_FORMAT"),
    ("12,345,678", "AMBIGUOUS_FORMAT"),
    ("1.00", "BAD_GROUPING"), ("1.0000", "BAD_GROUPING"),
    ("1234.567", "BAD_GROUPING"), ("1..000", "BAD_GROUPING"),
    (".1000", "BAD_GROUPING"), ("1.000.", "BAD_GROUPING"),
    ("1.000,5", "BAD_SEN"), ("1.000,500", "BAD_SEN"),
    ("1.000,", "BAD_SEN"), ("1.000,-5", "BAD_SEN"),
    ("00", "LEADING_ZERO"), ("01.000", "LEADING_ZERO"),
    ("007", "LEADING_ZERO"),
    ("-1.000", "BAD_CHARACTER"), ("+1.000", "BAD_CHARACTER"),
    ("1e6", "BAD_CHARACTER"), ("1 000", "BAD_CHARACTER"),
    ("Rp  1.000", "BAD_PREFIX"), ("Rupiah1.000", "BAD_PREFIX"),
    ("$1.000", "BAD_CHARACTER"), ("1.000 rupiah", "BAD_CHARACTER"),
    ("1.000.000.000.000.000", "OVERFLOW"),
    ("999.999.999.999.999,99" + "9", "BAD_SEN"),
    ("1000000000000000", "OVERFLOW"),
    ("1.000\x00", "BAD_CHARACTER"), ("1.000\u200b", "BAD_CHARACTER"),
    ("abc", "BAD_CHARACTER"), ("Rp", "EMPTY"),
]


class TestDigitsValid(unittest.TestCase):
    def test_known_values(self):
        for text, sen in VALID:
            with self.subTest(text=text):
                self.assertEqual(parse_digits(text), sen)

    def test_returns_int_sen_never_float(self):
        self.assertIsInstance(parse_digits("1.000,50"), int)


class TestDigitsInvalid(unittest.TestCase):
    def test_named_errors(self):
        for text, code in INVALID:
            with self.subTest(text=text):
                with self.assertRaises(ParseError) as ctx:
                    parse_digits(text)
                self.assertEqual(ctx.exception.code, code)

    def test_rejects_en_us_grouping_instead_of_guessing(self):
        with self.assertRaises(ParseError) as ctx:
            parse_digits("1,500.00")
        self.assertEqual(ctx.exception.code, "AMBIGUOUS_FORMAT")

    def test_too_long_rejected_before_parsing(self):
        with self.assertRaises(ParseError) as ctx:
            parse_digits("1" * 501)
        self.assertEqual(ctx.exception.code, "TOO_LONG")

    def test_error_carries_position(self):
        with self.assertRaises(ParseError) as ctx:
            parse_digits("1.00")
        self.assertIsNotNone(ctx.exception.position)


if __name__ == "__main__":
    unittest.main()
