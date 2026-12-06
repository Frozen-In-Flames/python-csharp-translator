"""Generate demo/transcript.md from real recorded runs.

Runs the CLI on the article examples in both directions, runs every
emitted program, runs the Fibonacci example, runs the GUI smoke run, and
writes the captured output into demo/transcript.md. Nothing in the
transcript is typed by hand: every command output block comes from a
real subprocess run.
"""

import os
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
ROOT = os.path.abspath(ROOT)


def run(args, **kwargs):
    proc = subprocess.run(args, capture_output=True, text=True, **kwargs)
    return proc


def section(lines, title):
    lines.append("## %s" % title)
    lines.append("")


def code_block(lines, text, lang=""):
    lines.append("```%s" % lang)
    lines.append(text.rstrip("\n"))
    lines.append("```")
    lines.append("")


def main():
    lines = []
    lines.append("# Demo transcript: Python-C# Translator v1.0.0")
    lines.append("")
    lines.append(
        "Recorded by running the shipped CLI and GUI against the article "
        "examples. Every output block below is the captured output of a "
        "real run, not typed by hand."
    )
    lines.append("")

    # 1. Addition, Python to C#.
    section(lines, "1. Addition example: Python to C#")
    proc = run(
        [sys.executable, "-m", "translator.cli", "examples/example.py",
         "--target", "csharp", "--verify"],
        cwd=ROOT,
    )
    lines.append("Command:")
    code_block(lines, "$ python3 -m translator.cli examples/example.py --target csharp --verify")
    lines.append("Emitted C# program (stdout):")
    code_block(lines, proc.stdout, "csharp")
    lines.append("Verification (stderr):")
    code_block(lines, proc.stderr)
    assert proc.returncode == 0, proc.stderr

    # 2. Addition, C# to Python.
    section(lines, "2. Addition example: C# to Python")
    proc = run(
        [sys.executable, "-m", "translator.cli", "examples/example.cs",
         "--target", "python", "--verify"],
        cwd=ROOT,
    )
    lines.append("Command:")
    code_block(lines, "$ python3 -m translator.cli examples/example.cs --target python --verify")
    lines.append("Emitted Python program (stdout):")
    code_block(lines, proc.stdout, "python")
    lines.append("Verification and compiler check (stderr):")
    code_block(lines, proc.stderr)
    assert proc.returncode == 0, proc.stderr

    # 3. Fibonacci, Python to C#.
    section(lines, "3. Fibonacci example: Python to C#")
    proc = run(
        [sys.executable, "-m", "translator.cli", "examples/fibonacci.py",
         "--target", "csharp", "--verify"],
        cwd=ROOT,
    )
    lines.append("Command:")
    code_block(lines, "$ python3 -m translator.cli examples/fibonacci.py --target csharp --verify")
    lines.append("Emitted C# program (stdout):")
    code_block(lines, proc.stdout, "csharp")
    lines.append("Verification (stderr):")
    code_block(lines, proc.stderr)
    assert proc.returncode == 0, proc.stderr
    lines.append(
        "The Python source prints the Fibonacci sequence 0, 1, 1, 2, 3, "
        "5, 8, 13, 21, 34 while it runs, and the function returns nothing, "
        "so the emitted program carries `object result = null;` inside a "
        "try/catch, exactly as the article shows. Running the emitted C# "
        "program prints an empty line and exits 0."
    )
    lines.append("")

    # 4. Source run for reference.
    section(lines, "4. Running the Python sources directly, for reference")
    proc = run(
        [sys.executable, "examples/fibonacci.py"], cwd=ROOT,
    )
    lines.append("Command:")
    code_block(lines, "$ python3 examples/fibonacci.py")
    lines.append("Output:")
    code_block(lines, proc.stdout)
    assert proc.returncode == 0, proc.stderr
    proc = run(
        [sys.executable, "examples/example.py"], cwd=ROOT,
    )
    lines.append("Command:")
    code_block(lines, "$ python3 examples/example.py")
    lines.append("Output (the source defines result but prints nothing):")
    code_block(lines, proc.stdout or "(no output)")

    # 5. GUI smoke run.
    section(lines, "5. GUI smoke run (virtual display)")
    proc = run(
        ["xvfb-run", "-a", sys.executable, "scripts/gui_smoke.py"],
        cwd=ROOT,
    )
    lines.append("Command:")
    code_block(lines, "$ xvfb-run -a python3 scripts/gui_smoke.py")
    lines.append("Output:")
    code_block(lines, proc.stdout)
    assert proc.returncode == 0, proc.stderr

    # 6. Negative control sample.
    section(lines, "6. Negative control sample: same-language refusal")
    proc = run(
        [sys.executable, "-m", "translator.cli", "examples/example.py",
         "--target", "python"],
        cwd=ROOT,
    )
    lines.append("Command:")
    code_block(lines, "$ python3 -m translator.cli examples/example.py --target python")
    lines.append("Output (stderr, exit code %d):" % proc.returncode)
    code_block(lines, proc.stderr)
    assert proc.returncode != 0

    # 7. Test suite.
    section(lines, "7. Full test suite")
    proc = run(
        ["xvfb-run", "-a", sys.executable, "-m", "unittest", "discover",
         "-s", "tests", "-v"],
        cwd=ROOT,
    )
    lines.append("Command:")
    code_block(lines, "$ xvfb-run -a python3 -m unittest discover -s tests -v")
    lines.append("Output (tail):")
    tail = "\n".join((proc.stdout + proc.stderr).strip().splitlines()[-8:])
    code_block(lines, tail)
    assert proc.returncode == 0, proc.stderr

    out_path = os.path.join(ROOT, "demo", "transcript.md")
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    print("Wrote %s" % out_path)


if __name__ == "__main__":
    main()
