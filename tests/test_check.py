"""Check-mode tables: match, mismatch, shape errors. From SPEC.md."""
import unittest

from terbilangguard import ParseError, check_line

MATCH = [
    "Rp1.500.000,00 (satu juta lima ratus ribu rupiah)",
    "Rp0,50 (lima puluh sen)",
    "Rp0,00 (nol rupiah)",
    "1.000 (seribu rupiah)",
    "Rp1.000,- (seribu rupiah)",
    "Rp1.000,50 (seribu rupiah lima puluh sen)",
]

# (line, digits_sen, words_sen)
MISMATCH = [
    ("Rp1.500.000,00 (satu juta empat ratus ribu rupiah)",
     150000000, 140000000),
    ("Rp1.000,50 (seribu rupiah)", 100050, 100000),
    ("Rp1.000,- (seribu rupiah lima puluh sen)", 100000, 100050),
    ("Rp2.000 (seribu rupiah)", 200000, 100000),
]

BAD_SHAPE = [
    "Rp1.000 seribu rupiah",
    "(seribu rupiah) Rp1.000",
    "Total: Rp1.000 (seribu rupiah)",
    "Rp1.000 (seribu rupiah) terima kasih",
    "Rp1.000 ()",
    "Rp1.000 (seribu)",          # rupiah required in check mode
    "",
]


class TestCheck(unittest.TestCase):
    def test_matches(self):
        for line in MATCH:
            with self.subTest(line=line):
                result = check_line(line)
                self.assertEqual(result["status"], "MATCH")
                self.assertEqual(result["difference_sen"], 0)

    def test_mismatches_report_both_values_and_difference(self):
        for line, digits, words in MISMATCH:
            with self.subTest(line=line):
                result = check_line(line)
                self.assertEqual(result["status"], "MISMATCH")
                self.assertEqual(result["digits_sen"], digits)
                self.assertEqual(result["words_sen"], words)
                self.assertEqual(result["difference_sen"], digits - words)

    def test_bad_shape_is_parse_error(self):
        for line in BAD_SHAPE:
            with self.subTest(line=line):
                with self.assertRaises(ParseError):
                    check_line(line)

    def test_digit_side_error_propagates_named(self):
        with self.assertRaises(ParseError) as ctx:
            check_line("Rp1,000 (seribu rupiah)")
        self.assertEqual(ctx.exception.code, "AMBIGUOUS_FORMAT")


if __name__ == "__main__":
    unittest.main()
