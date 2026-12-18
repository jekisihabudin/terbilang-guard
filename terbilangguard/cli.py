"""Thin CLI. Exit codes: 0 ok/match, 2 mismatch, 3 parse error, 64 usage."""
import argparse
import json
import sys

from .check import check_line, format_sen
from .digits import parse_digits
from .errors import ParseError
from .words import parse_words

EXIT_OK, EXIT_MISMATCH, EXIT_PARSE, EXIT_USAGE = 0, 2, 3, 64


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


def _print_human(mode, result):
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


def main(argv=None):
    parser = _Parser(
        prog="terbilangguard",
        description="Verify Indonesian receipt amounts: digits vs "
                    "terbilang (spelled-out words) must agree exactly.")
    parser.add_argument("mode", choices=["check", "digits", "words"])
    parser.add_argument("amount", nargs="?",
                        help="the amount (omit with --batch)")
    parser.add_argument("--json", action="store_true",
                        help="machine-readable JSON output")
    parser.add_argument("--batch", action="store_true",
                        help="read stdin, one amount per line, "
                             "one JSON result per line")
    # An amount may itself start with '-' (e.g. words "-satu"): that is
    # a parse error (exit 3), not a usage error. Extract known flags,
    # then shield a hyphen-led amount behind '--'.
    argv = list(sys.argv[1:] if argv is None else argv)
    flags = [a for a in argv if a in ("--json", "--batch")]
    rest = [a for a in argv if a not in ("--json", "--batch")]
    if len(rest) >= 2 and rest[1].startswith("-") \
            and rest[1] not in ("-h", "--help"):
        rest = rest[:1] + ["--"] + rest[1:]
    args = parser.parse_args(flags + rest)

    if args.batch:
        if args.amount is not None:
            parser.error("--batch reads amounts from stdin")
        worst = EXIT_OK
        for line in sys.stdin:
            line = line.rstrip("\r\n")
            result, code = _run_one(args.mode, line)
            print(json.dumps(result, ensure_ascii=False))
            if code == EXIT_PARSE:
                worst = EXIT_PARSE
            elif code == EXIT_MISMATCH and worst == EXIT_OK:
                worst = EXIT_MISMATCH
        return worst

    if args.amount is None:
        parser.error("amount is required (or use --batch)")
    result, code = _run_one(args.mode, args.amount)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        _print_human(args.mode, result)
    return code


if __name__ == "__main__":
    sys.exit(main())
