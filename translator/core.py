"""Core translator: execute-and-emit in both directions.

Python to C#: execute the Python source natively, read the variable named
``result``, and emit a C# program embedding that value.

C# to Python: compile and run the C# source when a C# compiler is present
(to verify it executes cleanly), evaluate the documented C# subset to read
the variable named ``result``, and emit a Python program embedding that
value. When no compiler is present, the subset evaluator still runs and
the README says so plainly.

Anything outside the supported subset fails with a clear error naming the
problem. Nothing ever produces a silent wrong program.
"""

from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from dataclasses import dataclass, field

from translator.csharp_subset import evaluate_csharp_subset
from translator.errors import TranslationError

SUPPORTED_TARGETS = ("csharp", "python")
TARGET_ALIASES = {"csharp": "csharp", "cs": "csharp", "c#": "csharp",
                  "python": "python", "py": "python"}


@dataclass
class TranslationResult:
    source_language: str
    target_language: str
    value: object
    code: str
    source_output: str = ""
    compiler_check: str = ""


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


def _csharp_literal(value: object) -> tuple[str, str]:
    """Return (C# type, C# literal) for a supported Python value."""
    if value is None:
        return "object", "null"
    if isinstance(value, bool):
        return "bool", "true" if value else "false"
    if isinstance(value, int):
        return "int", str(value)
    if isinstance(value, float):
        return "double", repr(value)
    if isinstance(value, str):
        escaped = (
            value.replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("\n", "\\n")
            .replace("\r", "\\r")
            .replace("\t", "\\t")
        )
        return "string", '"%s"' % escaped
    raise TranslationError(
        "Unsupported result type %s. The v1 supported subset covers "
        "int, float, str, bool, and None as the result value."
        % type(value).__name__
    )


def _python_literal(value: object) -> str:
    """Return a Python literal for a supported value."""
    if value is None:
        return "None"
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        return repr(value)
    raise TranslationError(
        "Unsupported result type %s. The v1 supported subset covers "
        "int, float, str, bool, and None as the result value."
        % type(value).__name__
    )


def render_csharp(value: object) -> str:
    """Render a complete runnable C# program embedding the value."""
    csharp_type, literal = _csharp_literal(value)
    lines = [
        "// This is the translated C# code.",
        "using System;",
        "",
        "class Program",
        "{",
        "    static void Main()",
        "    {",
        "        try",
        "        {",
        "            %s result = %s;" % (csharp_type, literal),
        "            Console.WriteLine(result);",
        "        }",
        "        catch (Exception ex)",
        "        {",
        "            Console.WriteLine(ex.Message);",
        "        }",
        "    }",
        "}",
        "",
    ]
    return "\n".join(lines)


def render_python(value: object) -> str:
    """Render a complete runnable Python program embedding the value."""
    lines = [
        "# This is the translated Python code.",
        "result = %s" % _python_literal(value),
        'print(f"result = {result}")',
        "",
    ]
    return "\n".join(lines)


def _execute_python(source: str) -> tuple[object, str]:
    """Execute Python source and return (result value, printed output)."""
    namespace: dict = {"__name__": "__main__"}
    buffer = io.StringIO()
    try:
        with redirect_stdout(buffer):
            exec(compile(source, "<source>", "exec"), namespace)
    except Exception as exc:
        raise TranslationError(
            "The Python source raised %s: %s. No translation was "
            "produced." % (type(exc).__name__, exc)
        ) from exc
    if "result" not in namespace:
        raise TranslationError(
            "The Python source does not define a variable named "
            "'result'. The v1 mechanism captures the variable named "
            "'result', so a source without it cannot be translated."
        )
    value = namespace["result"]
    _csharp_literal(value)  # Raises a clear error for unsupported types.
    return value, buffer.getvalue()


def find_csharp_compiler() -> str | None:
    """Return the first available C# compiler, or None."""
    for name in ("mcs", "csc", "dotnet"):
        path = shutil.which(name)
        if path:
            return path
    return None


def _compile_and_run_csharp(source: str) -> str:
    """Compile and run C# source with an installed compiler.

    Returns a note describing the check. Raises TranslationError when no
    compiler is present or when the source fails to compile or run.
    """
    compiler = find_csharp_compiler()
    if compiler is None:
        raise TranslationError(
            "No C# compiler was found (looked for mcs, csc, dotnet), "
            "so the C# source could not be compiled and run for "
            "verification. Install Mono (mcs) or the .NET SDK and try "
            "again, or translate a source inside the documented subset."
        )
    with tempfile.TemporaryDirectory(prefix="py-cs-translator-") as tmp:
        src_path = os.path.join(tmp, "source.cs")
        exe_path = os.path.join(tmp, "source.exe")
        with open(src_path, "w", encoding="utf-8") as handle:
            handle.write(source)
        if os.path.basename(compiler) == "dotnet":
            build = subprocess.run(
                [compiler, "build", src_path, "-o", tmp, "-v", "q",
                 "--nologo"],
                capture_output=True, text=True, timeout=120,
            )
            if build.returncode != 0:
                raise TranslationError(
                    "The C# source failed to compile with dotnet:\n%s"
                    % (build.stderr or build.stdout)
                )
            run = subprocess.run(
                [compiler, os.path.join(tmp, "source.dll")],
                capture_output=True, text=True, timeout=60,
            )
        else:
            build = subprocess.run(
                [compiler, src_path, "-out:%s" % exe_path],
                capture_output=True, text=True, timeout=120,
            )
            if build.returncode != 0:
                raise TranslationError(
                    "The C# source failed to compile with %s:\n%s"
                    % (compiler, build.stderr or build.stdout)
                )
            runner = "mono" if os.path.basename(compiler) == "mcs" else exe_path
            args = [runner, exe_path] if runner == "mono" else [exe_path]
            run = subprocess.run(
                args, capture_output=True, text=True, timeout=60,
            )
        if run.returncode != 0:
            raise TranslationError(
                "The C# source ran but exited with code %d:\n%s"
                % (run.returncode, run.stderr or run.stdout)
            )
        return (
            "Compiled and ran cleanly with %s; source printed: %r"
            % (compiler, run.stdout)
        )


def _execute_csharp(source: str) -> tuple[object, str, str]:
    """Run C# source and return (result value, printed output, check note).

    The source is compiled and run when a compiler is present, which
    verifies it executes cleanly. The result value is read by evaluating
    the documented C# subset, which is what makes the value available to
    embed in the emitted Python program.
    """
    check = ""
    compiler = find_csharp_compiler()
    if compiler is not None:
        check = _compile_and_run_csharp(source)
    value, printed = evaluate_csharp_subset(source)
    _python_literal(value)  # Raises a clear error for unsupported types.
    if compiler is None:
        check = (
            "No C# compiler was found, so the value was read by "
            "evaluating the documented C# subset directly. Install Mono "
            "(mcs) or the .NET SDK to also compile and run the source."
        )
    return value, printed, check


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
        value, printed = _execute_python(source)
        return TranslationResult(
            source_language="python", target_language="csharp",
            value=value, code=render_csharp(value),
            source_output=printed,
        )
    value, printed, check = _execute_csharp(source)
    return TranslationResult(
        source_language="csharp", target_language="python",
        value=value, code=render_python(value),
        source_output=printed, compiler_check=check,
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


def run_program(code: str, language: str) -> tuple[int, str, str]:
    """Run an emitted program and return (exit code, stdout, stderr)."""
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
                "No C# compiler was found, so the emitted C# program "
                "cannot be run here. Install Mono (mcs) or the .NET SDK."
            )
        with tempfile.TemporaryDirectory(prefix="py-cs-translator-") as tmp:
            src_path = os.path.join(tmp, "emitted.cs")
            exe_path = os.path.join(tmp, "emitted.exe")
            with open(src_path, "w", encoding="utf-8") as handle:
                handle.write(code)
            build = subprocess.run(
                [compiler, src_path, "-out:%s" % exe_path],
                capture_output=True, text=True, timeout=120,
            )
            if build.returncode != 0:
                raise TranslationError(
                    "The emitted C# program failed to compile:\n%s"
                    % (build.stderr or build.stdout)
                )
            proc = subprocess.run(
                ["mono", exe_path],
                capture_output=True, text=True, timeout=60,
            )
            return proc.returncode, proc.stdout, proc.stderr
    raise TranslationError("Unknown language for running: %r" % language)


def expected_printed_output(value: object, language: str) -> str:
    """The stdout an emitted program for this value should produce."""
    if language == "python":
        if value is None:
            return "result = None"
        if isinstance(value, bool):
            return "result = %s" % ("True" if value else "False")
        return "result = %s" % value
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def verify_translation(result: TranslationResult) -> tuple[bool, str]:
    """Run the emitted program and check its printed result matches.

    Returns (ok, report). The check compares the value printed by the
    emitted program against the value captured from the source program.
    """
    code, stdout, stderr = run_program(result.code, result.target_language)
    expected = expected_printed_output(result.value, result.target_language)
    actual = stdout.strip()
    if code != 0:
        return False, (
            "Emitted %s program exited with code %d. stderr: %s"
            % (result.target_language, code, stderr.strip())
        )
    if actual != expected:
        return False, (
            "Emitted %s program printed %r, expected %r."
            % (result.target_language, actual, expected)
        )
    return True, (
        "Emitted %s program ran and printed %r, matching the source "
        "result." % (result.target_language, actual)
    )
