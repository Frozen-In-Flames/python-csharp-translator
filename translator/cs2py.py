"""C# to Python translation for a documented C# subset.

A hand written tokenizer plus recursive descent parser builds a small
AST for the subset, and the emitter walks that AST to produce Python.
Anything outside the subset raises TranslationError naming the
unsupported construct. The C# source is never executed by the
translator.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from translator.errors import TranslationError

# ---------------------------------------------------------------- tokens

KEYWORDS = {
    "using", "namespace", "class", "public", "private", "protected",
    "internal", "static", "void", "int", "double", "float", "string",
    "bool", "var", "object", "char", "long", "if", "else", "while",
    "do", "for", "foreach", "in", "return", "break", "continue",
    "true", "false", "null", "new", "switch", "try", "catch", "this",
    "out", "ref", "params",
}

TYPE_NAMES = {"int", "double", "float", "string", "bool", "var",
              "object", "char", "long", "void"}

_MULTI_OPS = ["++", "--", "+=", "-=", "*=", "/=", "%=", "==", "!=",
              "<=", ">=", "&&", "||", "=>", "<<", ">>", "??"]
_SINGLE = set("+-*/%<>=!?:;,.(){}[]")


@dataclass
class Token:
    kind: str  # 'id', 'num', 'str', 'char', 'interp', 'op', 'eof'
    value: object
    pos: int


def _decode_escape(text: str, i: int) -> tuple[str, int]:
    ch = text[i]
    simple = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"',
              "'": "'", "0": "\0"}
    if ch in simple:
        return simple[ch], i + 1
    if ch == "u":
        return chr(int(text[i + 1:i + 5], 16)), i + 5
    raise TranslationError("Unsupported string escape: \\%s." % ch)


def tokenize(source: str) -> list[Token]:
    tokens: list[Token] = []
    i = 0
    n = len(source)
    while i < n:
        ch = source[i]
        if ch.isspace():
            i += 1
            continue
        if source.startswith("//", i):
            j = source.find("\n", i)
            i = n if j == -1 else j + 1
            continue
        if source.startswith("/*", i):
            j = source.find("*/", i)
            if j == -1:
                raise TranslationError("Unterminated block comment in C# source.")
            i = j + 2
            continue
        if ch == "$" and i + 1 < n and source[i + 1] == '"':
            value, i = _read_interpolated(source, i + 2)
            tokens.append(Token("interp", value, i))
            continue
        if ch == '"':
            value, i = _read_string(source, i + 1)
            tokens.append(Token("str", value, i))
            continue
        if ch == "'":
            value, i = _read_char(source, i + 1)
            tokens.append(Token("char", value, i))
            continue
        if ch.isdigit() or (ch == "." and i + 1 < n and source[i + 1].isdigit()):
            j = i
            seen_dot = False
            while j < n and (source[j].isdigit() or (source[j] == "." and not seen_dot)):
                if source[j] == ".":
                    seen_dot = True
                j += 1
            text = source[i:j]
            if j < n and source[j] in "fFdDmM":
                j += 1
            tokens.append(Token("num", float(text) if seen_dot else int(text), i))
            i = j
            continue
        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (source[j].isalnum() or source[j] == "_"):
                j += 1
            tokens.append(Token("id", source[i:j], i))
            i = j
            continue
        matched = False
        for op in _MULTI_OPS:
            if source.startswith(op, i):
                tokens.append(Token("op", op, i))
                i += len(op)
                matched = True
                break
        if matched:
            continue
        if ch in _SINGLE:
            tokens.append(Token("op", ch, i))
            i += 1
            continue
        raise TranslationError("Unexpected character in C# source: %r." % ch)
    tokens.append(Token("eof", None, n))
    return tokens


def _read_string(source: str, i: int) -> tuple[str, int]:
    out = []
    while i < len(source):
        ch = source[i]
        if ch == '"':
            return "".join(out), i + 1
        if ch == "\\":
            decoded, i = _decode_escape(source, i + 1)
            out.append(decoded)
            continue
        out.append(ch)
        i += 1
    raise TranslationError("Unterminated string literal in C# source.")


def _read_char(source: str, i: int) -> tuple[str, int]:
    if source[i] == "\\":
        decoded, j = _decode_escape(source, i + 1)
        if source[j] != "'":
            raise TranslationError("Malformed char literal in C# source.")
        return decoded, j + 1
    if source[i + 1] != "'":
        raise TranslationError(
            "Unsupported construct: multi character char literal.")
    return source[i], i + 2


def _read_interpolated(source: str, i: int):
    """Read an interpolated string body. Returns (parts, next index).

    Parts are ('text', str) or ('expr', source text of the hole).
    """
    parts = []
    buf = []
    while i < len(source):
        ch = source[i]
        if ch == '"':
            if buf:
                parts.append(("text", "".join(buf)))
            return parts, i + 1
        if ch == "{":
            if source.startswith("{{", i):
                buf.append("{")
                i += 2
                continue
            depth = 1
            j = i + 1
            while j < len(source) and depth:
                if source[j] == "{":
                    depth += 1
                elif source[j] == "}":
                    depth -= 1
                j += 1
            hole = source[i + 1:j - 1]
            if ":" in hole or "," in hole:
                raise TranslationError(
                    "Unsupported construct: interpolated string format "
                    "specifier in {%s}." % hole)
            if buf:
                parts.append(("text", "".join(buf)))
                buf = []
            parts.append(("expr", hole))
            i = j
            continue
        if ch == "}":
            if source.startswith("}}", i):
                buf.append("}")
                i += 2
                continue
            raise TranslationError("Unmatched } in interpolated string.")
        if ch == "\\":
            decoded, i = _decode_escape(source, i + 1)
            buf.append(decoded)
            continue
        buf.append(ch)
        i += 1
    raise TranslationError("Unterminated interpolated string in C# source.")


# ---------------------------------------------------------------- AST

@dataclass
class Node:
    kind: str
    args: list = field(default_factory=list)
    value: object = None


# ---------------------------------------------------------------- parser

class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.i = 0
        self.types: dict[str, str] = {}
        self.needs_math = False

    def peek(self, ahead: int = 0) -> Token:
        return self.tokens[min(self.i + ahead, len(self.tokens) - 1)]

    def next(self) -> Token:
        tok = self.tokens[self.i]
        self.i += 1
        return tok

    def at_op(self, op: str) -> bool:
        t = self.peek()
        return t.kind == "op" and t.value == op

    def at_id(self, name: str) -> bool:
        t = self.peek()
        return t.kind == "id" and t.value == name

    def expect_op(self, op: str):
        if not self.at_op(op):
            raise TranslationError(
                "Expected %r in C# source but found %r. The construct may "
                "be outside the supported subset." % (op, self.peek().value))
        self.next()

    def expect_id(self) -> str:
        t = self.peek()
        if t.kind != "id":
            raise TranslationError(
                "Expected an identifier in C# source but found %r." % t.value)
        self.next()
        return str(t.value)

    # ----- program structure -----

    def parse_program(self):
        methods = []   # list of (name, params, body stmts)
        main_body = None
        while self.peek().kind != "eof":
            if self.at_id("using"):
                while not self.at_op(";"):
                    self.next()
                self.next()
                continue
            if self.at_id("namespace"):
                self.next()
                self.expect_id()
                while self.at_op("."):
                    self.next()
                    self.expect_id()
                self.expect_op("{")
                inner_methods, inner_main = self._parse_class_region(top=False)
                methods.extend(inner_methods)
                main_body = inner_main if inner_main is not None else main_body
                self.expect_op("}")
                continue
            if self._at_class_start():
                m, b = self._parse_class_region(top=True)
                methods.extend(m)
                main_body = b if b is not None else main_body
                continue
            # Top level statements (no class wrapper).
            if main_body is None:
                main_body = []
            main_body.append(self.parse_statement())
        return methods, main_body or []

    def _at_class_start(self) -> bool:
        save = self.i
        while self.peek().kind == "id" and self.peek().value in (
                "public", "private", "protected", "internal", "static"):
            self.next()
        ok = self.at_id("class")
        self.i = save
        return ok

    def _parse_class_region(self, top: bool):
        while self.peek().kind == "id" and self.peek().value in (
                "public", "private", "protected", "internal"):
            self.next()
        if not self.at_id("class"):
            raise TranslationError(
                "Unsupported construct: expected a class declaration, "
                "found %r." % self.peek().value)
        self.next()
        self.expect_id()  # class name
        self.expect_op("{")
        methods = []
        main_body = None
        while not self.at_op("}"):
            if self.peek().kind == "eof":
                raise TranslationError("Unterminated class body in C# source.")
            name, params, body, is_main = self._parse_method()
            if is_main:
                main_body = body
            else:
                methods.append((name, params, body))
        self.next()  # closing brace
        return methods, main_body

    def _parse_method(self):
        while self.peek().kind == "id" and self.peek().value in (
                "public", "private", "protected", "internal", "static"):
            self.next()
        ret = self._parse_type()
        name = self.expect_id()
        self.expect_op("(")
        params = []
        if not self.at_op(")"):
            while True:
                ptype = self._parse_type()
                pname = self.expect_id()
                params.append(pname)
                self.types[pname] = ptype
                if self.at_op("="):
                    raise TranslationError(
                        "Unsupported construct: default parameter values "
                        "in C# methods.")
                if self.at_op(","):
                    self.next()
                    continue
                break
        self.expect_op(")")
        body = self.parse_block()
        return name, params, body, name == "Main"

    def _parse_type(self) -> str:
        t = self.peek()
        if t.kind == "id" and t.value in ("List", "Dictionary"):
            base = str(t.value)
            self.next()
            self.expect_op("<")
            inner = [self._parse_type()]
            while self.at_op(","):
                self.next()
                inner.append(self._parse_type())
            self.expect_op(">")
            result = "%s<%s>" % (base, ", ".join(inner))
        elif t.kind == "id" and t.value in TYPE_NAMES:
            result = str(t.value)
            self.next()
        elif t.kind == "id" and t.value not in KEYWORDS:
            raise TranslationError(
                "Unsupported type %r. Only the documented basic types, "
                "List<T>, Dictionary<K, V>, and arrays are in the subset."
                % t.value)
        else:
            raise TranslationError(
                "Unsupported construct near %r: expected a type name."
                % t.value)
        while self.at_op("["):
            self.next()
            self.expect_op("]")
            result += "[]"
        return result

    def _looks_like_declaration(self) -> bool:
        save = self.i
        try:
            self._parse_type()
            ok = self.peek().kind == "id" and self.peek().value not in KEYWORDS
            self.i = save
            return ok
        except TranslationError:
            self.i = save
            return False

    # ----- statements -----

    def parse_block(self) -> list:
        self.expect_op("{")
        stmts = []
        while not self.at_op("}"):
            if self.peek().kind == "eof":
                raise TranslationError("Unterminated block in C# source.")
            stmts.append(self.parse_statement())
        self.next()
        return stmts

    def parse_statement(self):
        t = self.peek()
        if self.at_op("{"):
            return Node("block", self.parse_block())
        if t.kind == "id":
            word = str(t.value)
            if word == "if":
                return self._parse_if()
            if word == "while":
                self.next()
                self.expect_op("(")
                cond = self.parse_expression()
                self.expect_op(")")
                body = self._body_as_list()
                return Node("while", [cond, body])
            if word == "do":
                self.next()
                body = self._body_as_list()
                if not self.at_id("while"):
                    raise TranslationError("Malformed do loop in C# source.")
                self.next()
                self.expect_op("(")
                cond = self.parse_expression()
                self.expect_op(")")
                self.expect_op(";")
                return Node("dowhile", [cond, body])
            if word == "for":
                return self._parse_for()
            if word == "foreach":
                return self._parse_foreach()
            if word == "return":
                self.next()
                if self.at_op(";"):
                    self.next()
                    return Node("return", [])
                expr = self.parse_expression()
                self.expect_op(";")
                return Node("return", [expr])
            if word == "break":
                self.next()
                self.expect_op(";")
                return Node("break")
            if word == "continue":
                self.next()
                self.expect_op(";")
                return Node("continue")
            if word in ("switch", "try", "class", "struct", "enum",
                        "lock", "using"):
                raise TranslationError(
                    "Unsupported C# construct: %s. It is outside the "
                    "documented subset." % word)
            if self.peek(1).kind == "id" \
                    and str(self.peek(1).value) not in KEYWORDS \
                    and word not in KEYWORDS:
                raise TranslationError(
                    "Unsupported type %r. Only the documented basic "
                    "types, List<T>, Dictionary<K, V>, and arrays are "
                    "in the subset." % word)
            if self._looks_like_declaration():
                return self._parse_declaration()
        # Expression statement or assignment.
        expr = self.parse_expression()
        if expr.kind == "postinc":
            self.expect_op(";")
            return Node("incdec", [expr.args[0]], expr.value)
        if self.at_op("=") or self._at_aug_op():
            op = str(self.next().value)
            rhs = self.parse_expression()
            self.expect_op(";")
            return Node("assign", [expr, rhs], op)
        if self.at_op("++") or self.at_op("--"):
            op = str(self.next().value)
            self.expect_op(";")
            return Node("incdec", [expr], op)
        self.expect_op(";")
        return Node("expr", [expr])

    def _at_aug_op(self) -> bool:
        t = self.peek()
        return t.kind == "op" and t.value in ("+=", "-=", "*=", "/=", "%=")

    def _body_as_list(self) -> list:
        if self.at_op("{"):
            return self.parse_block()
        return [self.parse_statement()]

    def _parse_declaration(self):
        ctype = self._parse_type()
        name = self.expect_id()
        self.types[name] = ctype
        init = None
        if self.at_op("="):
            self.next()
            init = self.parse_expression()
        self.expect_op(";")
        return Node("decl", [init] if init is not None else [], (name, ctype))

    def _parse_if(self):
        self.next()  # if
        self.expect_op("(")
        cond = self.parse_expression()
        self.expect_op(")")
        body = self._body_as_list()
        orelse: list = []
        if self.at_id("else"):
            self.next()
            if self.at_id("if"):
                orelse = [self._parse_if()]
            else:
                orelse = self._body_as_list()
        return Node("if", [cond, body, orelse])

    def _parse_for(self):
        self.next()  # for
        self.expect_op("(")
        init = None
        if not self.at_op(";"):
            if self._looks_like_declaration():
                ctype = self._parse_type()
                name = self.expect_id()
                self.types[name] = ctype
                self.expect_op("=")
                init_expr = self.parse_expression()
                init = ("decl", name, init_expr)
            else:
                target = self.parse_expression()
                self.expect_op("=")
                init = ("assign", target, self.parse_expression())
        self.expect_op(";")
        cond = None
        if not self.at_op(";"):
            cond = self.parse_expression()
        self.expect_op(";")
        incr = None
        if not self.at_op(")"):
            target = self.parse_expression()
            if target.kind == "postinc":
                incr = ("incdec", target.args[0], target.value)
            elif self._at_aug_op() or self.at_op("="):
                op = str(self.next().value)
                incr = ("assignop", target, op, self.parse_expression())
            else:
                incr = ("expr", target)
        self.expect_op(")")
        body = self._body_as_list()
        return Node("for", [init, cond, incr, body])

    def _parse_foreach(self):
        self.next()  # foreach
        self.expect_op("(")
        ctype = self._parse_type()
        name = self.expect_id()
        if not self.at_id("in"):
            raise TranslationError("Malformed foreach loop in C# source.")
        self.next()
        iterable = self.parse_expression()
        self.expect_op(")")
        body = self._body_as_list()
        return Node("foreach", [iterable, body], name)

    # ----- expressions -----

    def parse_expression(self):
        return self._parse_ternary()

    def _parse_ternary(self):
        cond = self._parse_binary(0)
        if self.at_op("?"):
            self.next()
            yes = self.parse_expression()
            self.expect_op(":")
            no = self.parse_expression()
            return Node("ternary", [cond, yes, no])
        return cond

    _BIN_LEVELS = [
        ("||",),
        ("&&",),
        ("==", "!="),
        ("<", "<=", ">", ">="),
        ("+", "-"),
        ("*", "/", "%"),
    ]

    def _parse_binary(self, level: int):
        if level >= len(self._BIN_LEVELS):
            return self._parse_unary()
        left = self._parse_binary(level + 1)
        while True:
            t = self.peek()
            if t.kind == "op" and t.value in self._BIN_LEVELS[level]:
                op = str(self.next().value)
                right = self._parse_binary(level + 1)
                left = Node("binop", [left, right], op)
            else:
                return left

    def _parse_unary(self):
        t = self.peek()
        if t.kind == "op" and t.value in ("-", "!", "+"):
            op = str(self.next().value)
            operand = self._parse_unary()
            return Node("unary", [operand], op)
        if t.kind == "op" and t.value in ("++", "--"):
            raise TranslationError(
                "Unsupported construct: prefix %s used as an expression. "
                "It is supported only as a statement or in a for loop "
                "increment." % t.value)
        if self.at_op("(") and self._looks_like_cast():
            self.next()
            ctype = self._parse_type()
            self.expect_op(")")
            operand = self._parse_unary()
            return Node("cast", [operand], ctype)
        return self._parse_postfix()

    def _looks_like_cast(self) -> bool:
        save = self.i
        try:
            self.next()  # (
            self._parse_type()
            ok = self.at_op(")")
            self.i = save
            return ok
        except TranslationError:
            self.i = save
            return False

    def _parse_postfix(self):
        expr = self._parse_primary()
        while True:
            if self.at_op("["):
                self.next()
                index = self.parse_expression()
                self.expect_op("]")
                expr = Node("index", [expr, index])
                continue
            if self.at_op("."):
                self.next()
                member = self.expect_id()
                if self.at_op("("):
                    args = self._parse_args()
                    expr = Node("methodcall", [expr] + args, member)
                else:
                    expr = Node("member", [expr], member)
                continue
            if self.at_op("("):
                args = self._parse_args()
                expr = Node("call", [expr] + args)
                continue
            if self.at_op("++") or self.at_op("--"):
                op = str(self.next().value)
                return Node("postinc", [expr], op)
            return expr

    def _parse_args(self) -> list:
        self.expect_op("(")
        args = []
        if not self.at_op(")"):
            while True:
                args.append(self.parse_expression())
                if self.at_op(","):
                    self.next()
                    continue
                break
        self.expect_op(")")
        return args

    def _parse_primary(self):
        t = self.peek()
        if t.kind == "num":
            self.next()
            return Node("num", [], t.value)
        if t.kind == "str":
            self.next()
            return Node("str", [], t.value)
        if t.kind == "char":
            self.next()
            return Node("str", [], t.value)
        if t.kind == "interp":
            self.next()
            parts = []
            for kind, value in t.value:
                if kind == "text":
                    parts.append(("text", value))
                else:
                    sub = Parser(tokenize(value))
                    parts.append(("expr", sub.parse_expression()))
            return Node("interp", [], parts)
        if self.at_op("("):
            self.next()
            expr = self.parse_expression()
            self.expect_op(")")
            return expr
        if t.kind == "id":
            word = str(t.value)
            if word == "true":
                self.next()
                return Node("bool", [], True)
            if word == "false":
                self.next()
                return Node("bool", [], False)
            if word == "null":
                self.next()
                return Node("null")
            if word == "new":
                return self._parse_new()
            if word in TYPE_NAMES and self.peek(1).kind == "op" \
                    and self.peek(1).value == ".":
                # Static access on a type name, e.g. string.Join.
                self.next()
                return Node("var", [], word)
            if word in KEYWORDS:
                raise TranslationError(
                    "Unsupported C# construct: %s. It is outside the "
                    "documented subset." % word)
            self.next()
            return Node("var", [], word)
        raise TranslationError(
            "Unsupported C# construct near %r. It is outside the "
            "documented subset." % t.value)

    def _parse_new(self):
        self.next()  # new
        ctype = self._parse_type()
        if self.at_op("("):
            args = self._parse_args()
            if len(args) == 1:
                # new List<T>(collection) and similar wrappers: the
                # wrapped collection is the value.
                return args[0]
            if not args:
                return Node("newlist", [], ctype)
            raise TranslationError(
                "Unsupported construct: new %s with %d constructor "
                "arguments is outside the subset." % (ctype, len(args)))
        if self.at_op("{"):
            self.next()
            items = []
            dict_entries = []
            while not self.at_op("}"):
                if self.at_op("["):
                    self.next()
                    key = self.parse_expression()
                    self.expect_op("]")
                    self.expect_op("=")
                    value = self.parse_expression()
                    dict_entries.append((key, value))
                elif self.at_op("{"):
                    self.next()
                    key = self.parse_expression()
                    self.expect_op(",")
                    value = self.parse_expression()
                    self.expect_op("}")
                    dict_entries.append((key, value))
                else:
                    items.append(self.parse_expression())
                if self.at_op(","):
                    self.next()
                    continue
                break
            self.expect_op("}")
            if dict_entries:
                return Node("newdict", dict_entries, ctype)
            return Node("newlist", items, ctype)
        if self.at_op("["):
            self.next()
            size = None
            if not self.at_op("]"):
                size = self.parse_expression()
            self.expect_op("]")
            if self.at_op("{"):
                self.next()
                items = []
                while not self.at_op("}"):
                    items.append(self.parse_expression())
                    if self.at_op(","):
                        self.next()
                        continue
                    break
                self.expect_op("}")
                return Node("newlist", items, ctype)
            return Node("newarray", [size] if size else [], ctype)
        raise TranslationError(
            "Unsupported construct: new %s without an initializer is "
            "outside the subset." % ctype)


# ---------------------------------------------------------------- emitter

class Emitter:
    def __init__(self, parser: Parser):
        self.types = parser.types
        self.needs_math = False

    def emit_program(self, methods, main_body) -> str:
        lines: list[str] = []
        body_lines: list[str] = []
        for name, params, body in methods:
            body_lines.append("def %s(%s):" % (name, ", ".join(params)))
            if body:
                body_lines.extend(self._block(body, 1))
            else:
                body_lines.append("    pass")
            body_lines.append("")
            body_lines.append("")
        if main_body:
            body_lines.extend(self._block(main_body, 0))
        if self.needs_math:
            lines.append("import math")
            lines.append("")
        lines.extend(body_lines)
        text = "\n".join(lines).rstrip("\n")
        return text + "\n"

    def _block(self, stmts, depth) -> list[str]:
        lines: list[str] = []
        for stmt in stmts:
            lines.extend(self._stmt(stmt, depth))
        return lines

    def _stmt(self, node: Node, depth: int) -> list[str]:
        pad = "    " * depth
        kind = node.kind
        if kind == "block":
            return self._block(node.args, depth)
        if kind == "decl":
            name, _ctype = node.value
            if node.args:
                return ["%s%s = %s" % (pad, name, self._expr(node.args[0]))]
            return ["%s%s = None" % (pad, name)]
        if kind == "assign":
            target, rhs = node.args
            op = node.value
            tcode = self._expr(target)
            rcode = self._expr(rhs)
            if op == "=":
                return ["%s%s = %s" % (pad, tcode, rcode)]
            if op == "/=":
                if self._type_of(target) == "double":
                    return ["%s%s /= %s" % (pad, tcode, rcode)]
                return ["%s%s //= %s" % (pad, tcode, rcode)]
            return ["%s%s %s %s" % (pad, tcode, op, rcode)]
        if kind == "incdec":
            op = "+=" if node.value == "++" else "-="
            return ["%s%s %s 1" % (pad, self._expr(node.args[0]), op)]
        if kind == "expr":
            return [pad + self._expr_stmt(node.args[0])]
        if kind == "return":
            if node.args:
                return ["%sreturn %s" % (pad, self._expr(node.args[0]))]
            return [pad + "return"]
        if kind == "break":
            return [pad + "break"]
        if kind == "continue":
            return [pad + "continue"]
        if kind == "if":
            cond, body, orelse = node.args
            lines = ["%sif %s:" % (pad, self._expr(cond))]
            lines.extend(self._block(body, depth + 1) or [pad + "    pass"])
            if orelse:
                if len(orelse) == 1 and orelse[0].kind == "if":
                    sub = self._stmt(orelse[0], depth)
                    sub[0] = pad + "el" + sub[0][len(pad):]
                    lines.extend(sub)
                else:
                    lines.append(pad + "else:")
                    lines.extend(self._block(orelse, depth + 1)
                                 or [pad + "    pass"])
            return lines
        if kind == "while":
            cond, body = node.args
            lines = ["%swhile %s:" % (pad, self._expr(cond))]
            lines.extend(self._block(body, depth + 1) or [pad + "    pass"])
            return lines
        if kind == "dowhile":
            cond, body = node.args
            lines = [pad + "while True:"]
            lines.extend(self._block(body, depth + 1))
            lines.append("%s    if not (%s):" % (pad, self._expr(cond)))
            lines.append(pad + "        break")
            return lines
        if kind == "foreach":
            iterable, body = node.args
            lines = ["%sfor %s in %s:"
                     % (pad, node.value, self._expr(iterable))]
            lines.extend(self._block(body, depth + 1) or [pad + "    pass"])
            return lines
        if kind == "for":
            return self._for(node, depth)
        raise TranslationError("Internal: unknown statement kind %s." % kind)

    def _for(self, node: Node, depth: int) -> list[str]:
        pad = "    " * depth
        init, cond, incr, body = node.args
        range_form = self._range_form(init, cond, incr)
        if range_form is not None:
            var, args = range_form
            lines = ["%sfor %s in range(%s):"
                     % (pad, var, ", ".join(args))]
            lines.extend(self._block(body, depth + 1) or [pad + "    pass"])
            return lines
        lines: list[str] = []
        if init is not None:
            if init[0] == "decl":
                lines.append("%s%s = %s" % (pad, init[1], self._expr(init[2])))
            else:
                lines.append("%s%s = %s" % (pad, self._expr(init[1]),
                                            self._expr(init[2])))
        cond_code = self._expr(cond) if cond is not None else "True"
        lines.append("%swhile %s:" % (pad, cond_code))
        lines.extend(self._block(body, depth + 1))
        if incr is not None:
            if incr[0] == "incdec":
                op = "+=" if incr[2] == "++" else "-="
                lines.append("%s    %s %s 1" % (pad, self._expr(incr[1]), op))
            elif incr[0] == "assignop":
                target, op, rhs = incr[1], incr[2], incr[3]
                tcode = self._expr(target)
                if op == "=":
                    lines.append("%s    %s = %s" % (pad, tcode, self._expr(rhs)))
                elif op == "/=" and self._type_of(target) != "double":
                    lines.append("%s    %s //= %s" % (pad, tcode, self._expr(rhs)))
                else:
                    lines.append("%s    %s %s %s" % (pad, tcode, op, self._expr(rhs)))
            else:
                lines.append(pad + "    " + self._expr_stmt(incr[1]))
        if len(lines) == (2 if init is not None else 1):
            lines.append(pad + "    pass")
        return lines

    def _range_form(self, init, cond, incr):
        """Detect for (int i = A; i < B; i++) style loops."""
        if init is None or cond is None or incr is None:
            return None
        if init[0] != "decl":
            return None
        var = init[1]
        start = init[2]
        if incr[0] != "incdec" or incr[1].kind != "var" or incr[1].value != var:
            return None
        if cond.kind != "binop" or cond.args[0].kind != "var" \
                or cond.args[0].value != var:
            return None
        stop = cond.args[1]
        if incr[2] == "++" and cond.value == "<":
            return var, [self._expr(start), self._expr(stop)]
        if incr[2] == "++" and cond.value == "<=":
            return var, [self._expr(start),
                         "%s + 1" % self._expr(stop)]
        if incr[2] == "--" and cond.value == ">":
            return var, [self._expr(start), self._expr(stop), "-1"]
        if incr[2] == "--" and cond.value == ">=":
            return var, [self._expr(start),
                         "%s - 1" % self._expr(stop), "-1"]
        return None

    def _type_of(self, node: Node):
        if node.kind == "var":
            return self.types.get(node.value)
        return None

    # ----- expressions -----

    def _expr_stmt(self, node: Node) -> str:
        if node.kind == "methodcall":
            return self._method_call(node, as_stmt=True)
        if node.kind == "call":
            return self._call(node)
        return self._expr(node)

    def _expr(self, node: Node) -> str:
        kind = node.kind
        if kind == "num":
            return repr(node.value)
        if kind == "str":
            return repr(node.value)
        if kind == "bool":
            return "True" if node.value else "False"
        if kind == "null":
            return "None"
        if kind == "var":
            return str(node.value)
        if kind == "binop":
            return self._binop(node)
        if kind == "unary":
            operand = self._expr(node.args[0])
            if node.value == "!":
                return "(not %s)" % operand
            return "(%s%s)" % (node.value, operand)
        if kind == "ternary":
            cond, yes, no = node.args
            return "(%s if %s else %s)" % (self._expr(yes),
                                           self._expr(cond),
                                           self._expr(no))
        if kind == "cast":
            target = node.value
            operand = self._expr(node.args[0])
            if target in ("int", "long"):
                return "int(%s)" % operand
            if target in ("double", "float"):
                return "float(%s)" % operand
            if target == "string":
                return "str(%s)" % operand
            return operand
        if kind == "index":
            return "%s[%s]" % (self._expr(node.args[0]),
                               self._expr(node.args[1]))
        if kind == "member":
            return self._member(node)
        if kind == "methodcall":
            return self._method_call(node, as_stmt=False)
        if kind == "call":
            return self._call(node)
        if kind == "newlist":
            return "[%s]" % ", ".join(self._expr(i) for i in node.args)
        if kind == "newdict":
            return "{%s}" % ", ".join(
                "%s: %s" % (self._expr(k), self._expr(v))
                for k, v in node.args)
        if kind == "newarray":
            if node.args:
                return "[None] * (%s)" % self._expr(node.args[0])
            return "[]"
        if kind == "interp":
            return self._interp(node)
        if kind == "postinc":
            raise TranslationError(
                "Unsupported construct: postfix %s used as an "
                "expression. It is supported only as a statement or in "
                "a for loop increment." % node.value)
        raise TranslationError("Internal: unknown expression kind %s." % kind)

    def _binop(self, node: Node) -> str:
        left, right = node.args
        op = node.value
        lcode = self._expr(left)
        rcode = self._expr(right)
        if op == "/":
            if self._type_of(left) in ("int", "long") and \
                    self._type_of(right) in ("int", "long"):
                return "(%s // %s)" % (lcode, rcode)
            if left.kind == "num" and isinstance(left.value, int) and \
                    right.kind == "num" and isinstance(right.value, int):
                return "(%s // %s)" % (lcode, rcode)
            return "(%s / %s)" % (lcode, rcode)
        mapping = {"&&": "and", "||": "or"}
        return "(%s %s %s)" % (lcode, mapping.get(op, op), rcode)

    def _member(self, node: Node) -> str:
        base = node.args[0]
        name = node.value
        if base.kind == "var" and base.value == "Math":
            if name == "PI":
                self.needs_math = True
                return "math.pi"
            if name == "E":
                self.needs_math = True
                return "math.e"
            raise TranslationError("Unsupported member: Math.%s." % name)
        if name in ("Length", "Count"):
            return "len(%s)" % self._expr(base)
        raise TranslationError(
            "Unsupported member access: .%s. Only Length and Count are "
            "in the subset." % name)

    def _call(self, node: Node) -> str:
        func = node.args[0]
        args = node.args[1:]
        if func.kind == "var":
            return "%s(%s)" % (func.value,
                               ", ".join(self._expr(a) for a in args))
        raise TranslationError("Unsupported call target in C# source.")

    def _method_call(self, node: Node, as_stmt: bool) -> str:
        base = node.args[0]
        args = node.args[1:]
        name = node.value
        if base.kind == "var" and base.value == "Console":
            if name in ("WriteLine", "Write"):
                return self._console_write(name, args)
            raise TranslationError("Unsupported Console method: %s." % name)
        if base.kind == "var" and base.value == "Math":
            return self._math_call(name, args)
        if base.kind == "var" and base.value == "string":
            if name == "Join" and len(args) == 2:
                return "%s.join(%s)" % (self._expr(args[0]),
                                        self._expr(args[1]))
            raise TranslationError("Unsupported string method: %s." % name)
        bcode = self._expr(base)
        mapping = {"ToUpper": "upper", "ToLower": "lower", "Trim": "strip",
                   "TrimStart": "lstrip", "TrimEnd": "rstrip",
                   "Replace": "replace", "StartsWith": "startswith",
                   "EndsWith": "endswith", "Split": "split",
                   "ToString": None}
        if name in mapping:
            if name == "ToString":
                return "str(%s)" % bcode
            return "%s.%s(%s)" % (bcode, mapping[name],
                                  ", ".join(self._expr(a) for a in args))
        if name in ("Max", "Min") and not args:
            return "%s(%s)" % (name.lower(), bcode)
        if name == "Contains" and len(args) == 1:
            return "(%s in %s)" % (self._expr(args[0]), bcode)
        if name == "IndexOf" and len(args) == 1:
            return "%s.find(%s)" % (bcode, self._expr(args[0]))
        if name == "Add" and len(args) == 1:
            if not as_stmt:
                raise TranslationError(
                    "Unsupported construct: List.Add used as an "
                    "expression; it maps to append, a statement.")
            return "%s.append(%s)" % (bcode, self._expr(args[0]))
        raise TranslationError(
            "Unsupported method call: %s(). Only documented methods are "
            "in the subset." % name)

    def _console_write(self, name: str, args: list) -> str:
        suffix = "" if name == "WriteLine" else ", end=\"\""
        if not args:
            return "print()"
        if len(args) == 1:
            return "print(%s%s)" % (self._expr(args[0]), suffix)
        first = args[0]
        if first.kind == "str" and "{" in str(first.value):
            template = str(first.value)
            out = []
            rest = args[1:]
            i = 0
            while i < len(template):
                if template[i] == "{":
                    j = template.index("}", i)
                    idx = int(template[i + 1:j])
                    if idx >= len(rest):
                        raise TranslationError(
                            "Console.WriteLine format index {%d} has no "
                            "matching argument." % idx)
                    out.append("{%s}" % self._expr(rest[idx]))
                    i = j + 1
                else:
                    out.append(template[i])
                    i += 1
            return "print(f\"%s\"%s)" % ("".join(out), suffix)
        raise TranslationError(
            "Unsupported Console.%s call with %d arguments. Only a "
            "single value or a format string with arguments is in the "
            "subset." % (name, len(args)))

    def _math_call(self, name: str, args: list) -> str:
        simple = {"Sqrt": "math.sqrt", "Floor": "math.floor",
                  "Ceiling": "math.ceil", "Pow": "math.pow",
                  "Sin": "math.sin", "Cos": "math.cos",
                  "Tan": "math.tan", "Exp": "math.exp",
                  "Log": "math.log"}
        if name in simple:
            self.needs_math = True
            return "%s(%s)" % (simple[name],
                               ", ".join(self._expr(a) for a in args))
        if name == "Abs":
            return "abs(%s)" % self._expr(args[0])
        if name == "Min":
            return "min(%s)" % ", ".join(self._expr(a) for a in args)
        if name == "Max":
            return "max(%s)" % ", ".join(self._expr(a) for a in args)
        raise TranslationError("Unsupported Math method: Math.%s." % name)

    def _interp(self, node: Node) -> str:
        out = []
        for kind, value in node.value:
            if kind == "text":
                text = str(value).replace("\\", "\\\\").replace('"', '\\"')
                text = text.replace("{", "{{").replace("}", "}}")
                out.append(text)
            else:
                out.append("{%s}" % self._expr(value))
        return 'f"%s"' % "".join(out)


def translate_csharp(source: str) -> tuple[str, list[str]]:
    """Translate C# source (documented subset) to Python."""
    if not source.strip():
        raise TranslationError("The source file is empty. Nothing to translate.")
    parser = Parser(tokenize(source))
    methods, main_body = parser.parse_program()
    emitter = Emitter(parser)
    code = emitter.emit_program(methods, main_body)
    return code, []
