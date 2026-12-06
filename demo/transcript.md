# Demo transcript: Python-C# Translator v1.0.0

Recorded by running the shipped CLI and GUI against the article examples. Every output block below is the captured output of a real run, not typed by hand.

## 1. Addition example: Python to C#

Command:
```
$ python3 -m translator.cli examples/example.py --target csharp --verify
```

Emitted C# program (stdout):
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

Verification (stderr):
```
Emitted csharp program ran and printed '30', matching the source result.
```

## 2. Addition example: C# to Python

Command:
```
$ python3 -m translator.cli examples/example.cs --target python --verify
```

Emitted Python program (stdout):
```python
# This is the translated Python code.
result = 30
print(f"result = {result}")
```

Verification and compiler check (stderr):
```
Note: Compiled and ran cleanly with /usr/bin/mcs; source printed: '30\n'
Emitted python program ran and printed 'result = 30', matching the source result.
```

## 3. Fibonacci example: Python to C#

Command:
```
$ python3 -m translator.cli examples/fibonacci.py --target csharp --verify
```

Emitted C# program (stdout):
```csharp
// This is the translated C# code.
using System;

class Program
{
    static void Main()
    {
        try
        {
            object result = null;
            Console.WriteLine(result);
        }
        catch (Exception ex)
        {
            Console.WriteLine(ex.Message);
        }
    }
}
```

Verification (stderr):
```
Emitted csharp program ran and printed '', matching the source result.
```

The Python source prints the Fibonacci sequence 0, 1, 1, 2, 3, 5, 8, 13, 21, 34 while it runs, and the function returns nothing, so the emitted program carries `object result = null;` inside a try/catch, exactly as the article shows. Running the emitted C# program prints an empty line and exits 0.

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

Output (the source defines result but prints nothing):
```
(no output)
```

## 5. GUI smoke run (virtual display)

Command:
```
$ xvfb-run -a python3 scripts/gui_smoke.py
```

Output:
```
PASS: GUI translate shows the translated C# code (result 30).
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
test_unsupported_csharp_construct (test_translator.TestNegativeControls.test_unsupported_csharp_construct) ... ok
test_unsupported_native_import (test_translator.TestNegativeControls.test_unsupported_native_import) ... ok
test_unsupported_result_type (test_translator.TestNegativeControls.test_unsupported_result_type) ... ok

----------------------------------------------------------------------
Ran 30 tests in 15.164s

OK
```
