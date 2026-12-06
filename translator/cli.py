"""Command-line interface for the Python-C# Translator.

Usage:
    python -m translator.cli SOURCE --target csharp [-o OUTPUT] [--verify]
    python -m translator.cli SOURCE --target python [-o OUTPUT] [--verify]

The CLI prints the translated program to stdout, or writes it to the
file given with -o. With --verify, it also runs the source program and
the emitted program (or, for C# output with no C# toolchain installed,
a round trip translation back to Python) and checks that the printed
output matches.
"""

from __future__ import annotations

import argparse
import sys

from translator import __version__
from translator.core import (
    TranslationError,
    translate_file,
    verify_translation,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python-csharp-translator",
        description=(
            "Translate a Python file to C# or a C# file to Python, "
            "statement by statement, without running the source."
        ),
    )
    parser.add_argument("source", help="Path to the .py or .cs source file.")
    parser.add_argument(
        "--target", "-t", required=True,
        help="Target language: csharp (or cs) or python (or py).",
    )
    parser.add_argument(
        "--output", "-o", default=None,
        help="Write the translated program to this file instead of stdout.",
    )
    parser.add_argument(
        "--verify", action="store_true",
        help="Run the source and the emitted program and check the "
             "printed output matches.",
    )
    parser.add_argument(
        "--version", "-V", action="version",
        version="python-csharp-translator %s" % __version__,
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = translate_file(args.source, args.target)
    except TranslationError as exc:
        print("Translation failed: %s" % exc, file=sys.stderr)
        return 1
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(result.code)
        print("Translated %s to %s. Wrote %s."
              % (result.source_language, result.target_language, args.output))
    else:
        sys.stdout.write(result.code)
    for note in result.limitations:
        print("Note: %s" % note, file=sys.stderr)
    if args.verify:
        with open(args.source, "r", encoding="utf-8") as handle:
            source_text = handle.read()
        try:
            ok, report = verify_translation(result, source_text)
        except TranslationError as exc:
            print("Verification failed: %s" % exc, file=sys.stderr)
            return 1
        print(report, file=sys.stderr)
        if not ok:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
