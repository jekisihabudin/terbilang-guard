# TerbilangGuard — Specification (locked before coding, 19 Dec 2026)

Precision discipline, Code Olympics Winter 2026. All decisions below are
locked here first; the test tables are written from this spec, not from
program output. Where Indonesian usage allows two forms, this spec picks
one behaviour and a named test proves it. Ambiguity is an error, never a
guess.

## Problem

Indonesian receipts and cheques write an amount twice: digits and words
(*terbilang*), e.g. `Rp1.500.000,00 (satu juta lima ratus ribu rupiah)`.
If the two disagree, the amount may have been altered. TerbilangGuard
parses both sides exactly (integer sen arithmetic, no floats) and reports
MATCH, MISMATCH (both values + difference), or a named PARSE ERROR.

## Modes

- `check "<digits> (<words>)"` — whole line must be exactly that shape.
- `digits "<digits>"` — parse Indonesian digit format only.
- `words "<words>"` — parse terbilang only.
- `--json` on any mode; `--batch` reads stdin, one amount per line,
  one JSON result per line (mode still required).
- Exit codes: 0 ok/match, 2 mismatch, 3 parse error, 64 usage error.
  Batch: 0 if every line ok/match, else 2 if any mismatch and no parse
  error, else 3. No stack trace on any input, ever.
- CLI arguments: `--json`/`--batch` are flags before `--`; everything
  after the first `--` is positional, so a flag-shaped amount is passed
  as `words -- --json` and fails as a parse error, never swallowed.
  An unknown `--flag` is a usage error. Batch stdin is decoded UTF-8
  strictly per line (binary input = BAD_CHARACTER under any locale),
  over-long lines are drained in bounded chunks, and exactly one line
  ending (LF or CRLF) is stripped per line.

## Digit grammar (Indonesian format)

- Optional prefix `Rp` or `Rp.` (case-insensitive), optionally followed
  by exactly one space. `Rp  1.000` (two spaces) is an error.
- `.` is the thousands separator: head group 1–3 digits, then groups of
  exactly 3. Ungrouped plain digits (`1500000`) are also accepted.
- `,` is the decimal separator: exactly 2 sen digits, or `,-` meaning
  `,00`. One sen digit (`1.000,5`) is an error, not a guess.
- en-US format (`1,500.00`, `1,500`) is rejected as AMBIGUOUS_FORMAT,
  never silently reinterpreted.
- No sign, no exponent, no leading zeros except the value zero itself
  (`0`, `0,50` ok; `00`, `01.000` errors), no internal spaces.
- NBSP is normalised to a space; zero-width, control, bidi-control and
  every other Unicode space are rejected, in every mode alike. Input longer than 500 characters is rejected before parsing.
- Cap: max `999.999.999.999.999,99` (just under 1 kuadriliun). Above is
  OVERFLOW, never wraparound.

## Word grammar (terbilang)

- Units `satu`..`sembilan`; `sepuluh`, `sebelas`, `X belas` (X = dua..
  sembilan), `X puluh [unit]` (X = dua..sembilan), `seratus`,
  `X ratus` (X = dua..sembilan). A group is 1–999.
- Scales strictly descending `triliun > miliar > juta > ribu`, each at
  most once, group before a scale is 1–999. `seribu` (= satu ribu) is
  accepted; `satu ribu` is also accepted (common on receipts).
- Rejected se-/satu- forms, by decision: `sejuta`, `semiliar`,
  `setriliun`, `satu ratus`, `satu puluh`, `satu belas`. Standard forms
  only: `satu juta`, `seratus`, `sepuluh`, `sebelas`.
- `nol` only as the whole rupiah amount (`nol rupiah`, or `nol` in
  words mode). `nol ribu`, `satu nol` are errors.
- `rupiah` suffix: required in check mode when the rupiah part is
  non-zero; optional in words mode. Sen: `<words> rupiah <sen words> sen`
  — the `rupiah` before sen is required when the rupiah part is
  non-zero (`satu juta lima puluh sen` is an error). Sen-only amounts
  are written without rupiah: `Rp0,50 (lima puluh sen)` is a MATCH.
  Sen value is 1–99; `nol sen` and `seratus sen` are errors.
- `,-` on the digit side means exactly ,00, so sen words against `,-`
  are a MISMATCH (values differ), not a parse error.
- Case-insensitive; a hyphen joins two words only when it sits exactly
  between two letters (`satu-juta` ok; `satu - juta`, `satu -juta`,
  `satu--juta` are misplaced-hyphen errors); repeated whitespace
  collapsed. Unknown word = UNKNOWN_WORD naming the word and its exact
  position; all error positions are indices into the original input.
- Same cap and length limit as digits.

## Check mode shape

Whole line must be `<digits> (<words>)`. Missing parentheses, words
before digits, or extra text around the amount are parse errors
(BAD_SHAPE). Surrounding receipt text is out of scope.

## Error codes (stable)

EMPTY, TOO_LONG, BAD_CHARACTER, BAD_PREFIX, BAD_GROUPING,
AMBIGUOUS_FORMAT, BAD_SEN, LEADING_ZERO, OVERFLOW, UNKNOWN_WORD,
BAD_GRAMMAR, REPEATED_SCALE, SCALE_OUT_OF_ORDER, BAD_SHAPE, MISMATCH
(result, not parse error). Errors carry a character position where
applicable.

## Out of scope

Other currencies, English words, OCR/handwriting, amounts ≥ 1
kuadriliun, negative amounts, surrounding receipt text.
