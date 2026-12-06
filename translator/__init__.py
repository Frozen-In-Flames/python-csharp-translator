"""Python-C# Translator: a local bidirectional translator between Python and C#.

The translation mechanism is execute-and-emit: run the source program,
capture the variable named ``result``, and emit a complete runnable
target-language program that embeds that value and prints it.

Standard library only. No account, no cloud, no data leaves the machine.
"""

__version__ = "1.0.0"

from translator.core import (
    TranslationError,
    TranslationResult,
    detect_language,
    translate_file,
    translate_source,
)

__all__ = [
    "__version__",
    "TranslationError",
    "TranslationResult",
    "detect_language",
    "translate_file",
    "translate_source",
]
