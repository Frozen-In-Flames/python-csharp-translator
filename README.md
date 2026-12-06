# Python-C# Translator

A local bidirectional translator between Python and C#, statement by statement. No account, no cloud, no data leaves your machine.

## What it does

One local tool translates Python code into C# and C# code into Python. The translation is real source translation: the Python direction parses the source with the `ast` module and converts each statement; the C# direction tokenizes and parses the documented C# subset with a hand written recursive descent parser and emits Python from the parse tree. Loops stay loops, functions stay functions, and the emitted program contains the translated logic. The translator never executes the source program to produce a translation, and no computed value is ever embedded in the output.

This is a clean reimplementation of the goal in Aries Hilton's article "Python and C# translator" (LinkedIn, June 17, 2023). The article's printed listings mix languages and are not runnable as printed, so the build implements the article's goal (one local tool that moves code between Python and C#) in clean, runnable code instead of quoting them.

## Quick start

Requirements: Python 3.9 or newer. No third-party packages.

```sh
# Python to C#
python3 -m translator.cli examples/example.py --target csharp

# C# to Python
python3 -m translator.cli examples/example.cs --target python

# Translate and verify: run the source and the emitted program and
# compare the printed output. For C# output with no C# compiler
# installed, verification translates the C# back to Python and runs
# that instead, and says so.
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
print(result)
```

becomes:

```csharp
// Translated from Python by the Python-C# Translator.
using System;
using System.Collections.Generic;
using System.Linq;

class Program
{
    static void Main()
    {
        int x = 10;
        int y = 20;
        int result = (x + y);
        Console.WriteLine(result);
    }
}
```

The statements are translated, not evaluated: `result` is assigned the expression `(x + y)`, and the C# program computes 30 when it runs. Fibonacci (`examples/fibonacci.py`) translates to a C# program containing a real `fibonacci` method with its loop and return statement, plus a `Main` loop that calls it. See `demo/transcript.md` for recorded runs.

## Supported subset

Anything outside the subset below fails with a clear error naming the unsupported construct. Nothing ever produces a silent wrong program, and nothing falls back to running the source and embedding an answer.

### Python to C#

Statements:

- Assignments, including multiple targets (`a = b = 0`), tuple unpacking of a tuple literal (`a, b = b, a + b`), subscript assignment (`xs[i] = v`, `d[k] = v`), and augmented assignment (`+=`, `-=`, `*=`, `%=`, `//=`; `/=` only on float variables, because Python true division changes the type)
- Expression statements, `print()` calls (no `sep` or `end` keyword arguments)
- `if` / `elif` / `else`
- `while` loops (no `while`/`else`), `break`, `continue`, `pass`
- `for` loops over `range(...)` with 1 to 3 arguments, and `for` loops over lists, strings, and other iterables with an inferable element type (no `for`/`else`)
- Function definitions with positional parameters and `return` statements (no `*args`, `**kwargs`, or keyword-only parameters)
- `import math` (the only supported import)

Expressions:

- Literals: int, float, string, bool, `None`, list literals, dict literals
- Arithmetic (`+`, `-`, `*`, `/`, `//`, `%`, `**`), comparison (including chained comparisons and `in` / `not in` for strings and lists, `is None` / `is not None`), boolean (`and`, `or`, `not`), unary minus
- Indexing, including negative indices written as literals (`xs[-1]`)
- f-strings without format specs, mapped to C# string interpolation
- Conditional expressions (`a if cond else b`)
- Calls: `len()` (to `.Length` or `.Count`), `str()`, `int()`, `float()`, `abs()`, `min()` and `max()` (two arguments, or one list argument), user defined functions
- `math` functions: `sqrt`, `floor`, `ceil`, `pow`, `fabs`, `sin`, `cos`, `tan`, `exp`, `log`, and the constants `math.pi` and `math.e`
- String methods: `upper`, `lower`, `strip`, `lstrip`, `rstrip`, `split`, `join`, `replace`, `startswith`, `endswith`, `find`
- List method: `append` as a statement (to `.Add(...)`)

Types are inferred from the AST: literals, operators, call results, and function call sites give `int`, `double`, `string`, `bool`, `List<T>`, and `Dictionary<K, V>`. Python `/` on two ints becomes a C# double division, matching Python semantics; `//` stays integer division for ints. Where a type cannot be inferred (for example a function parameter with no default, no call site, and no usage evidence), the translator emits `object` and reports it as a limitation on the CLI's stderr and in the result object; it never guesses silently.

Not supported in this direction, each with a named error: classes, lambdas, comprehensions, generators, `try`/`except`, `with`, slicing, string repetition with `*`, imports other than `math`, f-string format specs, tuple unpacking of a single expression, `print` keyword arguments, and any function or method call not listed above (for example `sorted`).

### C# to Python

Program structure: `using` directives (ignored), an optional `namespace` wrapper, one `class` wrapper whose `static` methods become Python functions and whose `Main` method becomes the top level statements. Top level statements without a class wrapper are also accepted.

Types in declarations: `int`, `long`, `double`, `float`, `string`, `bool`, `char`, `var`, `object`, arrays (`int[]`), `List<T>`, and `Dictionary<K, V>`. Types are dropped in the Python output, except that declared `int` types are tracked so `/` between two ints becomes `//`, matching C# integer division.

Statements:

- Variable declarations with or without initializers, assignments, augmented assignments (`+=`, `-=`, `*=`, `/=`, `%=`), `++` and `--` as statements
- `if` / `else if` / `else`, `while`, `do`/`while`
- C style `for` loops: the canonical counting form (`for (int i = 0; i < n; i++)` and its `<`, `<=`, `>`, `>=`, `++`, `--` variants) becomes a Python `range` loop; other `for` loops become a `while` loop with the init before it and the increment at the end of the body
- `foreach` over arrays and lists
- `return`, `break`, `continue`
- Expression statements, including `Console.WriteLine` and `Console.Write` (a single value, no arguments, or a format string with `{0}` style placeholders)

Expressions:

- Literals: numbers, strings, char literals (to one character strings), `true`, `false`, `null`, interpolated strings `$"..."` without format specifiers (to f-strings)
- Arithmetic, comparison, `&&`, `||`, `!`, unary minus, the ternary operator `? :`, casts `(int)`, `(double)`, `(string)`
- Indexing, member access `.Length` and `.Count` (to `len(...)`)
- Collection initializers: `new List<T> { ... }`, `new T[] { ... }`, `new Dictionary<K, V> { ["k"] = v }` and `{ "k", v }` entry form, and single argument constructor wrappers such as `new List<string>(someArray)`
- `Math` calls back to Python: `Sqrt`, `Floor`, `Ceiling`, `Pow`, `Sin`, `Cos`, `Tan`, `Exp`, `Log` (to the `math` module, imported automatically), `Abs` (to `abs`), `Min`, `Max` (to `min`, `max`), and the constants `Math.PI`, `Math.E`
- String and list methods: `ToUpper`, `ToLower`, `Trim`, `TrimStart`, `TrimEnd`, `Split`, `Replace`, `StartsWith`, `EndsWith`, `IndexOf` (to `find`), `Contains` (to `in`), `ToString` (to `str`), `string.Join` (to `sep.join(...)`), `Add` as a statement (to `append`), and zero argument `Min()` / `Max()` on lists (to `min` / `max`)

Not supported in this direction, each with a named error: `switch`, `try`/`catch`, lambdas, LINQ queries, user defined classes and types other than the ones listed, properties and other member access besides `Length` and `Count`, default parameter values, `++` and `--` used as expressions, interpolated string format specifiers, and any method call not listed above.

## Verification

```sh
python3 -m unittest discover -s tests -v
```

(GUI tests need a display; use `xvfb-run -a` on headless machines.)

The suite checks every sample program in `samples/` in both directions. Python samples are run, translated to C#, translated back to Python, and run again; the outputs must match. C# samples are translated to Python, run, and compared against the recorded expected output in the test file. When a C# compiler (`mcs`, `csc`, or `dotnet`) is on PATH, the emitted C# is also compiled and run and compared directly; on machines without one, that single check is skipped with a message saying so. The direct compile verification itself is recorded in BUILD_REPORT.md: the emitted C# for the loop and function sample was compiled and run on .NET Fiddle on Dec 6, 2026, producing the source program's exact output, with a mutated loop bound producing the changed output as a negative control. Regression tests pin the behavior that matters most: a program whose result depends on a loop and a function translates to C# that still contains the loop and the method, and does not contain the computed answer as a constant. A negative control flips one comparison in a sample and shows the output changes, proving the checks respond to the translation itself.

## Demo

`demo/transcript.md` records the demo: both addition directions, the Fibonacci translation, the GUI smoke run, a negative control, and the test suite output, all captured from real runs by `scripts/run_demo.py`. There is no hosted live demo because the program is a local desktop tool; the recorded transcript is the demo artifact.

## Version history note

v1.0.0 of this tool used a different mechanism: it executed the source program, captured the variable named `result`, and emitted a program embedding that value. That is not translation, and the v1.0.0 release was pulled on Dec 6, 2026 for exactly that reason. This rebuild replaces the mechanism entirely; the execute and embed code is deleted, and a regression test guards against its return. This rebuild is not yet released; see `BUILD_REPORT.md` for its measured state.

## License

Apache-2.0. See `LICENSE`.

## Open questions

The build ships under Apache-2.0 per the program norm. One question from the design record still needs Aries's word before the license question is settled: how the article's ownership and licensing claim over translated output should be carried in this repo. The full record is in the build report (`BUILD_REPORT.md`). Until he decides, this README makes no ownership claim over translated output.
