"""Hostile input: wrong input fails loudly, never with a stack trace."""
import io
import json
import random
import unittest
from contextlib import redirect_stdout

from terbilangguard import ParseError, check_line, parse_digits, parse_words
from terbilangguard.cli import main

HOSTILE = [
    "", " ", "\x00", "\x1b[31mRp1.000", "Rp1.000\u200b(seribu rupiah)",
    "💰1.000 (seribu rupiah)", "Rp١.٠٠٠ (seribu rupiah)",
    "Rp1.000 (seribu rupiah))", "((Rp1.000 (seribu rupiah)",
    "Rp" + "9" * 600, "satu " * 300, "Rp1.000 (" + "satu " * 200 + ")",
    "Rp1.000 (SERIBU RUPIAH)extra", "\tRp1.000\t(seribu rupiah)\t",
    "Rp1.000 (seribu\u00a0rupiah)", "Rp\u00a01.000 (seribu rupiah)",
]


class TestHostile(unittest.TestCase):
    def test_hostile_inputs_never_crash(self):
        for text in HOSTILE:
            for fn in (check_line, parse_digits, parse_words):
                with self.subTest(text=text[:30], fn=fn.__name__):
                    try:
                        fn(text)
                    except ParseError:
                        pass  # named failure is the correct outcome

    def test_nbsp_is_normalised_not_rejected(self):
        result = check_line("Rp1.000 (seribu\u00a0rupiah)")
        self.assertEqual(result["status"], "MATCH")

    def test_cli_never_prints_traceback(self):
        for text in HOSTILE:
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["check", text])
            self.assertIn(code, (0, 2, 3))
            self.assertNotIn("Traceback", out.getvalue())


class TestFuzz(unittest.TestCase):
    def test_seeded_mutations_always_named_result(self):
        rng = random.Random(20261219)
        seeds = [
            "Rp1.500.000,00 (satu juta lima ratus ribu rupiah)",
            "Rp0,50 (lima puluh sen)",
            "Rp999.999 (sembilan ratus sembilan puluh sembilan ribu "
            "sembilan ratus sembilan puluh sembilan rupiah)",
        ]
        alphabet = "0123456789.,()-Rp satujiklmben"
        for _ in range(3000):
            text = list(rng.choice(seeds))
            for _ in range(rng.randint(1, 4)):
                op = rng.random()
                if not text:
                    break
                i = rng.randrange(len(text))
                if op < 0.4:
                    text[i] = rng.choice(alphabet)
                elif op < 0.7:
                    text.insert(i, rng.choice(alphabet))
                else:
                    del text[i]
            try:
                result = check_line("".join(text))
                self.assertIn(result["status"], ("MATCH", "MISMATCH"))
                self.assertEqual(
                    result["difference_sen"],
                    result["digits_sen"] - result["words_sen"])
            except ParseError as exc:
                self.assertTrue(exc.code)
                self.assertTrue(exc.message)

    def test_round_trip_against_independent_table(self):
        # Independent table: digit string -> words, written by hand.
        table = [
            ("Rp0,00", "nol rupiah"), ("Rp11,00", "sebelas rupiah"),
            ("Rp101,00", "seratus satu rupiah"),
            ("Rp1.001,00", "seribu satu rupiah"),
            ("Rp12.345,67", "dua belas ribu tiga ratus empat puluh "
                            "lima rupiah enam puluh tujuh sen"),
            ("Rp1.000.000,00", "satu juta rupiah"),
        ]
        for digits, words in table:
            with self.subTest(digits=digits):
                result = check_line("%s (%s)" % (digits, words))
                self.assertEqual(result["status"], "MATCH")


class TestCli(unittest.TestCase):
    def run_cli(self, argv, stdin=""):
        out = io.StringIO()
        import sys
        old = sys.stdin
        sys.stdin = io.StringIO(stdin)
        try:
            with redirect_stdout(out):
                code = main(argv)
        finally:
            sys.stdin = old
        return code, out.getvalue()

    def test_exit_codes(self):
        self.assertEqual(self.run_cli(
            ["check", "Rp1.000 (seribu rupiah)"])[0], 0)
        self.assertEqual(self.run_cli(
            ["check", "Rp2.000 (seribu rupiah)"])[0], 2)
        self.assertEqual(self.run_cli(["digits", "1,500.00"])[0], 3)
        with self.assertRaises(SystemExit) as ctx:
            self.run_cli(["check"])
        self.assertEqual(ctx.exception.code, 64)

    def test_json_output(self):
        code, out = self.run_cli(
            ["check", "--json", "Rp1.000 (seribu rupiah)"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["status"], "MATCH")

    def test_batch_one_json_per_line(self):
        code, out = self.run_cli(
            ["check", "--batch"],
            stdin="Rp1.000 (seribu rupiah)\nRp2.000 (seribu rupiah)\n")
        lines = [json.loads(x) for x in out.strip().splitlines()]
        self.assertEqual([x["status"] for x in lines],
                         ["MATCH", "MISMATCH"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()


class TestCheckerRegressions(unittest.TestCase):
    """Bugs found by the independent checker agent, 19 Dec 2026."""

    def test_whitespace_only_digits_part_is_bad_shape_not_crash(self):
        for line in (" (seribu rupiah)", "\t(seribu rupiah)",
                     "\u00a0(seribu rupiah)"):
            with self.subTest(line=line):
                with self.assertRaises(ParseError) as ctx:
                    check_line(line)
                self.assertEqual(ctx.exception.code, "BAD_SHAPE")

    def test_batch_accepts_crlf_line_endings(self):
        code, out = TestCli().run_cli(
            ["check", "--batch"],
            stdin="Rp1.000 (seribu rupiah)\r\n"
                  "Rp2.000 (dua ribu rupiah)\r\n")
        self.assertEqual(code, 0)
        self.assertEqual(len(out.strip().splitlines()), 2)

    def test_batch_blank_line_still_emits_one_json(self):
        code, out = TestCli().run_cli(
            ["check", "--batch"],
            stdin="Rp1.000 (seribu rupiah)\n\n")
        self.assertEqual(len(out.strip().splitlines()), 2)
        self.assertEqual(code, 3)

    def test_nol_rupiah_with_sen_rejected(self):
        with self.assertRaises(ParseError):
            parse_words("nol rupiah lima puluh sen")

    def test_nol_without_rupiah_rejected_in_check_mode(self):
        with self.assertRaises(ParseError):
            check_line("Rp0 (nol)")

    def test_hyphen_led_amount_is_parse_error_not_usage(self):
        code, _ = TestCli().run_cli(["words", "-satu"])
        self.assertEqual(code, 3)

    def test_standalone_hyphen_rejected(self):
        with self.assertRaises(ParseError):
            parse_words("satu - juta")

    def test_c1_control_rejected(self):
        with self.assertRaises(ParseError):
            check_line("\u0085Rp1.000 (seribu rupiah)")


class TestCheckerRegressions20Dec(unittest.TestCase):
    """Bugs found by two independent checker agents, 20 Dec 2026."""

    def test_flag_shaped_amount_after_separator_is_parse_error(self):
        for amount in ("--json", "--batch", "--", "-h", "--unknown"):
            with self.subTest(amount=amount):
                code, _ = TestCli().run_cli(["words", "--", amount])
                self.assertEqual(code, 3)

    def test_unknown_flag_and_extra_amount_are_usage_errors(self):
        for argv in (["check", "--unknown"],
                     ["check", "Rp1.000 (seribu rupiah)", "--unknown"],
                     ["check", "a", "b"], ["words", "--json"]):
            with self.subTest(argv=argv):
                with self.assertRaises(SystemExit) as ctx:
                    TestCli().run_cli(argv)
                self.assertEqual(ctx.exception.code, 64)

    def test_error_positions_are_exact(self):
        cases = [
            (parse_words, "satu rupiah dua puluh puluh sen", 22),
            (parse_words, "satu  juta  dua  juta", 17),
            (parse_words, "  satu ratus", 2),
            (check_line, "Rp1.000 (seribu rupiah dua puluh puluh sen)", 33),
        ]
        for fn, text, position in cases:
            with self.subTest(text=text):
                with self.assertRaises(ParseError) as ctx:
                    fn(text)
                self.assertEqual(ctx.exception.position, position)

    def test_hyphen_only_between_two_letters(self):
        self.assertEqual(parse_words("satu-juta"), 100_000_000)
        for text in ("satu - juta", "satu -juta", "satu- juta",
                     "satu--juta", "-satu", "satu-"):
            with self.subTest(text=text):
                with self.assertRaises(ParseError):
                    parse_words(text)

    def test_unicode_space_rejected_in_every_mode(self):
        for fn, text in ((check_line, "\u2003Rp1.000 (seribu rupiah)"),
                         (parse_digits, "\u20031.000"),
                         (parse_words, "satu\u2003juta")):
            with self.subTest(fn=fn.__name__):
                with self.assertRaises(ParseError) as ctx:
                    fn(text)
                self.assertEqual(ctx.exception.code, "BAD_CHARACTER")

    def test_batch_stray_cr_and_mixed_exit_code(self):
        code, out = TestCli().run_cli(
            ["check", "--batch"],
            stdin="Rp1.000 (seribu rupiah)\r\r\n")
        self.assertEqual(code, 3)
        self.assertEqual(json.loads(out)["error_code"], "BAD_CHARACTER")
        code, out = TestCli().run_cli(
            ["check", "--batch"],
            stdin="Rp2.000 (seribu rupiah)\nnot an amount\n")
        self.assertEqual(code, 3)  # parse error beats mismatch
        self.assertEqual(len(out.strip().splitlines()), 2)

    def test_batch_binary_stdin_never_tracebacks(self):
        import os
        import subprocess
        import sys
        env = dict(os.environ, PYTHONIOENCODING="utf-8:strict")
        proc = subprocess.run(
            [sys.executable, "-m", "terbilangguard", "check", "--batch"],
            input=b"\xff\xfe bad\nRp1.000 (seribu rupiah)\n",
            capture_output=True, env=env)
        self.assertEqual(proc.returncode, 3)
        self.assertNotIn(b"Traceback", proc.stderr)
        lines = [json.loads(x) for x in proc.stdout.splitlines()]
        self.assertEqual(lines[0]["error_code"], "BAD_CHARACTER")
        self.assertEqual(lines[1]["status"], "MATCH")

    def test_broken_pipe_never_tracebacks(self):
        import subprocess
        import sys
        proc = subprocess.run(
            "set -o pipefail; %s -m terbilangguard check --batch "
            "< examples.txt | head -c 0" % sys.executable,
            shell=True, executable="/bin/bash", capture_output=True)
        self.assertEqual(proc.returncode, 0)
        self.assertNotIn(b"BrokenPipe", proc.stderr)
        self.assertNotIn(b"Traceback", proc.stderr)
