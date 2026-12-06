# Demo transcript: Python-C# Translator (v2 rebuild, unreleased)

Recorded by running the CLI and GUI against the article examples. Every output block below is the captured output of a real run, not typed by hand. Translation is statement by statement: the emitted programs contain the translated logic, not computed answers. This machine has no C# compiler, so C# output is verified by translating it back to Python and running that; the report in BUILD_REPORT.md records the direct C# compile check as UNPROVEN here.

## 1. Addition example: Python to C#

Command:
```
$ python3 -m translator.cli examples/example.py --target csharp --verify
```

Emitted C# program (stdout):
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

Verification (stderr):
```
No C# compiler is available, so the emitted C# was verified by translating it back to Python and running that: printed '30\n', matching the source.
```

## 2. Addition example: C# to Python

Command:
```
$ python3 -m translator.cli examples/example.cs --target python
```

Emitted Python program (stdout):
```python
x = 10
y = 20
result = (x + y)
print(result)
```

Running the emitted Python program (no C# compiler exists on this machine, so the C# source itself is not run; the test suite checks this direction against recorded expected output):
Output:
```
30
```

## 3. Fibonacci example: Python to C#

Command:
```
$ python3 -m translator.cli examples/fibonacci.py --target csharp --verify
```

Emitted C# program (stdout):
```csharp
// Translated from Python by the Python-C# Translator.
using System;
using System.Collections.Generic;
using System.Linq;

class Program
{
    static int fibonacci(int n)
    {
        int a = 0;
        int b = 1;
        for (int _ = 0; _ < n; _ += 1)
        {
            int _tmp0 = b;
            int _tmp1 = (a + b);
            a = _tmp0;
            b = _tmp1;
        }
        return a;
    }

    static void Main()
    {
        for (int i = 0; i < 10; i += 1)
        {
            Console.WriteLine(fibonacci(i));
        }
    }
}
```

Verification (stderr):
```
No C# compiler is available, so the emitted C# was verified by translating it back to Python and running that: printed '0\n1\n1\n2\n3\n5\n8\n13\n21\n34\n', matching the source.
```

The emitted C# program contains the translated fibonacci method (a real loop and a return statement) and a translated Main loop that calls it. Verification translated the C# back to Python and ran that; the output matched the source run in section 4.

## 4. Running the Python sources directly, for reference

Command:
```
$ python3 examples/fibonacci.py
```

Output:
```
0
1
1
2
3
5
8
13
21
34
```

Command:
```
$ python3 examples/example.py
```

Output:
```
30
```

## 5. GUI smoke run (virtual display)

Command:
```
$ xvfb-run -a python3 scripts/gui_smoke.py
```

Output:
```
PASS: GUI translate shows the translated C# code (result = (x + y)).
PASS: same-language error dialog: 'Source and target languages cannot be the same. Please choose a different target language.'
PASS: missing source file error dialog: 'Please select a source file.'
PASS: missing target language error dialog: 'Please select a target language.'
PASS: invalid target language error dialog: 'Invalid target language selected. Choose C# or Python.'
GUI smoke run: all checks passed.
```

## 6. Negative control sample: same-language refusal

Command:
```
$ python3 -m translator.cli examples/example.py --target python
```

Output (stderr, exit code 1):
```
Translation failed: Source and target languages cannot be the same. Please choose a different target language.
```

## 7. Full test suite

Command:
```
$ xvfb-run -a python3 -m unittest discover -s tests -v
```

Output (tail):
```
test_same_language_refused (test_translator.TestUnsupportedConstructs.test_same_language_refused) ... ok
test_verify_csharp_to_python (test_translator.TestVerify.test_verify_csharp_to_python) ... ok
test_verify_python_to_csharp (test_translator.TestVerify.test_verify_python_to_csharp) ... ok

----------------------------------------------------------------------
Ran 37 tests in 6.888s

OK (skipped=1)
```
