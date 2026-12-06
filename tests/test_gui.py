"""GUI tests for the Python-C# Translator.

Run under a virtual display: xvfb-run -a python3 -m unittest discover -s tests -v
Skipped when no display is available, so the suite stays green on
headless machines without Xvfb.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

ROOT = os.path.join(os.path.dirname(__file__), "..")
EXAMPLE_PY = os.path.join(ROOT, "examples", "example.py")

try:
    import tkinter as tk
    from translator.gui import TranslatorApp
    HAS_TK = True
except Exception:  # noqa: BLE001 - Tkinter may be missing on some systems
    HAS_TK = False

HAS_DISPLAY = bool(os.environ.get("DISPLAY"))


@unittest.skipUnless(HAS_TK, "tkinter not available")
@unittest.skipUnless(HAS_DISPLAY, "no display available (run under xvfb-run)")
class TestGui(unittest.TestCase):
    def setUp(self):
        self.errors = []
        self.app = TranslatorApp(show_error=self._capture)
        self.app.update_idletasks()

    def tearDown(self):
        self.app.destroy()

    def _capture(self, title, message):
        self.errors.append((title, message))

    def test_translate_shows_code(self):
        self.app.source_path.set(os.path.abspath(EXAMPLE_PY))
        self.app.target_language.set("csharp")
        self.app.translate()
        output = self.app.output_box.get("1.0", tk.END)
        self.assertIn("int result = (x + y);", output)
        self.assertIn("Console.WriteLine(result);", output)
        self.assertEqual(self.errors, [])

    def test_same_language_dialog(self):
        self.app.source_path.set(os.path.abspath(EXAMPLE_PY))
        self.app.target_language.set("python")
        self.app.translate()
        self.assertTrue(self.errors)
        self.assertIn("cannot be the same", self.errors[0][1])

    def test_missing_file_dialog(self):
        self.app.source_path.set("")
        self.app.target_language.set("csharp")
        self.app.translate()
        self.assertTrue(self.errors)
        self.assertIn("source file", self.errors[0][1].lower())

    def test_missing_language_dialog(self):
        self.app.source_path.set(os.path.abspath(EXAMPLE_PY))
        self.app.target_language.set("")
        self.app.translate()
        self.assertTrue(self.errors)
        self.assertIn("target language", self.errors[0][1].lower())

    def test_invalid_target_dialog(self):
        self.app.source_path.set(os.path.abspath(EXAMPLE_PY))
        self.app.target_language.set("java")
        self.app.translate()
        self.assertTrue(self.errors)
        self.assertIn("Invalid target language", self.errors[0][1])


if __name__ == "__main__":
    unittest.main()
