"""Known-value tables for the terbilang grammar, written from SPEC.md."""
import unittest

from terbilangguard import ParseError, parse_words

VALID = [
    ("nol", 0), ("nol rupiah", 0), ("satu", 100), ("sembilan", 900),
    ("sepuluh", 1000), ("sebelas", 1100), ("dua belas", 1200),
    ("sembilan belas", 1900), ("dua puluh", 2000),
    ("dua puluh satu", 2100), ("sembilan puluh sembilan", 9900),
    ("seratus", 10000), ("seratus satu", 10100),
    ("seratus sepuluh", 11000), ("dua ratus", 20000),
    ("sembilan ratus sembilan puluh sembilan", 99900),
    ("seribu", 100000), ("satu ribu", 100000),
    ("seribu satu", 100100), ("dua ribu dua puluh lima", 202500),
    ("satu juta lima ratus ribu", 150000000),
    ("satu juta lima ratus ribu rupiah", 150000000),
    ("satu miliar", 100000000000), ("satu triliun", 100000000000000),
    ("sembilan ratus sembilan puluh sembilan triliun "
     "sembilan ratus sembilan puluh sembilan miliar "
     "sembilan ratus sembilan puluh sembilan juta "
     "sembilan ratus sembilan puluh sembilan ribu "
     "sembilan ratus sembilan puluh sembilan rupiah "
     "sembilan puluh sembilan sen", 99999999999999999),
    ("lima puluh sen", 50), ("satu sen", 1),
    ("satu juta rupiah lima puluh sen", 100000050),
    ("SATU JUTA", 100000000), ("satu-juta", 100000000),
    ("  satu   juta  ", 100000000),
]

INVALID = [
    ("", "EMPTY"), ("   ", "EMPTY"),
    ("sejuta", "UNKNOWN_WORD"), ("semiliar", "UNKNOWN_WORD"),
    ("setriliun", "UNKNOWN_WORD"), ("dollar", "UNKNOWN_WORD"),
    ("satu ratus", "BAD_GRAMMAR"), ("satu puluh", "BAD_GRAMMAR"),
    ("satu belas", "BAD_GRAMMAR"), ("satu satu", "BAD_GRAMMAR"),
    ("dua puluh puluh", "BAD_GRAMMAR"), ("belas", "BAD_GRAMMAR"),
    ("puluh", "BAD_GRAMMAR"), ("ratus", "BAD_GRAMMAR"),
    ("ribu", "BAD_GRAMMAR"), ("juta", "BAD_GRAMMAR"),
    ("nol ribu", "BAD_GRAMMAR"), ("satu nol", "BAD_GRAMMAR"),
    ("nol sen", "BAD_SEN"), ("seratus sen", "BAD_SEN"),
    ("satu juta lima puluh sen", "BAD_GRAMMAR"),
    ("satu ribu dua ribu", "REPEATED_SCALE"),
    ("satu juta dua juta", "REPEATED_SCALE"),
    ("satu ribu satu juta", "SCALE_OUT_OF_ORDER"),
    ("satu juta satu miliar", "SCALE_OUT_OF_ORDER"),
    ("seribu ribu", "REPEATED_SCALE"),
    ("satu juta rupiah rupiah", "BAD_GRAMMAR"),
    ("rupiah", "BAD_GRAMMAR"), ("sen", "BAD_GRAMMAR"),
    ("satu juta sen", "BAD_GRAMMAR"),
    ("-satu", "BAD_CHARACTER"), ("satu!", "BAD_CHARACTER"),
    ("satu 1", "BAD_CHARACTER"),
]


class TestWordsValid(unittest.TestCase):
    def test_known_values(self):
        for text, sen in VALID:
            with self.subTest(text=text):
                self.assertEqual(parse_words(text), sen)


class TestWordsInvalid(unittest.TestCase):
    def test_named_errors(self):
        for text, code in INVALID:
            with self.subTest(text=text):
                with self.assertRaises(ParseError) as ctx:
                    parse_words(text)
                self.assertEqual(ctx.exception.code, code)

    def test_unknown_word_is_named(self):
        with self.assertRaises(ParseError) as ctx:
            parse_words("satu dollar")
        self.assertIn("dollar", ctx.exception.message)

    def test_too_long_rejected(self):
        with self.assertRaises(ParseError) as ctx:
            parse_words("satu " * 200)
        self.assertEqual(ctx.exception.code, "TOO_LONG")


if __name__ == "__main__":
    unittest.main()
