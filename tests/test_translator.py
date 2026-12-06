"""Tests for the Python-C# Translator.

Run from the repo root with: python3 -m unittest discover -s tests -v

The translator must never execute the source to produce a translation.
Verification here runs programs only to compare printed output:

- Python samples: run the source, translate to C#, translate the C#
  back to Python, run that, and require identical output. When a C#
  compiler is on PATH, the emitted C# is also compiled and run and its
  output compared directly; that test is skipped with a clear message
  when no compiler exists.
- C# samples: translate to Python, run it, and compare against the
  expected output recorded next to each sample.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from translator.core import (
    TranslationError,
    find_csharp_compiler,
    run_program,
    translate_source,
    verify_translation,
)

ROOT = os.path.join(os.path.dirname(__file__), "..")
SAMPLES = os.path.join(ROOT, "samples")
EXAMPLES = os.path.join(ROOT, "examples")

HAS_CSHARP_COMPILER = find_csharp_compiler() is not None

PYTHON_SAMPLES = [
    "sum_loop.py",
    "fizzbuzz.py",
    "strings.py",
    "collections.py",
    "maths.py",
    "countdown.py",
]

CSHARP_SAMPLES = {
    "greeting.cs": "Hello, Ada #0\nHello, Ada #1\nHello, Ada #2\n",
    "methods.cs": "30\n",
    "grades.cs": "245\npass\n",
    "text.cs": "HELLO WORLD\n2\nworld\nhello-world\n",
    "do_while.cs": "3\n",
    "ternary.cs": "pass\n",
}


def read(directory, name):
    with open(os.path.join(directory, name), "r", encoding="utf-8") as fh:
        return fh.read()


def run_python(code):
    rc, out, err = run_program(code, "python")
    if rc != 0:
        raise AssertionError("Python program failed: %s" % err)
    return out


class TestPythonToCSharp(unittest.TestCase):
    def test_samples_round_trip_with_matching_output(self):
        for name in PYTHON_SAMPLES:
            with self.subTest(sample=name):
                source = read(SAMPLES, name)
                expected = run_python(source)
                result = translate_source(source, "python", "csharp")
                back = translate_source(result.code, "csharp", "python")
                self.assertEqual(run_python(back.code), expected)

    @unittest.skipUnless(
        HAS_CSHARP_COMPILER,
        "no C# compiler on PATH (mcs, csc, or dotnet); direct C# "
        "compile check is UNPROVEN in this environment")
    def test_samples_compile_and_run_in_csharp(self):
        for name in PYTHON_SAMPLES:
            with self.subTest(sample=name):
                source = read(SAMPLES, name)
                expected = run_python(source)
                result = translate_source(source, "python", "csharp")
                rc, out, err = run_program(result.code, "csharp")
                self.assertEqual(rc, 0, err)
                self.assertEqual(out, expected)

    def test_structure_is_translated_not_computed(self):
        source = read(SAMPLES, "fizzbuzz.py")
        result = translate_source(source, "python", "csharp")
        self.assertIn("for (", result.code)
        self.assertIn('Console.WriteLine("FizzBuzz")', result.code)
        self.assertIn("if (", result.code)

    def test_functions_become_methods(self):
        source = read(SAMPLES, "maths.py")
        result = translate_source(source, "python", "csharp")
        self.assertIn("static double hypotenuse(int a, int b)", result.code)
        self.assertIn("Math.Sqrt", result.code)
        self.assertIn("(int)Math.Floor", result.code)


class TestNoExecuteAndEmbed(unittest.TestCase):
    """Regression tests for the pulled v1.0.0 mechanism.

    v1 executed the source, captured the variable named result, and
    emitted a program with the computed constant baked in. These tests
    fail under that mechanism and pass under real translation.
    """

    SOURCE = (
        "def add_up(n):\n"
        "    total = 0\n"
        "    for i in range(1, n + 1):\n"
        "        total += i\n"
        "    return total\n"
        "\n"
        "\n"
        "answer = add_up(10)\n"
        "print(answer)\n"
    )

    def test_loop_and_function_survive_translation(self):
        result = translate_source(self.SOURCE, "python", "csharp")
        self.assertIn("for (", result.code)
        self.assertIn("static int add_up(int n)", result.code)
        self.assertIn("return total;", result.code)

    def test_computed_answer_is_not_baked_in(self):
        result = translate_source(self.SOURCE, "python", "csharp")
        # 55 is the value add_up(10) computes. A real translation never
        # contains it: the emitted program computes it at run time.
        self.assertNotIn("55", result.code)
        self.assertNotIn("answer = 55", result.code)

    def test_translation_does_not_require_running_the_source(self):
        # A source that would raise if executed still translates,
        # because translation reads the AST only.
        source = "x = 1 / 0\nprint(x)\n"
        result = translate_source(source, "python", "csharp")
        self.assertIn("((double)1 / 0)", result.code)

    def test_no_result_variable_is_needed(self):
        source = "for i in range(3):\n    print(i)\n"
        result = translate_source(source, "python", "csharp")
        self.assertIn("for (", result.code)


class TestCSharpToPython(unittest.TestCase):
    def test_samples_run_with_expected_output(self):
        for name, expected in CSHARP_SAMPLES.items():
            with self.subTest(sample=name):
                source = read(SAMPLES, name)
                result = translate_source(source, "csharp", "python")
                self.assertEqual(run_python(result.code), expected)

    def test_loops_and_methods_survive(self):
        source = read(SAMPLES, "methods.cs")
        result = translate_source(source, "csharp", "python")
        self.assertIn("def Square(x):", result.code)
        self.assertIn("for v in values:", result.code)
        self.assertNotIn("30", result.code.split("print")[0])

    def test_for_loop_becomes_range(self):
        source = read(SAMPLES, "greeting.cs")
        result = translate_source(source, "csharp", "python")
        self.assertIn("for i in range(0, count):", result.code)
        self.assertIn('f"Hello, {name} #{i}"', result.code)


class TestNegativeControl(unittest.TestCase):
    """Mutating one translated statement must change the output.

    This proves the verification is sensitive to the translation
    itself, not to constants carried through it.
    """

    def test_flipped_comparison_changes_output(self):
        source = read(SAMPLES, "grades.cs")
        baseline = translate_source(source, "csharp", "python")
        self.assertEqual(run_python(baseline.code), "245\npass\n")
        mutated_source = source.replace("average >= 80.0", "average < 80.0")
        self.assertNotEqual(mutated_source, source)
        mutated = translate_source(mutated_source, "csharp", "python")
        self.assertEqual(run_python(mutated.code), "245\nfail\n")

    def test_mutated_python_sample_changes_round_trip_output(self):
        source = read(SAMPLES, "countdown.py")
        baseline = run_python(source)
        mutated = source.replace("while n > 0", "while n > 2")
        result = translate_source(mutated, "python", "csharp")
        back = translate_source(result.code, "csharp", "python")
        self.assertNotEqual(run_python(back.code), baseline)
        self.assertEqual(run_python(back.code), "5\n4\n3\ndone\n")


class TestExamples(unittest.TestCase):
    def test_addition_example_both_directions(self):
        py_source = read(EXAMPLES, "example.py")
        result = translate_source(py_source, "python", "csharp")
        self.assertIn("int result = (x + y);", result.code)
        self.assertNotIn("int result = 30;", result.code)
        back = translate_source(result.code, "csharp", "python")
        self.assertEqual(run_python(back.code), "30\n")

        cs_source = read(EXAMPLES, "example.cs")
        result = translate_source(cs_source, "csharp", "python")
        self.assertEqual(run_python(result.code), "30\n")

    def test_fibonacci_example(self):
        source = read(EXAMPLES, "fibonacci.py")
        expected = run_python(source)
        self.assertEqual(
            expected, "0\n1\n1\n2\n3\n5\n8\n13\n21\n34\n")
        result = translate_source(source, "python", "csharp")
        self.assertIn("static int fibonacci(int n)", result.code)
        back = translate_source(result.code, "csharp", "python")
        self.assertEqual(run_python(back.code), expected)


class TestVerify(unittest.TestCase):
    def test_verify_python_to_csharp(self):
        source = read(SAMPLES, "sum_loop.py")
        result = translate_source(source, "python", "csharp")
        ok, report = verify_translation(result, source)
        self.assertTrue(ok, report)

    def test_verify_csharp_to_python(self):
        source = read(SAMPLES, "methods.cs")
        result = translate_source(source, "csharp", "python")
        ok, report = verify_translation(result, source)
        if HAS_CSHARP_COMPILER:
            self.assertTrue(ok, report)
        else:
            # Without a C# compiler the C# source cannot be executed,
            # so verification must say so instead of claiming success.
            # The sample tests above verify against recorded expected
            # output instead.
            self.assertFalse(ok)
            self.assertIn("no C# compiler", report)


class TestUnsupportedConstructs(unittest.TestCase):
    def assert_unsupported(self, source, language, target, needle):
        with self.assertRaises(TranslationError) as ctx:
            translate_source(source, language, target)
        self.assertIn(needle, str(ctx.exception))

    def test_python_class(self):
        self.assert_unsupported(
            "class Foo:\n    pass\n", "python", "csharp",
            "class definition")

    def test_python_import_os(self):
        self.assert_unsupported(
            "import os\nprint(os.name)\n", "python", "csharp", "'os'")

    def test_python_list_comprehension(self):
        self.assert_unsupported(
            "xs = [i * 2 for i in range(4)]\nprint(xs)\n",
            "python", "csharp", "list comprehension")

    def test_python_lambda(self):
        self.assert_unsupported(
            "f = lambda x: x + 1\nprint(f(2))\n",
            "python", "csharp", "lambda")

    def test_python_try_except(self):
        self.assert_unsupported(
            "try:\n    x = 1\nexcept Exception:\n    x = 2\nprint(x)\n",
            "python", "csharp", "try/except")

    def test_python_slicing(self):
        self.assert_unsupported(
            "xs = [1, 2, 3]\nprint(xs[0:2])\n",
            "python", "csharp", "slicing")

    def test_python_unknown_function(self):
        self.assert_unsupported(
            "print(sorted([2, 1]))\n", "python", "csharp", "sorted")

    def test_csharp_switch(self):
        source = (
            "class Program { static void Main() { int x = 1; "
            "switch (x) { case 1: Console.WriteLine(x); break; } } }"
        )
        self.assert_unsupported(source, "csharp", "python", "switch")

    def test_csharp_unsupported_type(self):
        source = (
            "class Program { static void Main() { "
            "DateTime now = DateTime.Now; } }"
        )
        self.assert_unsupported(source, "csharp", "python", "DateTime")

    def test_csharp_lambda(self):
        source = (
            "class Program { static void Main() { "
            "Func<int, int> f = x => x + 1; } }"
        )
        with self.assertRaises(TranslationError):
            translate_source(source, "csharp", "python")

    def test_same_language_refused(self):
        with self.assertRaises(TranslationError):
            translate_source("x = 1\n", "python", "python")

    def test_empty_source_refused(self):
        with self.assertRaises(TranslationError):
            translate_source("   \n", "python", "csharp")
        with self.assertRaises(TranslationError):
            translate_source("", "csharp", "python")

    def test_invalid_target_refused(self):
        with self.assertRaises(TranslationError):
            translate_source("x = 1\n", "python", "java")


class TestCli(unittest.TestCase):
    def run_cli(self, *argv):
        from translator.cli import main
        return main(list(argv))

    def test_cli_translates_a_file(self):
        import io
        from contextlib import redirect_stdout
        path = os.path.join(SAMPLES, "sum_loop.py")
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            rc = self.run_cli(path, "--target", "csharp")
        self.assertEqual(rc, 0)
        self.assertIn("static int add_up(int n)", buffer.getvalue())

    def test_cli_missing_file(self):
        rc = self.run_cli("/nonexistent/nope.py", "--target", "csharp")
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
