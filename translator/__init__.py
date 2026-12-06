"""Python-C# Translator: a local bidirectional translator between Python and C#.

Translation is statement by statement. The Python direction parses the
source with the ``ast`` module; the C# direction uses a hand written
tokenizer and recursive descent parser for the documented C# subset.
The translator never executes the source to produce a translation.

Standard library only. No account, no cloud, no data leaves the machine.
"""

__version__ = "2.0.0"

from translator.core import (
    TranslationResult,
    detect_language,
    translate_file,
    translate_source,
)
from translator.errors import TranslationError

__all__ = [
    "__version__",
    "TranslationError",
    "TranslationResult",
    "detect_language",
    "translate_file",
    "translate_source",
]
