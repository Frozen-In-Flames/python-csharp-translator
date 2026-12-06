"""Core translator: statement by statement translation in both directions.

Python to C# parses the source with the ``ast`` module and translates
each statement (see translator/py2cs.py). C# to Python tokenizes and
parses the documented C# subset with a hand written recursive descent
parser and emits Python from the parse tree (see translator/cs2py.py).

The translator never executes the source program to produce a
translation, and no computed value is ever embedded in the output.
Anything outside the documented subsets fails with a clear error naming
the unsupported construct.

Running programs lives here too, but only for verification: the CLI
--verify flag and the test suite run source and emitted programs and
compare their printed output.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field

from translator.cs2py import translate_csharp
from translator.errors import TranslationError
from translator.py2cs import translate_python

SUPPORTED_TARGETS = ("csharp", "python")
TARGET_ALIASES = {"csharp": "csharp", "cs": "csharp", "c#": "csharp",
                  "python": "python", "py": "python"}


@dataclass
class TranslationResult:
    source_language: str
    target_language: str
    code: str
    source_output: str = ""
    compiler_check: str = ""
    limitations: list = field(default_factory=list)


def detect_language(path: str) -> str:
    """Detect the source language from the file extension."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".py":
        return "python"
    if ext == ".cs":
        return "csharp"
    raise TranslationError(
        "Could not determine the source language from the file "
        "extension %r. Use a .py file for Python or a .cs file for C#."
        % ext
    )


def translate_source(source: str, source_language: str,
                     target_language: str) -> TranslationResult:
    """Translate source text from one language to the other."""
    target = TARGET_ALIASES.get(target_language.lower())
    if target is None:
        raise TranslationError(
            "Invalid target language selected: %r. Choose C# or Python."
            % target_language
        )
    if source_language not in SUPPORTED_TARGETS:
        raise TranslationError(
            "Invalid source language: %r. The translator works with "
            "Python and C# only." % source_language
        )
    if source_language == target:
        raise TranslationError(
            "Source and target languages cannot be the same. Please "
            "choose a different target language."
        )
    if not source.strip():
        raise TranslationError(
            "The source file is empty. Nothing to translate."
        )
    if source_language == "python":
        code, limitations = translate_python(source)
        return TranslationResult(
            source_language="python", target_language="csharp",
            code=code, limitations=limitations,
        )
    code, limitations = translate_csharp(source)
    return TranslationResult(
        source_language="csharp", target_language="python",
        code=code, limitations=limitations,
    )


def translate_file(path: str, target_language: str) -> TranslationResult:
    """Translate the source file at path to the target language."""
    source_language = detect_language(path)
    if not os.path.isfile(path):
        raise TranslationError(
            "Source file not found: %s. Please select an existing "
            "source file." % path
        )
    with open(path, "r", encoding="utf-8") as handle:
        source = handle.read()
    return translate_source(source, source_language, target_language)


def find_csharp_compiler() -> str | None:
    """Return the first available C# compiler, or None."""
    for name in ("mcs", "csc", "dotnet"):
        path = shutil.which(name)
        if path:
            return path
    return None


def run_program(code: str, language: str) -> tuple[int, str, str]:
    """Run a program and return (exit code, stdout, stderr).

    Used only for verification, never to produce a translation.
    """
    if language == "python":
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True, text=True, timeout=60,
        )
        return proc.returncode, proc.stdout, proc.stderr
    if language == "csharp":
        compiler = find_csharp_compiler()
        if compiler is None:
            raise TranslationError(
                "No C# compiler was found, so the C# program cannot be "
                "run here. Install Mono (mcs) or the .NET SDK."
            )
        with tempfile.TemporaryDirectory(prefix="py-cs-translator-") as tmp:
            src_path = os.path.join(tmp, "program.cs")
            exe_path = os.path.join(tmp, "program.exe")
            with open(src_path, "w", encoding="utf-8") as handle:
                handle.write(code)
            if os.path.basename(compiler) == "dotnet":
                raise TranslationError(
                    "Running C# with dotnet needs a project scaffold, "
                    "which verification does not create. Use mcs (Mono) "
                    "for the compile check."
                )
            build = subprocess.run(
                [compiler, src_path, "-out:%s" % exe_path],
                capture_output=True, text=True, timeout=120,
            )
            if build.returncode != 0:
                raise TranslationError(
                    "The C# program failed to compile:\n%s"
                    % (build.stderr or build.stdout)
                )
            runner = "mono" if os.path.basename(compiler) == "mcs" else exe_path
            args = [runner, exe_path] if runner == "mono" else [exe_path]
            proc = subprocess.run(
                args, capture_output=True, text=True, timeout=60,
            )
            return proc.returncode, proc.stdout, proc.stderr
    raise TranslationError("Unknown language for running: %r" % language)


def verify_translation(result: TranslationResult,
                       source: str) -> tuple[bool, str]:
    """Verify a translation by comparing printed output.

    The source program is run in its own language. The emitted program
    is run directly when a runner exists for its language. For C#
    output with no C# toolchain available, the emitted C# is translated
    back to Python and that program is run instead; the report says
    which path was taken.
    """
    if result.source_language == "csharp" and find_csharp_compiler() is None:
        return False, (
            "The C# source cannot be run for verification because no "
            "C# compiler is available (looked for mcs, csc, dotnet). "
            "The translation itself succeeded; verify it on a machine "
            "with Mono or the .NET SDK, or against recorded expected "
            "output like the test suite does."
        )
    src_rc, src_out, src_err = run_program(source, result.source_language)
    if src_rc != 0:
        return False, ("Source program exited with code %d: %s"
                       % (src_rc, src_err.strip()))
    if result.target_language == "python":
        rc, out, err = run_program(result.code, "python")
        if rc != 0:
            return False, ("Emitted Python program exited with code %d: %s"
                           % (rc, err.strip()))
        if out != src_out:
            return False, ("Emitted Python printed %r, source printed %r."
                           % (out, src_out))
        return True, ("Emitted Python program ran and printed %r, "
                      "matching the source." % out)
    # Target is C#.
    if find_csharp_compiler() is not None:
        try:
            rc, out, err = run_program(result.code, "csharp")
        except TranslationError as exc:
            return False, str(exc)
        if rc != 0:
            return False, ("Emitted C# program exited with code %d: %s"
                           % (rc, err.strip()))
        if out != src_out:
            return False, ("Emitted C# printed %r, source printed %r."
                           % (out, src_out))
        return True, ("Emitted C# program compiled, ran, and printed %r, "
                      "matching the source." % out)
    back = translate_source(result.code, "csharp", "python")
    rc, out, err = run_program(back.code, "python")
    if rc != 0:
        return False, ("Round trip Python program exited with code %d: %s"
                       % (rc, err.strip()))
    if out != src_out:
        return False, ("Round trip Python printed %r, source printed %r."
                       % (out, src_out))
    return True, ("No C# compiler is available, so the emitted C# was "
                  "verified by translating it back to Python and running "
                  "that: printed %r, matching the source." % out)
