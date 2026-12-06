"""Python to C# translation by AST analysis.

The source is parsed with Python's ``ast`` module and translated
statement by statement. The source program is never executed by the
translator: loops stay loops, functions stay functions, and the emitted
C# contains the translated logic, not a computed answer.

Anything outside the documented subset raises TranslationError naming
the unsupported construct.
"""

from __future__ import annotations

import ast

from translator.errors import TranslationError

_INDENT = "    "

_MATH_FUNCS = {
    "sqrt": "Math.Sqrt",
    "fabs": "Math.Abs",
    "pow": "Math.Pow",
    "sin": "Math.Sin",
    "cos": "Math.Cos",
    "tan": "Math.Tan",
    "exp": "Math.Exp",
    "log": "Math.Log",
}

_CONSTRUCT_NAMES = {
    "ClassDef": "class definition",
    "AsyncFunctionDef": "async function definition",
    "Lambda": "lambda",
    "ListComp": "list comprehension",
    "DictComp": "dictionary comprehension",
    "SetComp": "set comprehension",
    "GeneratorExp": "generator expression",
    "Try": "try/except",
    "With": "with statement",
    "Global": "global statement",
    "Nonlocal": "nonlocal statement",
    "Await": "await expression",
    "Yield": "yield expression",
    "Slice": "slice",
    "Starred": "starred expression",
    "NamedExpr": "assignment expression (walrus)",
}


def _construct_name(node: ast.AST) -> str:
    return _CONSTRUCT_NAMES.get(type(node).__name__, type(node).__name__)


_STRING_METHODS = {
    "upper": "ToUpper",
    "lower": "ToLower",
    "strip": "Trim",
    "lstrip": "TrimStart",
    "rstrip": "TrimEnd",
    "replace": "Replace",
    "startswith": "StartsWith",
    "endswith": "EndsWith",
    "find": "IndexOf",
}


def _elem(cs_type: str) -> str:
    if cs_type.startswith("List<") and cs_type.endswith(">"):
        return cs_type[5:-1]
    if cs_type.startswith("Dictionary<"):
        inner = cs_type[len("Dictionary<"):-1]
        return inner.split(", ")[-1]
    return "object"


def _is_list(cs_type: str) -> bool:
    return cs_type.startswith("List<") or cs_type.endswith("[]")


def _cs_escape(text: str) -> str:
    out = []
    for ch in text:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\0":
            out.append("\\0")
        else:
            out.append(ch)
    return "".join(out)


class PyToCs:
    def __init__(self, tree: ast.Module):
        self.tree = tree
        self.functions: dict[str, tuple[list[str], str]] = {}
        self.limitations: list[str] = []
        self._collect_functions()

    # ---------- function signature inference ----------

    def _collect_functions(self):
        # Module level variable types, inferred in order, used to type
        # call site arguments.
        module_env: dict[str, str] = {}
        for node in self.tree.body:
            if isinstance(node, ast.Assign):
                t = self._infer(node.value, module_env)
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        module_env[target.id] = t
        for node in self.tree.body:
            if isinstance(node, ast.FunctionDef):
                params = self._infer_params(node, module_env)
                env = dict(params)
                self._seed_local_env(node, env)
                ret = "void"
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Return) and sub.value is not None:
                        ret = self._infer(sub.value, env)
                        break
                self.functions[node.name] = (
                    [params[a.arg] for a in node.args.args], ret)

    def _seed_local_env(self, func: ast.FunctionDef, env: dict):
        for node in func.body:
            if isinstance(node, ast.Assign):
                t = self._infer(node.value, env)
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        env[target.id] = t

    def _infer_params(self, func: ast.FunctionDef, module_env: dict) -> dict:
        params: dict[str, str] = {}
        args = func.args.args
        defaults = func.args.defaults
        offset = len(args) - len(defaults)
        for i, arg in enumerate(args):
            if i >= offset:
                params[arg.arg] = self._infer(defaults[i - offset], module_env)
        # Call sites anywhere in the module. An argument whose type
        # cannot be inferred (object) does not count as evidence.
        for node in ast.walk(self.tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == func.name):
                for arg, value in zip(args, node.args):
                    inferred = self._infer(value, module_env)
                    if arg.arg not in params and inferred != "object":
                        params[arg.arg] = inferred
        # Usage inside the body: string methods imply string, range or
        # indexing implies int. Usage evidence upgrades an object.
        for node in ast.walk(func):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                if node.attr in _STRING_METHODS or node.attr in ("split", "join"):
                    if params.get(node.value.id) in (None, "object"):
                        params[node.value.id] = "string"
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == "range":
                for value in node.args:
                    if isinstance(value, ast.Name):
                        if params.get(value.id) in (None, "object"):
                            params[value.id] = "int"
        for arg in args:
            if arg.arg not in params:
                params[arg.arg] = "object"
                self.limitations.append(
                    "Parameter %s of function %s: type could not be "
                    "inferred, emitted as object." % (arg.arg, func.name))
        return params

    # ---------- type inference ----------

    def _infer(self, node: ast.AST, env: dict) -> str:
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool):
                return "bool"
            if isinstance(node.value, int):
                return "int"
            if isinstance(node.value, float):
                return "double"
            if isinstance(node.value, str):
                return "string"
            if node.value is None:
                return "object"
            return "object"
        if isinstance(node, ast.Name):
            return env.get(node.id, "object")
        if isinstance(node, ast.BinOp):
            lt = self._infer(node.left, env)
            rt = self._infer(node.right, env)
            if isinstance(node.op, ast.Add) and (lt == "string" or rt == "string"):
                return "string"
            if lt == "double" or rt == "double" or isinstance(node.op, ast.Div):
                return "double"
            if lt == "int" and rt == "int":
                return "int"
            return lt if lt != "object" else rt
        if isinstance(node, (ast.Compare, ast.BoolOp)):
            return "bool"
        if isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.Not):
                return "bool"
            return self._infer(node.operand, env)
        if isinstance(node, ast.Call):
            return self._infer_call(node, env)
        if isinstance(node, ast.List):
            if node.elts:
                return "List<%s>" % self._infer(node.elts[0], env)
            return "List<object>"
        if isinstance(node, ast.Dict):
            kt = self._infer(node.keys[0], env) if node.keys and node.keys[0] else "object"
            vt = self._infer(node.values[0], env) if node.values else "object"
            return "Dictionary<%s, %s>" % (kt, vt)
        if isinstance(node, ast.Subscript):
            return _elem(self._infer(node.value, env))
        if isinstance(node, ast.JoinedStr):
            return "string"
        if isinstance(node, ast.IfExp):
            return self._infer(node.body, env)
        if isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name) and node.value.id == "math":
                if node.attr == "pi":
                    return "double"
                return "double"
            base = self._infer(node.value, env)
            if node.attr in _STRING_METHODS:
                return "int" if node.attr == "find" else "string"
            return base
        return "object"

    def _infer_call(self, node: ast.Call, env: dict) -> str:
        func = node.func
        if isinstance(func, ast.Name):
            name = func.id
            if name == "len":
                return "int"
            if name == "str":
                return "string"
            if name == "int":
                return "int"
            if name == "float":
                return "double"
            if name == "abs":
                return self._infer(node.args[0], env) if node.args else "int"
            if name in ("min", "max"):
                return self._infer(node.args[0], env) if node.args else "int"
            if name in self.functions:
                return self.functions[name][1]
            return "object"
        if isinstance(func, ast.Attribute):
            if isinstance(func.value, ast.Name) and func.value.id == "math":
                if func.attr in ("floor", "ceil"):
                    return "int"
                return "double"
            if func.attr == "split":
                return "List<string>"
            if func.attr == "join":
                return "string"
            if func.attr in _STRING_METHODS:
                return "int" if func.attr == "find" else "string"
        return "object"

    # ---------- main entry ----------

    def translate(self) -> str:
        methods: list[str] = []
        main_body: list[str] = []
        env: dict[str, str] = {}
        for node in self.tree.body:
            if isinstance(node, ast.FunctionDef):
                methods.append(self._function(node))
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name != "math":
                        raise TranslationError(
                            "Unsupported import %r. Only 'import math' is "
                            "in the supported subset." % alias.name)
            elif isinstance(node, ast.ImportFrom):
                raise TranslationError(
                    "Unsupported construct: from-import of module %r. "
                    "Only 'import math' is in the supported subset."
                    % node.module)
            else:
                main_body.extend(self._stmt(node, env, 2))
        lines = [
            "// Translated from Python by the Python-C# Translator.",
            "using System;",
            "using System.Collections.Generic;",
            "using System.Linq;",
            "",
            "class Program",
            "{",
        ]
        for method in methods:
            lines.extend(method)
            lines.append("")
        lines.append("    static void Main()")
        lines.append("    {")
        lines.extend(main_body)
        lines.append("    }")
        lines.append("}")
        lines.append("")
        return "\n".join(lines)

    # ---------- functions ----------

    def _function(self, node: ast.FunctionDef) -> list[str]:
        param_types, ret = self.functions[node.name]
        env: dict[str, str] = {}
        params = []
        for arg, ptype in zip(node.args.args, param_types):
            env[arg.arg] = ptype
            params.append("%s %s" % (ptype, arg.arg))
        if node.args.vararg or node.args.kwarg or node.args.kwonlyargs:
            raise TranslationError(
                "Unsupported construct in function %s: *args, **kwargs, "
                "and keyword-only parameters are outside the subset."
                % node.name)
        lines = ["    static %s %s(%s)" % (ret, node.name, ", ".join(params)),
                 "    {"]
        for stmt in node.body:
            lines.extend(self._stmt(stmt, env, 2))
        lines.append("    }")
        return lines

    # ---------- statements ----------

    def _block(self, stmts, env, depth):
        lines: list[str] = []
        for stmt in stmts:
            lines.extend(self._stmt(stmt, env, depth))
        return lines

    def _stmt(self, node: ast.AST, env: dict, depth: int) -> list[str]:
        pad = _INDENT * depth
        if isinstance(node, ast.Assign):
            return self._assign(node, env, depth)
        if isinstance(node, ast.AugAssign):
            return self._aug_assign(node, env, depth)
        if isinstance(node, ast.Expr):
            if isinstance(node.value, ast.Call):
                return [pad + self._call_stmt(node.value, env)]
            return [pad + self._expr(node.value, env) + ";"]
        if isinstance(node, ast.If):
            return self._if(node, env, depth)
        if isinstance(node, ast.While):
            if node.orelse:
                raise TranslationError(
                    "Unsupported construct: while/else is outside the "
                    "supported subset.")
            lines = [pad + "while (%s)" % self._expr(node.test, env),
                     pad + "{"]
            lines.extend(self._block(node.body, env, depth + 1))
            lines.append(pad + "}")
            return lines
        if isinstance(node, ast.For):
            return self._for(node, env, depth)
        if isinstance(node, ast.Return):
            if node.value is None:
                return [pad + "return;"]
            return [pad + "return %s;" % self._expr(node.value, env)]
        if isinstance(node, ast.Break):
            return [pad + "break;"]
        if isinstance(node, ast.Continue):
            return [pad + "continue;"]
        if isinstance(node, ast.Pass):
            return [pad + "// pass"]
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name != "math":
                    raise TranslationError(
                        "Unsupported import %r. Only 'import math' is in "
                        "the supported subset." % alias.name)
            return []
        raise TranslationError(
            "Unsupported Python construct: %s. It is outside the "
            "documented subset." % _construct_name(node))

    def _assign(self, node: ast.Assign, env: dict, depth: int) -> list[str]:
        pad = _INDENT * depth
        # Tuple unpacking: a, b = expr, expr  or  a, b = some_tuple
        if len(node.targets) == 1 and isinstance(node.targets[0], ast.Tuple):
            targets = node.targets[0].elts
            if isinstance(node.value, ast.Tuple):
                values = node.value.elts
                if len(values) != len(targets):
                    raise TranslationError(
                        "Unsupported assignment: tuple of %d values to %d "
                        "targets." % (len(values), len(targets)))
                lines = []
                temps = []
                for i, value in enumerate(values):
                    t = self._infer(value, env)
                    temps.append(("_tmp%d" % i, t, self._expr(value, env)))
                for name, t, code in temps:
                    lines.append("%s%s %s = %s;" % (pad, t, name, code))
                for target, (name, _t, _c) in zip(targets, temps):
                    lines.extend(self._assign_target(target, name, env, depth))
                return lines
            # a, b = expr (single value): only swap via subscript-free
            # names is not supported for arbitrary tuples.
            raise TranslationError(
                "Unsupported assignment: tuple unpacking of a single "
                "expression is outside the subset; unpack a tuple "
                "literal instead.")
        value_type = self._infer(node.value, env)
        code = self._expr(node.value, env)
        lines = []
        for target in node.targets:
            lines.extend(self._assign_target(target, code, env, depth,
                                             value_type))
        return lines

    def _assign_target(self, target, code, env, depth, value_type=None):
        pad = _INDENT * depth
        if isinstance(target, ast.Name):
            if target.id not in env:
                t = value_type or "object"
                env[target.id] = t
                return ["%s%s %s = %s;" % (pad, t, target.id, code)]
            return ["%s%s = %s;" % (pad, target.id, code)]
        if isinstance(target, ast.Subscript):
            base = self._expr(target.value, env)
            index = self._index(target, env)
            return ["%s%s[%s] = %s;" % (pad, base, index, code)]
        raise TranslationError(
            "Unsupported assignment target: %s." % type(target).__name__)

    def _aug_assign(self, node: ast.AugAssign, env: dict, depth: int) -> list[str]:
        pad = _INDENT * depth
        op = {ast.Add: "+=", ast.Sub: "-=", ast.Mult: "*=", ast.Mod: "%=",
              ast.FloorDiv: "//="}.get(type(node.op))
        target_code = self._target_code(node.target, env)
        if isinstance(node.op, ast.Div):
            t = self._infer(node.target, env) if isinstance(node.target, ast.Name) else "object"
            if t != "double":
                raise TranslationError(
                    "Unsupported construct: /= on a %s variable. Python "
                    "true division changes the type; declare the variable "
                    "as a float first." % t)
            op = "/="
        if op is None:
            raise TranslationError(
                "Unsupported augmented assignment operator: %s."
                % type(node.op).__name__)
        if op == "//=":
            t = self._infer(node.target, env) if isinstance(node.target, ast.Name) else "object"
            rhs = self._expr(node.value, env)
            if t == "double":
                return ["%s%s = Math.Floor(%s / %s);"
                        % (pad, target_code, target_code, rhs)]
            return ["%s%s /= %s;" % (pad, target_code, rhs)]
        return ["%s%s %s %s;" % (pad, target_code, op, self._expr(node.value, env))]

    def _target_code(self, target, env) -> str:
        if isinstance(target, ast.Name):
            return target.id
        if isinstance(target, ast.Subscript):
            return "%s[%s]" % (self._expr(target.value, env),
                               self._index(target, env))
        raise TranslationError(
            "Unsupported assignment target: %s." % type(target).__name__)

    def _if(self, node: ast.If, env: dict, depth: int) -> list[str]:
        pad = _INDENT * depth
        lines = [pad + "if (%s)" % self._expr(node.test, env), pad + "{"]
        lines.extend(self._block(node.body, env, depth + 1))
        lines.append(pad + "}")
        orelse = node.orelse
        while orelse:
            if len(orelse) == 1 and isinstance(orelse[0], ast.If):
                sub = orelse[0]
                lines[-1] = pad + "} else if (%s)" % self._expr(sub.test, env)
                lines.append(pad + "{")
                lines.extend(self._block(sub.body, env, depth + 1))
                lines.append(pad + "}")
                orelse = sub.orelse
            else:
                lines[-1] = pad + "} else"
                lines.append(pad + "{")
                lines.extend(self._block(orelse, env, depth + 1))
                lines.append(pad + "}")
                orelse = []
        return lines

    def _for(self, node: ast.For, env: dict, depth: int) -> list[str]:
        pad = _INDENT * depth
        if node.orelse:
            raise TranslationError(
                "Unsupported construct: for/else is outside the "
                "supported subset.")
        if not isinstance(node.target, ast.Name):
            raise TranslationError(
                "Unsupported construct: for loop target must be a single "
                "variable name in the subset.")
        var = node.target.id
        it = node.iter
        if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) \
                and it.func.id == "range":
            args = [self._expr(a, env) for a in it.args]
            if len(args) == 1:
                start, stop, step = "0", args[0], "1"
            elif len(args) == 2:
                start, stop, step = args[0], args[1], "1"
            elif len(args) == 3:
                start, stop, step = args
            else:
                raise TranslationError("range() takes 1 to 3 arguments.")
            negative = step.startswith("-")
            cond_op = ">" if negative else "<"
            env[var] = "int"
            lines = ["%sfor (int %s = %s; %s %s %s; %s += %s)"
                     % (pad, var, start, var, cond_op, stop, var, step),
                     pad + "{"]
            lines.extend(self._block(node.body, env, depth + 1))
            lines.append(pad + "}")
            return lines
        iter_type = self._infer(it, env)
        iter_code = self._expr(it, env)
        elem = _elem(iter_type) if _is_list(iter_type) else "object"
        if elem == "object" and iter_type == "string":
            elem = "char"
        env[var] = elem
        lines = ["%sforeach (var %s in %s)" % (pad, var, iter_code), pad + "{"]
        lines.extend(self._block(node.body, env, depth + 1))
        lines.append(pad + "}")
        return lines

    # ---------- expressions ----------

    def _index(self, node: ast.Subscript, env) -> str:
        sl = node.slice
        if isinstance(sl, ast.Slice):
            raise TranslationError(
                "Unsupported construct: slicing is outside the supported "
                "subset.")
        code = self._expr(sl, env)
        neg_value = None
        if isinstance(sl, ast.Constant) and isinstance(sl.value, int) \
                and sl.value < 0:
            neg_value = sl.value
        if isinstance(sl, ast.UnaryOp) and isinstance(sl.op, ast.USub) \
                and isinstance(sl.operand, ast.Constant) \
                and isinstance(sl.operand.value, int):
            neg_value = -sl.operand.value
        if neg_value is not None:
            base_type = self._infer(node.value, env)
            prop = "Count" if _is_list(base_type) or base_type.startswith("Dictionary") else "Length"
            base = self._expr(node.value, env)
            return "%s.%s - %d" % (base, prop, -neg_value)
        return code

    def _expr(self, node: ast.AST, env: dict) -> str:
        if isinstance(node, ast.Constant):
            return self._constant(node.value)
        if isinstance(node, ast.Name):
            if node.id == "True":
                return "true"
            if node.id == "False":
                return "false"
            if node.id == "None":
                return "null"
            return node.id
        if isinstance(node, ast.BinOp):
            return self._binop(node, env)
        if isinstance(node, ast.BoolOp):
            op = " && " if isinstance(node.op, ast.And) else " || "
            return "(" + op.join(self._expr(v, env) for v in node.values) + ")"
        if isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.Not):
                return "(!%s)" % self._expr(node.operand, env)
            if isinstance(node.op, ast.USub):
                return "(-%s)" % self._expr(node.operand, env)
            if isinstance(node.op, ast.UAdd):
                return "(+%s)" % self._expr(node.operand, env)
            raise TranslationError(
                "Unsupported unary operator: %s." % type(node.op).__name__)
        if isinstance(node, ast.Compare):
            return self._compare(node, env)
        if isinstance(node, ast.Call):
            return self._call_expr(node, env)
        if isinstance(node, ast.List):
            if not node.elts:
                return "new List<object>()"
            elem = self._infer(node.elts[0], env)
            items = ", ".join(self._expr(e, env) for e in node.elts)
            return "new List<%s> { %s }" % (elem, items)
        if isinstance(node, ast.Dict):
            if not node.keys:
                return "new Dictionary<object, object>()"
            kt = self._infer(node.keys[0], env)
            vt = self._infer(node.values[0], env)
            items = ", ".join(
                "[%s] = %s" % (self._expr(k, env), self._expr(v, env))
                for k, v in zip(node.keys, node.values) if k is not None)
            return "new Dictionary<%s, %s> { %s }" % (kt, vt, items)
        if isinstance(node, ast.Subscript):
            return "%s[%s]" % (self._expr(node.value, env),
                               self._index(node, env))
        if isinstance(node, ast.JoinedStr):
            return self._fstring(node, env)
        if isinstance(node, ast.IfExp):
            return "(%s ? %s : %s)" % (self._expr(node.test, env),
                                       self._expr(node.body, env),
                                       self._expr(node.orelse, env))
        if isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name) and node.value.id == "math":
                if node.attr == "pi":
                    return "Math.PI"
                if node.attr == "e":
                    return "Math.E"
                raise TranslationError(
                    "Unsupported math attribute: %s." % node.attr)
            raise TranslationError(
                "Unsupported attribute access: %s. Only documented "
                "method calls are in the subset." % node.attr)
        raise TranslationError(
            "Unsupported Python expression: %s. It is outside the "
            "documented subset." % _construct_name(node))

    def _constant(self, value) -> str:
        if value is None:
            return "null"
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, int):
            return str(value)
        if isinstance(value, float):
            text = repr(value)
            return text
        if isinstance(value, str):
            return '"%s"' % _cs_escape(value)
        raise TranslationError(
            "Unsupported literal type: %s." % type(value).__name__)

    def _binop(self, node: ast.BinOp, env) -> str:
        lt = self._infer(node.left, env)
        rt = self._infer(node.right, env)
        left = self._expr(node.left, env)
        right = self._expr(node.right, env)
        op = node.op
        if isinstance(op, ast.Add):
            return "(%s + %s)" % (left, right)
        if isinstance(op, ast.Sub):
            return "(%s - %s)" % (left, right)
        if isinstance(op, ast.Mult):
            if lt == "string" or rt == "string":
                raise TranslationError(
                    "Unsupported construct: string repetition with * is "
                    "outside the supported subset.")
            return "(%s * %s)" % (left, right)
        if isinstance(op, ast.Div):
            if lt == "double" or rt == "double":
                return "(%s / %s)" % (left, right)
            return "((double)%s / %s)" % (left, right)
        if isinstance(op, ast.FloorDiv):
            if lt == "double" or rt == "double":
                return "Math.Floor(%s / %s)" % (left, right)
            return "(%s / %s)" % (left, right)
        if isinstance(op, ast.Mod):
            return "(%s %% %s)" % (left, right)
        if isinstance(op, ast.Pow):
            if lt == "int" and rt == "int":
                return "(int)Math.Pow(%s, %s)" % (left, right)
            return "Math.Pow(%s, %s)" % (left, right)
        raise TranslationError(
            "Unsupported binary operator: %s." % type(op).__name__)

    def _compare(self, node: ast.Compare, env) -> str:
        parts = []
        left_node = node.left
        left = self._expr(left_node, env)
        for op, comp_node in zip(node.ops, node.comparators):
            right = self._expr(comp_node, env)
            if isinstance(op, (ast.In, ast.NotIn)):
                neg = "!" if isinstance(op, ast.NotIn) else ""
                parts.append("%s%s.Contains(%s)" % (neg, right, left))
            elif isinstance(op, ast.Is):
                if isinstance(comp_node, ast.Constant) and comp_node.value is None:
                    parts.append("%s == null" % left)
                else:
                    raise TranslationError(
                        "Unsupported construct: 'is' is only supported "
                        "against None.")
            elif isinstance(op, ast.IsNot):
                if isinstance(comp_node, ast.Constant) and comp_node.value is None:
                    parts.append("%s != null" % left)
                else:
                    raise TranslationError(
                        "Unsupported construct: 'is not' is only "
                        "supported against None.")
            else:
                sym = {ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<",
                       ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}.get(type(op))
                if sym is None:
                    raise TranslationError(
                        "Unsupported comparison operator: %s."
                        % type(op).__name__)
                parts.append("%s %s %s" % (left, sym, right))
            left = right
            left_node = comp_node
        return "(" + " && ".join(parts) + ")"

    def _fstring(self, node: ast.JoinedStr, env) -> str:
        out = []
        for part in node.values:
            if isinstance(part, ast.Constant):
                text = str(part.value).replace("{", "{{").replace("}", "}}")
                out.append(_cs_escape(text))
            elif isinstance(part, ast.FormattedValue):
                if part.format_spec is not None:
                    raise TranslationError(
                        "Unsupported construct: f-string format specs are "
                        "outside the supported subset.")
                out.append("{%s}" % self._expr(part.value, env))
            else:
                raise TranslationError("Unsupported f-string element.")
        return '$"%s"' % "".join(out)

    # ---------- calls ----------

    def _call_stmt(self, node: ast.Call, env) -> str:
        func = node.func
        if isinstance(func, ast.Name) and func.id == "print":
            return self._print(node, env)
        if isinstance(func, ast.Attribute) and func.attr == "append":
            base = self._expr(func.value, env)
            if len(node.args) != 1:
                raise TranslationError("append() takes exactly one argument.")
            return "%s.Add(%s);" % (base, self._expr(node.args[0], env))
        return self._call_expr(node, env) + ";"

    def _print(self, node: ast.Call, env) -> str:
        if node.keywords:
            raise TranslationError(
                "Unsupported construct: print() with keyword arguments "
                "(sep, end) is outside the supported subset.")
        if not node.args:
            return "Console.WriteLine();"
        parts = [self._expr(a, env) for a in node.args]
        if len(parts) == 1:
            return "Console.WriteLine(%s);" % parts[0]
        joined = ' + " " + '.join(parts)
        return "Console.WriteLine(%s);" % joined

    def _call_expr(self, node: ast.Call, env) -> str:
        func = node.func
        if isinstance(func, ast.Name):
            name = func.id
            if name == "print":
                raise TranslationError(
                    "Unsupported construct: print() used as an expression.")
            if name == "len":
                if len(node.args) != 1:
                    raise TranslationError("len() takes exactly one argument.")
                base_type = self._infer(node.args[0], env)
                base = self._expr(node.args[0], env)
                prop = "Count" if _is_list(base_type) or base_type.startswith("Dictionary") else "Length"
                return "%s.%s" % (base, prop)
            if name == "range":
                raise TranslationError(
                    "Unsupported construct: range() is only supported as "
                    "a for loop iterable.")
            if name == "str":
                return "%s.ToString()" % self._expr(node.args[0], env)
            if name == "int":
                arg_type = self._infer(node.args[0], env)
                arg = self._expr(node.args[0], env)
                if arg_type == "string":
                    return "int.Parse(%s)" % arg
                return "(int)(%s)" % arg
            if name == "float":
                arg_type = self._infer(node.args[0], env)
                arg = self._expr(node.args[0], env)
                if arg_type == "string":
                    return "double.Parse(%s)" % arg
                return "(double)(%s)" % arg
            if name == "abs":
                return "Math.Abs(%s)" % self._expr(node.args[0], env)
            if name in ("min", "max"):
                cname = "Math.Min" if name == "min" else "Math.Max"
                if len(node.args) == 1:
                    arg_type = self._infer(node.args[0], env)
                    if _is_list(arg_type):
                        return "%s.%s()" % (self._expr(node.args[0], env),
                                            "Min" if name == "min" else "Max")
                    raise TranslationError(
                        "%s() with one non-list argument is unsupported." % name)
                if len(node.args) == 2:
                    return "%s(%s, %s)" % (cname, self._expr(node.args[0], env),
                                           self._expr(node.args[1], env))
                raise TranslationError(
                    "%s() with more than two arguments is outside the "
                    "subset." % name)
            if name in self.functions:
                args = ", ".join(self._expr(a, env) for a in node.args)
                return "%s(%s)" % (name, args)
            raise TranslationError(
                "Unsupported function call: %s(). Only documented calls "
                "are in the subset." % name)
        if isinstance(func, ast.Attribute):
            if isinstance(func.value, ast.Name) and func.value.id == "math":
                return self._math_call(func.attr, node, env)
            base = self._expr(func.value, env)
            attr = func.attr
            if attr in _STRING_METHODS:
                args = ", ".join(self._expr(a, env) for a in node.args)
                return "%s.%s(%s)" % (base, _STRING_METHODS[attr], args)
            if attr == "split":
                if not node.args:
                    return ("new List<string>(%s.Split(new char[0], "
                            "StringSplitOptions.RemoveEmptyEntries))" % base)
                return "new List<string>(%s.Split(%s))" % (
                    base, self._expr(node.args[0], env))
            if attr == "join":
                if len(node.args) != 1:
                    raise TranslationError("join() takes exactly one argument.")
                return "string.Join(%s, %s)" % (base, self._expr(node.args[0], env))
            if attr == "append":
                raise TranslationError(
                    "Unsupported construct: append() used as an expression; "
                    "it is supported as a statement.")
            raise TranslationError(
                "Unsupported method call: %s(). Only documented methods "
                "are in the subset." % attr)
        raise TranslationError("Unsupported call target.")

    def _math_call(self, attr: str, node: ast.Call, env) -> str:
        args = [self._expr(a, env) for a in node.args]
        if attr == "floor":
            return "(int)Math.Floor(%s)" % args[0]
        if attr == "ceil":
            return "(int)Math.Ceiling(%s)" % args[0]
        if attr in _MATH_FUNCS:
            return "%s(%s)" % (_MATH_FUNCS[attr], ", ".join(args))
        raise TranslationError(
            "Unsupported math function: math.%s." % attr)


def translate_python(source: str) -> tuple[str, list[str]]:
    """Translate Python source to C#. Returns (code, limitations)."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise TranslationError(
            "The Python source has a syntax error: %s." % exc) from exc
    translator = PyToCs(tree)
    code = translator.translate()
    return code, translator.limitations
