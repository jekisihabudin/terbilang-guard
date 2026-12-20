# TerbilangGuard

**Discipline: Precision** — Code Olympics Winter Championship 2026, solo entry.

Indonesian receipts and cheques write every amount twice: in digits and
in words (*terbilang*). `Rp1.500.000,00 (satu juta lima ratus ribu
rupiah)` means 1,500,000 rupiah. If the digits and the words disagree,
the amount may have been altered — that mismatch is exactly how receipt
fraud works. TerbilangGuard parses both sides exactly and refuses
loudly when they disagree, or when the input is ambiguous.

```
$ python3 -m terbilangguard check "Rp1.500.000,00 (satu juta lima ratus ribu rupiah)"
MATCH Rp1.500.000,00

$ python3 -m terbilangguard check "Rp1.500.000,00 (satu juta empat ratus ribu rupiah)"
MISMATCH digits=Rp1.500.000,00 words=Rp1.400.000,00 difference=Rp100.000,00

$ python3 -m terbilangguard check "Rp1,500.00 (seribu lima ratus rupiah)"
PARSE ERROR AMBIGUOUS_FORMAT: comma before dot looks like en-US format (1,500.00); refusing to guess at position 3
```

## Run it

Python 3, standard library only — nothing to install, no network.

```bash
python3 -m terbilangguard check  "Rp1.000,50 (seribu rupiah lima puluh sen)"
python3 -m terbilangguard digits "Rp1.500.000,00"
python3 -m terbilangguard words  "satu juta lima ratus ribu rupiah"
python3 -m terbilangguard check --json "Rp1.000 (seribu rupiah)"
python3 -m terbilangguard check --batch < examples.txt   # one JSON per line
```

Exit codes: `0` match/ok, `2` mismatch, `3` parse error, `64` usage error.
An amount that itself looks like a flag goes after `--`
(`python3 -m terbilangguard words -- --json` → parse error, exit 3);
an unknown `--flag` is a usage error, never silently treated as an amount.

Demo video: https://youtu.be/iGoefLD29JA (recorded 19 Dec at 30 tests;
the suite has since grown with checker-agent regression tests — the
one command above always runs the current suite).

## Test it (one command)

```bash
python3 -m unittest discover -v
```

## Design decisions

The full grammar was locked in [SPEC.md](SPEC.md) **before** any code,
and the test tables were written from the spec, not from program output.
The decisions that matter:

- **Ambiguity is an error, never a guess.** Indonesian format uses `.`
  for thousands and `,` for decimals. en-US input (`1,500.00`) is
  rejected as `AMBIGUOUS_FORMAT`, never silently reinterpreted.
- **Exact integer sen arithmetic.** No floats anywhere; values are
  integer sen (1 rupiah = 100 sen) end to end.
- **Standard terbilang forms only.** `seratus`, `seribu`, `sebelas`,
  `sepuluh` accepted; `sejuta`, `satu ratus`, `satu puluh` rejected —
  each decision named in the spec and proven by a test. `satu ribu` is
  accepted because it is common on real receipts.
- **Scales strictly descend** `triliun > miliar > juta > ribu`, each at
  most once; repeats and ascending scales are named errors.
- **Hostile input fails loudly.** 500-character cap before parsing,
  control/zero-width/bidi and non-ASCII-space characters rejected in
  every mode, NBSP normalised, cap just under 1 kuadriliun
  (`999.999.999.999.999,99`), overflow is an error, never wraparound.
  Batch stdin is decoded UTF-8 strictly per line, so binary input is a
  named error under any locale. No input produces a stack trace, and
  error positions are exact indices into the original input.
- **Whole line or nothing.** Check mode requires exactly
  `<digits> (<words>)`; surrounding receipt text is a parse error.
- **Out of scope, stated plainly:** other currencies, English words,
  OCR, negative amounts, amounts ≥ 1 kuadriliun.

## Claims → tests

Behavioural claims above are proven by named tests (the table below);
untested claims are a Precision losing condition. Process claims
(spec-before-code, AI use) are proven by the commit history and the
disclosure below, not by tests.

| Claim | Test |
|---|---|
| Known digit values parse exactly | `tests/test_digits.py::test_known_values` |
| en-US grouping rejected, not guessed | `test_rejects_en_us_grouping_instead_of_guessing` |
| Bad grouping / sen / leading zeros named | `tests/test_digits.py::test_named_errors` |
| Overflow and length cap enforced | `test_named_errors`, `test_too_long_rejected_before_parsing` |
| Known terbilang values parse exactly | `tests/test_words.py::test_known_values` |
| `sejuta`, `satu ratus` etc. rejected | `tests/test_words.py::test_named_errors` |
| Repeated / ascending scales named | `tests/test_words.py::test_named_errors` |
| Unknown word named in the error | `test_unknown_word_is_named` |
| Match, mismatch + difference reported | `tests/test_check.py` (all) |
| Bad line shape is a parse error | `test_bad_shape_is_parse_error` |
| Hostile input never crashes / no traceback | `tests/test_hostile.py::TestHostile` |
| 3,000 seeded mutations always named result | `test_seeded_mutations_always_named_result` |
| Round-trip vs hand-written table | `test_round_trip_against_independent_table` |
| Exit codes 0/2/3/64, JSON, batch | `tests/test_hostile.py::TestCli` |
| Flag-shaped amount after `--`, unknown flag = usage | `test_flag_shaped_amount_after_separator_is_parse_error`, `test_unknown_flag_and_extra_amount_are_usage_errors` |
| Error positions exact (spaces, sen part, check mode) | `test_error_positions_are_exact` |
| Hyphen only between two letters | `test_hyphen_only_between_two_letters` |
| Unicode space rejected in every mode | `test_unicode_space_rejected_in_every_mode` |
| Binary batch stdin / broken pipe: no traceback | `test_batch_binary_stdin_never_tracebacks`, `test_broken_pipe_never_tracebacks` |

## Layout

```
terbilangguard/
  errors.py   structured ParseError (code, message, position), input guard
  digits.py   Indonesian digit grammar
  words.py    terbilang grammar
  check.py    digits-vs-words comparison, sen formatting
  cli.py      thin CLI: modes, --json, --batch, exit codes
tests/        known-value tables + hostile/fuzz, split by concern
SPEC.md       grammar locked before coding
examples.txt  sample lines for --batch (match, mismatch, parse error)
```

## AI use disclosure

AI tools were used to help write the spec, code, tests and this README
during the official build window, under the entrant's direction. The
grammar decisions are the entrant's own language; every rule in
SPEC.md can be explained and defended by the entrant, and the test
tables were written from the spec before the parsers existed (see
commit history).

## Licence

MIT — see [LICENSE](LICENSE).
