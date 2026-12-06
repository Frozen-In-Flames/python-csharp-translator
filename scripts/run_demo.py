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
    lines.append("# Demo transcript: Python-C# Translator (v2 rebuild, unreleased)")
    lines.append("")
    lines.append(
        "Recorded by running the CLI and GUI against the article "
        "examples. Every output block below is the captured output of a "
        "real run, not typed by hand. Translation is statement by "
        "statement: the emitted programs contain the translated logic, "
        "not computed answers. This machine has no C# compiler, so C# "
        "output is verified by translating it back to Python and "
        "running that; the report in BUILD_REPORT.md records the "
        "direct C# compile check as UNPROVEN here."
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
         "--target", "python"],
        cwd=ROOT,
    )
    lines.append("Command:")
    code_block(lines, "$ python3 -m translator.cli examples/example.cs --target python")
    lines.append("Emitted Python program (stdout):")
    code_block(lines, proc.stdout, "python")
    assert proc.returncode == 0, proc.stderr
    lines.append(
        "Running the emitted Python program (no C# compiler exists on "
        "this machine, so the C# source itself is not run; the test "
        "suite checks this direction against recorded expected output):"
    )
    proc = run([sys.executable, "-c", proc.stdout], cwd=ROOT)
    lines.append("Output:")
    code_block(lines, proc.stdout)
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
        "The emitted C# program contains the translated fibonacci "
        "method (a real loop and a return statement) and a translated "
        "Main loop that calls it. Verification translated the C# back "
        "to Python and ran that; the output matched the source run in "
        "section 4."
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
    lines.append("Output:")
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
