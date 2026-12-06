"""Minimal evaluator for the documented C# subset.

The v1 C# direction reads the ``result`` variable by evaluating the
subset of C# the README documents: typed variable declarations and
assignments, arithmetic and string expressions, and Console.WriteLine /
Console.Write calls. Structural lines (using, namespace, class, Main,
braces) are skipped. Anything else fails with a clear error naming the
unsupported construct, never a silent wrong value.

This is a deliberate v1 choice, recorded in the README: the article's
stated runtimes need .NET plus interop libraries, while this evaluator
lets the C# direction work with the standard library only. When a real
C# compiler is present, the core module also compiles and runs the source
to verify it executes cleanly.
"""

from __future__ import annotations

import re

from translator.errors import TranslationError

_TYPE_NAMES = ("int", "double", "float", "string", "bool", "object", "var")

_DECL_RE = re.compile(
    r"^(?:int|double|float|string|bool|object|var)\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+);$"
)
_ASSIGN_RE = re.compile(
    r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+);$"
)
_WRITE_RE = re.compile(
    r"^Console\.Write(?:Line)?\((.*)\);$"
)
_STRUCTURAL_RES = [
    re.compile(r"^using\s+[\w.]+;$"),
    re.compile(r"^namespace\s+[\w.]+$"),
    re.compile(r"^namespace\s+[\w.]+\s*\{$"),
    re.compile(r"^class\s+\w+.*$"),
    re.compile(r"^(public\s+|private\s+|internal\s+|static\s+)*class\s+\w+.*$"),
    re.compile(r"^static\s+void\s+Main\s*\(.*\)\s*\{?$"),
    re.compile(r"^(public\s+)?static\s+void\s+Main\s*\(.*\)\s*\{?$"),
    re.compile(r"^void\s+Main\s*\(.*\)\s*\{?$"),
    re.compile(r"^\{$"),
    re.compile(r"^\}$"),
    re.compile(r"^return\s+.*;$"),
    re.compile(r"^return;$"),
]


def _strip_comments(line: str) -> str:
    if "//" in line:
        line = line[: line.index("//")]
    return line.strip()


def _translate_expression(expr: str, env: dict) -> object:
    """Evaluate a C# expression in the subset using known variables."""
    expr = expr.strip()
    if expr == "null":
        return None
    if expr == "true":
        return True
    if expr == "false":
        return False
    # String literal.
    if len(expr) >= 2 and expr[0] == '"' and expr[-1] == '"':
        return bytes(expr[1:-1], "utf-8").decode("unicode_escape")
    # Integer / float literal.
    if re.fullmatch(r"-?\d+", expr):
        return int(expr)
    if re.fullmatch(r"-?\d+\.\d+", expr):
        return float(expr)
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", expr):
        if expr not in env:
            raise TranslationError(
                "C# source uses variable %r before it is assigned. "
                "The v1 subset needs each variable declared before use."
                % expr
            )
        return env[expr]
    # Arithmetic / concatenation over known variables and literals.
    translated = expr
    translated = translated.replace("true", "True").replace("false", "False")
    translated = translated.replace("null", "None")
    # Reject anything that is not an expression over the known names.
    tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", translated)
    for token in tokens:
        if token in ("True", "False", "None"):
            continue
        if token not in env:
            raise TranslationError(
                "Unsupported C# construct in expression %r: name %r is "
                "not a variable in the v1 subset. Only assignments, "
                "arithmetic, and string expressions over declared "
                "variables are supported." % (expr, token)
            )
    if re.search(r"[.;\[\]]", translated):
        raise TranslationError(
            "Unsupported C# construct in expression %r: method calls, "
            "indexing, and member access are outside the v1 subset."
            % expr
        )
    try:
        return eval(translated, {"__builtins__": {}}, dict(env))
    except Exception as exc:
        raise TranslationError(
            "Could not evaluate C# expression %r: %s. The construct is "
            "outside the v1 supported subset." % (expr, exc)
        ) from exc


def evaluate_csharp_subset(source: str) -> tuple[object, str]:
    """Evaluate C# source in the documented subset.

    Returns (result value, printed output). Raises TranslationError with
    a clear reason for anything outside the subset.
    """
    env: dict = {}
    printed: list[str] = []
    for raw_line in source.splitlines():
        line = _strip_comments(raw_line)
        if not line:
            continue
        if any(pattern.match(line) for pattern in _STRUCTURAL_RES):
            continue
        write = _WRITE_RE.match(line)
        if write:
            value = _translate_expression(write.group(1), env)
            printed.append("" if value is None else str(value))
            continue
        decl = _DECL_RE.match(line)
        if decl:
            env[decl.group(1)] = _translate_expression(decl.group(2), env)
            continue
        assign = _ASSIGN_RE.match(line)
        if assign:
            name = assign.group(1)
            if name not in env:
                raise TranslationError(
                    "C# source assigns to %r before declaring it. The "
                    "v1 subset needs each variable declared before use."
                    % name
                )
            env[name] = _translate_expression(assign.group(2), env)
            continue
        raise TranslationError(
            "Unsupported C# construct on line %r. The v1 subset covers "
            "typed declarations, assignments, arithmetic and string "
            "expressions, and Console.WriteLine. Loops, method "
            "definitions, library calls, and other constructs are "
            "outside the subset." % raw_line.strip()
        )
    if "result" not in env:
        raise TranslationError(
            "The C# source does not define a variable named 'result'. "
            "The v1 mechanism captures the variable named 'result', so "
            "a source without it cannot be translated."
        )
    return env["result"], "\n".join(printed)
