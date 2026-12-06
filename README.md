# Python-C# Translator

A local bidirectional translator between Python and C#: run the source, emit the equivalent program. No account, no cloud, no data leaves your machine.

## What it does

One local tool turns Python code into runnable C# and C# code into runnable Python in a single step. It works by running the source program, capturing the variable named `result`, and emitting a complete target-language program that embeds that value and prints it. Because the emitted program runs, every translation is checkable on the spot: run it and the printed result matches the source program's result.

This is a clean reimplementation of the design in Aries Hilton's article "Python and C# translator" (LinkedIn, June 17, 2023). The article's printed listings mix languages and are not runnable as printed, so v1 implements the article's stated mechanism in clean, runnable code instead of quoting them.

## Quick start

Requirements: Python 3.9 or newer. No third-party packages. For the C# direction, a C# compiler (Mono `mcs`, `csc`, or `dotnet`) is used to compile and run the source when one is present; without one, the documented C# subset is evaluated directly and the README says so.

```sh
# Python to C#
python3 -m translator.cli examples/example.py --target csharp

# C# to Python
python3 -m translator.cli examples/example.cs --target python

# Translate and verify: run the emitted program and check its output
python3 -m translator.cli examples/example.py --target csharp --verify

# Graphical front end (800x600 window, file picker, language choice)
python3 -m translator.gui
```

## The article examples

Addition, Python to C#:

```python
x = 10
y = 20
result = x + y
```

becomes:

```csharp
// This is the translated C# code.
using System;

class Program
{
    static void Main()
    {
        try
        {
            int result = 30;
            Console.WriteLine(result);
        }
        catch (Exception ex)
        {
            Console.WriteLine(ex.Message);
        }
    }
}
```

Running the emitted program prints `30`. The same example translates back from C# to Python and prints `result = 30`.

Fibonacci, Python to C#: the `fibonacci` function prints the sequence and returns nothing, so the emitted C# program carries `object result = null;` inside a try/catch, exactly as the article shows. Running it prints an empty line and exits 0. See `demo/transcript.md` for the recorded runs.

## Supported subset (v1)

Source files that execute cleanly and define a variable named `result`. Supported result values are `int`, `float`, `str`, `bool`, and `None` (which becomes `null` in C#). Supported constructs are arithmetic and assignment, print output, and function definitions whose calls produce a result value. For C# sources, the subset covers typed declarations, assignments, arithmetic and string expressions, and `Console.WriteLine` / `Console.Write`.

Anything outside the subset fails gracefully with a clear error naming the problem, never a silent wrong program. Negative controls in the test suite cover: an empty source file, a source with no `result` variable, translating a file to its own language, a source that raises an exception, an unsupported import, an unsupported result type, and an unsupported C# construct.

## Honest v1 scope

This is NOT a general source-to-source transpiler in v1. It does not translate arbitrary function bodies, loops, or library calls statement by statement. The article's Fibonacci C# output shows a translated `fibonacci` method body; the v1 mechanism (execute, capture `result`, emit a wrapper) cannot generate that output, so full statement-by-statement translation is a stretch goal, not a v1 promise. See the claim status below.

Limitations the article itself discusses, honored here: IronPython does not support Python code that relies on native extensions or platform-specific features, and may not support some newer Python 3 features or standard libraries. Preserving semantics across languages, handling syntactic and semantic differences, supporting the full range of features and libraries, and ensuring the quality and reliability of translated code are open challenges. This README states the tested subset instead of claiming general translation.

## Claim status (patent-office form)

| Claim | Status | Evidence |
| --- | --- | --- |
| 1. One local program translates Python to C# and C# to Python, both directions in a single tool. | PROVEN | Recorded demo runs in both directions in `demo/transcript.md`; unit tests asserting both directions produce runnable output. |
| 2. Translation works by executing the source, capturing `result`, and emitting an equivalent program embedding the computed value. | PROVEN | Tests asserting the emitted program embeds the computed value (30 for addition) and prints it when run; the Fibonacci test asserts the emitted C# carries `result = null` with try/catch because the Python function returns nothing. |
| 3. A Tkinter front end plus the back end make a fully functional translator operable by picking a file, picking a language, and clicking Translate. | PROVEN | Scripted GUI smoke run under a virtual display (`scripts/gui_smoke.py`): opens the window, picks `example.py`, selects C#, clicks Translate, asserts the code appears; all three error dialogs exercised and recorded. |
| 4. The article's demonstrated examples work: addition (10 + 20 = 30) in both directions, and Fibonacci from Python to C#. | PROVEN | Checked-in fixtures (`examples/example.py`, `examples/example.cs`, `examples/fibonacci.py`) with expected outputs asserted by tests; addition produces 30 in both directions; Fibonacci produces the article's result-null wrapper shape. |
| 5. Cross-language translation enables cross-platform compatibility, code reuse, readability, learning, and analysis benefits. | UNPROVEN | Benefit claims. v1 proves the mechanism and the demonstrated examples, not the benefits, which need real use to evidence. Listed here as the article's stated motivation, not as measured results. |
| 6. Full statement-by-statement source translation is produced (function bodies, loops, prints, exceptions). | UNPROVEN | Stretch goal beyond v1. Proof would be a recorded run translating a multi-statement source file statement by statement with the emitted program running to identical output. |

## How the C# direction works in v1

The article's stated runtimes are IronPython for Python to C# and pythonnet (`clr`) for C# to Python, both needing .NET plus interop libraries. v1 instead uses a standard-library-only Python core: the Python direction executes natively, and the C# direction evaluates the documented C# subset directly to read `result`. When a C# compiler is present (`mcs`, `csc`, or `dotnet`), the C# source is also compiled and run to verify it executes cleanly before translation. This keeps v1 runnable with one command and no downloads, and makes the C# direction's dependency explicit and testable. A future source-level transpiler (AST to AST) is the path to claim 6.

## Tests

```sh
xvfb-run -a python3 -m unittest discover -s tests -v
```

30 tests: both translation directions with compile-and-run checks, the Fibonacci null-result case, 11 negative controls, CLI end-to-end tests, and GUI tests. The C# compile-and-run tests are skipped with a clear message when no C# compiler is on PATH. The GUI tests need a display; use `xvfb-run` on headless machines.

## Demo

`demo/transcript.md` records the full demo: both addition directions with verification, the Fibonacci run, the GUI smoke run, a negative control, and the test suite output. There is no hosted live demo for v1 because the program is a local desktop tool; the recorded transcript is the demo artifact.

## License

Apache-2.0. See `LICENSE`.

## Open questions

The build ships under Apache-2.0 per the program norm. One question from the design record still needs Aries's word before the README and license question is settled: how the article's ownership and licensing claim over translated output should be carried in this repo. The full record is in the build report (`BUILD_REPORT.md`). Until he decides, this README makes no ownership claim over translated output.
