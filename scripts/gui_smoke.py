"""Scripted GUI smoke run for the Python-C# Translator.

Run under a virtual display where no physical display exists:
    xvfb-run -a python3 scripts/gui_smoke.py

Opens the window, picks examples/example.py, selects C#, clicks
Translate, and asserts the translated code appears in the text box.
Then exercises the three error dialogs the article specifies: same
source and target language, missing source file or target language, and
invalid target language. Prints PASS lines and exits 0 on success.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import tkinter as tk  # noqa: E402

from translator.gui import TranslatorApp  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
EXAMPLE_PY = os.path.join(ROOT, "examples", "example.py")


def main():
    errors = []

    def capture(title, message):
        errors.append((title, message))

    app = TranslatorApp(show_error=capture)
    try:
        app.update_idletasks()

        # Happy path: pick example.py, select C#, click Translate.
        app.source_path.set(os.path.abspath(EXAMPLE_PY))
        app.target_language.set("csharp")
        app.translate()
        app.update_idletasks()
        output = app.output_box.get("1.0", tk.END)
        assert "int result = (x + y);" in output, "translated code missing: %r" % output
        assert "Console.WriteLine(result);" in output
        print("PASS: GUI translate shows the translated C# code (result = (x + y)).")

        # Error dialog 1: same source and target language.
        errors.clear()
        app.source_path.set(os.path.abspath(EXAMPLE_PY))
        app.target_language.set("python")
        app.translate()
        assert errors, "same-language dialog was not shown"
        assert "cannot be the same" in errors[0][1]
        print("PASS: same-language error dialog: %r" % (errors[0][1],))

        # Error dialog 2a: missing source file.
        errors.clear()
        app.source_path.set("")
        app.target_language.set("csharp")
        app.translate()
        assert errors, "missing-file dialog was not shown"
        assert "select a source file" in errors[0][1].lower()
        print("PASS: missing source file error dialog: %r" % (errors[0][1],))

        # Error dialog 2b: missing target language.
        errors.clear()
        app.source_path.set(os.path.abspath(EXAMPLE_PY))
        app.target_language.set("")
        app.translate()
        assert errors, "missing-language dialog was not shown"
        assert "target language" in errors[0][1].lower()
        print("PASS: missing target language error dialog: %r" % (errors[0][1],))

        # Error dialog 3: invalid target language.
        errors.clear()
        app.source_path.set(os.path.abspath(EXAMPLE_PY))
        app.target_language.set("java")
        app.translate()
        assert errors, "invalid-target dialog was not shown"
        assert "Invalid target language" in errors[0][1]
        print("PASS: invalid target language error dialog: %r" % (errors[0][1],))
    finally:
        app.destroy()
    print("GUI smoke run: all checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
