"""Tkinter graphical front end for the Python-C# Translator.

Layout follows the article: an 800x600 window with a source-file picker,
C# / Python radio buttons, a Translate button, and a text box showing the
translated code. The three error dialogs the article specifies are shown
with message boxes: same source and target language, missing source file
or target language, and invalid target language.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox

from translator.core import TranslationError, detect_language, translate_file

WINDOW_TITLE = "Code Translator"
WINDOW_SIZE = "800x600"


class TranslatorApp(tk.Tk):
    """The translator window."""

    def __init__(self, show_error=None):
        super().__init__()
        self.title(WINDOW_TITLE)
        self.geometry(WINDOW_SIZE)
        self._show_error = show_error or messagebox.showerror
        self.source_path = tk.StringVar(self)
        self.target_language = tk.StringVar(self)

        instructions = tk.Label(
            self,
            text=(
                "Select a Python (.py) or C# (.cs) source file, choose the "
                "target language, then click Translate."
            ),
        )
        instructions.pack(pady=10)

        file_frame = tk.Frame(self)
        file_frame.pack(fill=tk.X, padx=20)
        tk.Label(file_frame, text="Source file:").pack(side=tk.LEFT)
        self.file_entry = tk.Entry(
            file_frame, textvariable=self.source_path, width=60
        )
        self.file_entry.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)
        tk.Button(
            file_frame, text="Browse...", command=self._browse
        ).pack(side=tk.LEFT)

        lang_frame = tk.Frame(self)
        lang_frame.pack(pady=10)
        tk.Label(lang_frame, text="Target language:").pack(side=tk.LEFT)
        tk.Radiobutton(
            lang_frame, text="C#", variable=self.target_language,
            value="csharp",
        ).pack(side=tk.LEFT)
        tk.Radiobutton(
            lang_frame, text="Python", variable=self.target_language,
            value="python",
        ).pack(side=tk.LEFT)

        tk.Button(
            self, text="Translate", command=self.translate
        ).pack(pady=10)

        tk.Label(self, text="Translated code:").pack(anchor=tk.W, padx=20)
        self.output_box = tk.Text(self, wrap=tk.NONE)
        self.output_box.pack(fill=tk.BOTH, expand=True, padx=20, pady=5)

    def _browse(self):
        path = filedialog.askopenfilename(
            title="Select a source file",
            filetypes=[("Python files", "*.py"), ("C# files", "*.cs"),
                       ("All files", "*.*")],
        )
        if path:
            self.source_path.set(path)

    def translate(self):
        """Run the translation and show the result or an error dialog."""
        source = self.source_path.get().strip()
        target = self.target_language.get().strip()
        if not source:
            self._show_error(
                "Missing source file",
                "Please select a source file.",
            )
            return
        if not target:
            self._show_error(
                "Missing target language",
                "Please select a target language.",
            )
            return
        if target not in ("csharp", "python"):
            self._show_error(
                "Invalid target language",
                "Invalid target language selected. Choose C# or Python.",
            )
            return
        try:
            source_language = detect_language(source)
        except TranslationError as exc:
            self._show_error("Cannot translate", str(exc))
            return
        if source_language == target:
            self._show_error(
                "Same language",
                "Source and target languages cannot be the same. "
                "Please choose a different target language.",
            )
            return
        try:
            result = translate_file(source, target)
        except TranslationError as exc:
            self._show_error("Translation failed", str(exc))
            return
        self.output_box.delete("1.0", tk.END)
        self.output_box.insert(tk.END, result.code)


def main():
    app = TranslatorApp()
    app.mainloop()


if __name__ == "__main__":
    main()
