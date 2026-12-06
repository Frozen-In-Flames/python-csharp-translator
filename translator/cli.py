"""Command-line interface for the Python-C# Translator.

Usage:
    python -m translator.cli SOURCE --target csharp [-o OUTPUT] [--verify]
    python -m translator.cli SOURCE --target python [-o OUTPUT] [--verify]

The CLI prints the translated program to stdout, or writes it to the
file given with -o. With --verify, it also runs the emitted program and
checks that its printed result matches the source program's result.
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
            "Translate a Python file to C# or a C# file to Python by "
            "running the source, capturing the variable named "
            "'result', and emitting a runnable target program."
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
        help="Run the emitted program and check its printed result "
             "matches the source result.",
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
    if result.compiler_check:
        print("Note: %s" % result.compiler_check, file=sys.stderr)
    if args.verify:
        try:
            ok, report = verify_translation(result)
        except TranslationError as exc:
            print("Verification failed: %s" % exc, file=sys.stderr)
            return 1
        print(report, file=sys.stderr)
        if not ok:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
