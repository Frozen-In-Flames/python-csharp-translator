"""Tests for the Python-C# Translator.

Run from the repo root with: python3 -m unittest discover -s tests -v

The C# compile-and-run tests need a C# compiler on PATH (mcs from Mono,
csc, or dotnet). They are skipped with a clear message when none is
present, so the suite stays green on machines without .NET.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from translator.core import (  # noqa: E402
    TranslationError,
    find_csharp_compiler,
    translate_file,
    translate_source,
    verify_translation,
)

ROOT = os.path.join(os.path.dirname(__file__), "..")
EXAMPLE_PY = os.path.join(ROOT, "examples", "example.py")
EXAMPLE_CS = os.path.join(ROOT, "examples", "example.cs")
FIBONACCI_PY = os.path.join(ROOT, "examples", "fibonacci.py")

HAS_COMPILER = find_csharp_compiler() is not None


def run_python(code):
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, timeout=60,
    )
    return proc.returncode, proc.stdout, proc.stderr


def run_csharp(code):
    compiler = find_csharp_compiler()
    with tempfile.TemporaryDirectory(prefix="py-cs-test-") as tmp:
        src = os.path.join(tmp, "t.cs")
        exe = os.path.join(tmp, "t.exe")
        with open(src, "w", encoding="utf-8") as handle:
            handle.write(code)
        build = subprocess.run(
            [compiler, src, "-out:%s" % exe],
            capture_output=True, text=True, timeout=120,
        )
        assert build.returncode == 0, build.stderr or build.stdout
        proc = subprocess.run(
            ["mono", exe], capture_output=True, text=True, timeout=60,
        )
        return proc.returncode, proc.stdout, proc.stderr


class TestAdditionPythonToCSharp(unittest.TestCase):
    """Claim 1 and 2, Python to C# direction, addition example."""

    def test_emitted_program_embeds_30(self):
        result = translate_file(EXAMPLE_PY, "csharp")
        self.assertEqual(result.value, 30)
        self.assertIn("int result = 30;", result.code)
        self.assertIn("Console.WriteLine(result);", result.code)
        self.assertIn("This is the translated C# code.", result.code)

    @unittest.skipUnless(HAS_COMPILER, "no C# compiler on PATH")
    def test_emitted_program_runs_and_prints_30(self):
        result = translate_file(EXAMPLE_PY, "csharp")
        code, out, err = run_csharp(result.code)
        self.assertEqual(code, 0, err)
        self.assertEqual(out.strip(), "30")

    @unittest.skipUnless(HAS_COMPILER, "no C# compiler on PATH")
    def test_verify_translation(self):
        result = translate_file(EXAMPLE_PY, "csharp")
        ok, report = verify_translation(result)
        self.assertTrue(ok, report)


class TestAdditionCSharpToPython(unittest.TestCase):
    """Claim 1 and 2, C# to Python direction, addition example."""

    def test_emitted_program_embeds_30(self):
        result = translate_file(EXAMPLE_CS, "python")
        self.assertEqual(result.value, 30)
        self.assertIn("result = 30", result.code)
        self.assertIn("This is the translated Python code.", result.code)

    def test_emitted_program_runs_and_prints_30(self):
        result = translate_file(EXAMPLE_CS, "python")
        code, out, err = run_python(result.code)
        self.assertEqual(code, 0, err)
        self.assertIn("result = 30", out)

    def test_verify_translation(self):
        result = translate_file(EXAMPLE_CS, "python")
        ok, report = verify_translation(result)
        self.assertTrue(ok, report)


class TestFibonacci(unittest.TestCase):
    """Claim 4, Fibonacci example: function returns nothing."""

    def test_emitted_csharp_carries_result_null_with_try_catch(self):
        result = translate_file(FIBONACCI_PY, "csharp")
        self.assertIsNone(result.value)
        self.assertIn("object result = null;", result.code)
        self.assertIn("try", result.code)
        self.assertIn("catch (Exception ex)", result.code)

    def test_source_prints_the_sequence(self):
        result = translate_file(FIBONACCI_PY, "csharp")
        self.assertEqual(
            result.source_output.strip().splitlines(),
            ["0", "1", "1", "2", "3", "5", "8", "13", "21", "34"],
        )

    @unittest.skipUnless(HAS_COMPILER, "no C# compiler on PATH")
    def test_emitted_program_compiles_and_runs(self):
        result = translate_file(FIBONACCI_PY, "csharp")
        code, out, err = run_csharp(result.code)
        self.assertEqual(code, 0, err)
        self.assertEqual(out.strip(), "")


class TestNegativeControls(unittest.TestCase):
    """Negative controls: failures are clear, never silent wrong programs."""

    def test_empty_source_file(self):
        with self.assertRaises(TranslationError) as ctx:
            translate_source("", "python", "csharp")
        self.assertIn("empty", str(ctx.exception).lower())

    def test_no_result_variable(self):
        with self.assertRaises(TranslationError) as ctx:
            translate_source("x = 10\ny = 20\n", "python", "csharp")
        self.assertIn("'result'", str(ctx.exception))

    def test_same_language_refused(self):
        with self.assertRaises(TranslationError) as ctx:
            translate_source("result = 1\n", "python", "python")
        self.assertIn("cannot be the same", str(ctx.exception))

    def test_invalid_target_language(self):
        with self.assertRaises(TranslationError) as ctx:
            translate_source("result = 1\n", "python", "java")
        self.assertIn("Invalid target language", str(ctx.exception))

    def test_missing_source_file(self):
        with self.assertRaises(TranslationError) as ctx:
            translate_file("/nonexistent/path/example.py", "csharp")
        self.assertIn("not found", str(ctx.exception))

    def test_source_that_raises(self):
        with self.assertRaises(TranslationError) as ctx:
            translate_source(
                "x = 10\nresult = x / 0\n", "python", "csharp"
            )
        self.assertIn("ZeroDivisionError", str(ctx.exception))

    def test_unsupported_native_import(self):
        with self.assertRaises(TranslationError) as ctx:
            translate_source(
                "import some_native_extension_xyz\nresult = 1\n",
                "python", "csharp",
            )
        self.assertIn("ModuleNotFoundError", str(ctx.exception))

    def test_unsupported_result_type(self):
        with self.assertRaises(TranslationError) as ctx:
            translate_source("result = object()\n", "python", "csharp")
        self.assertIn("Unsupported result type", str(ctx.exception))

    def test_unsupported_csharp_construct(self):
        with self.assertRaises(TranslationError) as ctx:
            translate_source(
                "using System;\nusing System.Collections.Generic;\n"
                "class Program\n{\n    static void Main()\n    {\n"
                "        var items = new List<int>();\n"
                "        int result = 1;\n    }\n}\n",
                "csharp", "python",
            )
        self.assertIn("Unsupported C# construct", str(ctx.exception))

    def test_csharp_without_result(self):
        with self.assertRaises(TranslationError) as ctx:
            translate_source(
                "class Program\n{\n    static void Main()\n    {\n"
                "        int x = 10;\n    }\n}\n",
                "csharp", "python",
            )
        self.assertIn("'result'", str(ctx.exception))

    def test_unknown_extension(self):
        with self.assertRaises(TranslationError) as ctx:
            translate_file("/tmp/example.txt", "csharp")
        self.assertIn("extension", str(ctx.exception))


class TestCli(unittest.TestCase):
    """The command-line interface end to end."""

    def _run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "translator.cli", *args],
            cwd=ROOT, capture_output=True, text=True, timeout=120,
        )

    def test_cli_python_to_csharp(self):
        proc = self._run_cli(EXAMPLE_PY, "--target", "csharp")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("int result = 30;", proc.stdout)

    def test_cli_csharp_to_python(self):
        proc = self._run_cli(EXAMPLE_CS, "--target", "python")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("result = 30", proc.stdout)

    def test_cli_fibonacci(self):
        proc = self._run_cli(FIBONACCI_PY, "--target", "csharp")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("object result = null;", proc.stdout)

    def test_cli_same_language_fails(self):
        proc = self._run_cli(EXAMPLE_PY, "--target", "python")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("cannot be the same", proc.stderr)

    def test_cli_verify_flag(self):
        proc = self._run_cli(
            EXAMPLE_PY, "--target", "csharp", "--verify"
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("matching the source result", proc.stderr)


if __name__ == "__main__":
    unittest.main()
