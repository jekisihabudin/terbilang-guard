"""Thin CLI. Exit codes: 0 ok/match, 2 mismatch, 3 parse error, 64 usage.

Argument rules (locked in SPEC.md): ``--json``/``--batch`` are flags
wherever they appear before ``--``; everything after the first ``--``
is positional, so an amount that itself looks like a flag is passed as
``words -- --json`` and is a parse error (exit 3), never swallowed.
An unknown ``--flag`` is a usage error (exit 64), never an amount.
A hyphen-led amount such as ``-satu`` is a parse error, not usage.
Batch stdin is read as bytes and decoded UTF-8 strictly per line, so
binary input is a named BAD_CHARACTER result under any locale or
PYTHONIOENCODING setting -- never a UnicodeDecodeError traceback.
"""
import argparse
import json
import os
import sys

from .check import check_line, format_sen
from .digits import parse_digits
from .errors import MAX_INPUT_LENGTH, ParseError
from .words import parse_words

EXIT_OK, EXIT_MISMATCH, EXIT_PARSE, EXIT_USAGE = 0, 2, 3, 64
_MODES = ("check", "digits", "words")
# A valid line is at most 500 characters (<= 2000 UTF-8 bytes). Read a
# little more than that per line, then drain the rest of an over-long
# line in bounded chunks instead of loading it whole.
_LINE_READ_LIMIT = 8192


def _run_one(mode, text):
    """Return (result_dict, exit_code). Never raises on user input."""
    try:
        if mode == "check":
            result = check_line(text)
            code = EXIT_OK if result["status"] == "MATCH" else EXIT_MISMATCH
            return result, code
        sen = parse_digits(text) if mode == "digits" \
            else parse_words(text)
        return {"status": "OK", "value_sen": sen,
                "value": format_sen(sen)}, EXIT_OK
    except ParseError as exc:
        return exc.to_dict(), EXIT_PARSE
    except Exception:  # last-resort guard: judges feed hostile input
        return {"status": "PARSE_ERROR", "error_code": "BAD_GRAMMAR",
                "message": "input could not be parsed",
                "position": None}, EXIT_PARSE


def _print_human(result):
    status = result["status"]
    if status == "MATCH":
        print("MATCH %s" % result["digits"])
    elif status == "MISMATCH":
        print("MISMATCH digits=%s words=%s difference=%s"
              % (result["digits"], result["words_value"],
                 result["difference"]))
    elif status == "OK":
        print("OK %s (%d sen)" % (result["value"], result["value_sen"]))
    else:
        pos = result.get("position")
        where = " at position %d" % pos if pos is not None else ""
        print("PARSE ERROR %s: %s%s"
              % (result["error_code"], result["message"], where))


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(EXIT_USAGE, "error: %s\n" % message)


def _make_parser():
    parser = _Parser(
        prog="terbilangguard",
        description="Verify Indonesian receipt amounts: digits vs "
                    "terbilang (spelled-out words) must agree exactly. "
                    "An amount that looks like a flag goes after '--', "
                    "e.g. words -- --json")
    parser.add_argument("mode", choices=list(_MODES))
    parser.add_argument("amount", nargs="?",
                        help="the amount (omit with --batch)")
    parser.add_argument("--json", action="store_true",
                        help="machine-readable JSON output")
    parser.add_argument("--batch", action="store_true",
                        help="read stdin, one amount per line, "
                             "one JSON result per line")
    return parser


def _parse_args(parser, argv):
    """Split flags from positionals honouring '--' exactly once."""
    flags, positional, after_separator = [], [], False
    for arg in argv:
        if after_separator:
            positional.append(arg)
        elif arg == "--":
            after_separator = True
        elif arg in ("--json", "--batch"):
            if arg not in flags:
                flags.append(arg)
        elif arg in ("-h", "--help") and not positional:
            parser.print_help()
            parser.exit(EXIT_OK)
        elif arg.startswith("--"):
            parser.error("unknown option %s "
                         "(amounts starting with '--' go after '--')"
                         % arg)
        else:
            # Includes hyphen-led amounts like "-satu": positional,
            # so they reach the parser and fail as parse errors.
            positional.append(arg)
    if not positional:
        parser.error("mode is required (check, digits or words)")
    if positional[0] not in _MODES:
        parser.error("mode must be check, digits or words, got %r"
                     % positional[0])
    if len(positional) > 2:
        parser.error("expected exactly one amount, got %d"
                     % (len(positional) - 1))
    return (positional[0],
            positional[1] if len(positional) == 2 else None,
            "--json" in flags, "--batch" in flags)


def _batch_lines(stream):
    """Yield (text_or_None, error_result_or_None) per stdin line.

    Bytes are decoded UTF-8 strictly; undecodable or over-long lines
    yield a named error result instead of raising. Exactly one line
    ending (LF or CRLF) is stripped -- a stray extra CR stays in the
    line and is rejected as a control character, like anywhere else.
    """
    buffer = getattr(stream, "buffer", None)
    if buffer is None:  # text stream (tests, embedded use)
        for raw in stream:
            line = raw[:-1] if raw.endswith("\n") else raw
            if line.endswith("\r"):
                line = line[:-1]
            yield line, None
        return
    while True:
        chunk = buffer.readline(_LINE_READ_LIMIT)
        if not chunk:
            return
        if len(chunk) == _LINE_READ_LIMIT and not chunk.endswith(b"\n"):
            # Over-long line: drain to its newline in bounded chunks.
            while True:
                rest = buffer.readline(_LINE_READ_LIMIT)
                if not rest or rest.endswith(b"\n"):
                    break
            yield None, ParseError(
                "TOO_LONG",
                "input longer than %d characters" % MAX_INPUT_LENGTH
            ).to_dict()
            continue
        line = chunk[:-1] if chunk.endswith(b"\n") else chunk
        if line.endswith(b"\r"):
            line = line[:-1]
        try:
            yield line.decode("utf-8"), None
        except UnicodeDecodeError as exc:
            yield None, ParseError(
                "BAD_CHARACTER",
                "input is not valid UTF-8 text", exc.start).to_dict()


def _main(argv):
    parser = _make_parser()
    mode, amount, as_json, batch = _parse_args(
        parser, list(sys.argv[1:] if argv is None else argv))

    if batch:
        if amount is not None:
            parser.error("--batch reads amounts from stdin")
        worst = EXIT_OK
        for line, error_result in _batch_lines(sys.stdin):
            if error_result is not None:
                result, code = error_result, EXIT_PARSE
            else:
                result, code = _run_one(mode, line)
            print(json.dumps(result, ensure_ascii=False))
            if code == EXIT_PARSE:
                worst = EXIT_PARSE
            elif code == EXIT_MISMATCH and worst == EXIT_OK:
                worst = EXIT_MISMATCH
        return worst

    if amount is None:
        parser.error("amount is required (or use --batch)")
    result, code = _run_one(mode, amount)
    if as_json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        _print_human(result)
    return code


def main(argv=None):
    try:
        code = _main(argv)
        sys.stdout.flush()
        return code
    except BrokenPipeError:
        # Downstream closed the pipe (e.g. `| head`). That is not a
        # parse failure and must not print a traceback or the
        # interpreter's "Exception ignored" noise at shutdown.
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
        except (OSError, ValueError):
            pass
        return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
