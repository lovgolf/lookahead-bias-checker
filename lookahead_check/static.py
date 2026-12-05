"""Static (read-only) checks for lookahead bias in pandas backtest code.

The code is parsed with Python's `ast` module. It is never imported or run.
These are heuristics: they catch common patterns, not every possible leak, and can flag safe code.
"""
import ast
import os
from dataclasses import dataclass
from typing import Iterator, List, Optional

RULES = {
    "LB001": "negative shift: .shift(-n) pulls FUTURE rows into the current row",
    "LB002": "future index: [i + k] / .iloc[i + k] reads a later row than the loop is on",
    "LB003": "fit before split: a scaler/model is fit on data that is not clearly the training part",
    "LB004": "same-bar entry: a signal is multiplied by the same bar's return without .shift(1)",
    "LB005": "centered window: rolling(..., center=True) uses future rows",
    "LB006": "backfill: bfill / fillna(method='bfill') copies future values backwards",
    "LB007": "shuffled split: train_test_split without shuffle=False mixes future rows into training",
}

SIGNAL_WORDS = ("signal", "position", "pos", "weight", "pred", "entry", "long", "short")
RETURN_WORDS = ("ret", "return", "pct_change", "pnl", "change")


@dataclass
class Issue:
    path: str
    line: int
    rule: str
    message: str
    code: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.rule} {self.message}\n    {self.code}"


def _const_int(node) -> Optional[float]:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        v = _const_int(node.operand)
        return -v if v is not None else None
    return None


def _text(node) -> str:
    try:
        return ast.unparse(node).lower()
    except Exception:  # pragma: no cover
        return ""


def _is_shifted_forward(node) -> bool:
    """True for x.shift(k) with k >= 1 (a safe, lagged value)."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "shift":
        arg = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == "periods"), None)
        v = _const_int(arg) if arg is not None else 1
        return v is not None and v >= 1
    return False


def _mentions(node, words) -> bool:
    t = _text(node)
    return any(w in t for w in words)


class _Visitor(ast.NodeVisitor):
    def __init__(self):
        self.hits: List[tuple] = []
        self.has_split = False
        self.loop_vars = set()

    def add(self, node, rule):
        self.hits.append((node.lineno, rule))

    def visit_For(self, node):
        for n in ast.walk(node.target):
            if isinstance(n, ast.Name):
                self.loop_vars.add(n.id)
        self.generic_visit(node)

    def visit_Call(self, node):
        f = node.func
        name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
        if name == "shift":
            arg = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == "periods"), None)
            v = _const_int(arg) if arg is not None else None
            if v is not None and v < 0:
                self.add(node, "LB001")
        elif name == "rolling":
            for k in node.keywords:
                if k.arg == "center" and isinstance(k.value, ast.Constant) and k.value.value is True:
                    self.add(node, "LB005")
        elif name in ("bfill", "backfill"):
            self.add(node, "LB006")
        elif name == "fillna":
            for k in node.keywords:
                if k.arg == "method" and isinstance(k.value, ast.Constant) and k.value.value in ("bfill", "backfill"):
                    self.add(node, "LB006")
        elif name == "train_test_split":
            self.has_split = True
            sh = next((k.value for k in node.keywords if k.arg == "shuffle"), None)
            if not (isinstance(sh, ast.Constant) and sh.value is False):
                self.add(node, "LB007")
        elif name in ("fit", "fit_transform") and node.args:
            first = _text(node.args[0])
            if "train" not in first and "[:" not in first and "iloc[:" not in first:
                self.add(node, "LB003")
        if name in ("TimeSeriesSplit", "KFold", "split"):
            self.has_split = True
        self.generic_visit(node)

    def visit_Subscript(self, node):
        sl = node.slice
        for part in ([sl.lower, sl.upper] if isinstance(sl, ast.Slice) else [sl]):
            if isinstance(part, ast.BinOp) and isinstance(part.op, ast.Add):
                names = {n.id for n in ast.walk(part) if isinstance(n, ast.Name)}
                const = _const_int(part.right) if _const_int(part.right) is not None else _const_int(part.left)
                if names & (self.loop_vars | {"i", "t", "idx", "bar", "n"}) and const is not None and const > 0:
                    self.add(node, "LB002")
                    break
        self.generic_visit(node)

    def visit_BinOp(self, node):
        if isinstance(node.op, ast.Mult):
            a, b = node.left, node.right
            for sig, ret in ((a, b), (b, a)):
                if (_mentions(sig, SIGNAL_WORDS) and not _mentions(sig, RETURN_WORDS)
                        and _mentions(ret, RETURN_WORDS) and not _is_shifted_forward(sig)
                        and not _is_shifted_forward(ret)):
                    self.add(node, "LB004")
                    break
        self.generic_visit(node)


def check_source(src: str, path: str = "<string>") -> List[Issue]:
    tree = ast.parse(src, filename=path)
    v = _Visitor()
    # first pass collects loop variables so subscripts inside loops are judged correctly
    for n in ast.walk(tree):
        if isinstance(n, (ast.For, ast.comprehension)):
            for t in ast.walk(n.target):
                if isinstance(t, ast.Name):
                    v.loop_vars.add(t.id)
    v.visit(tree)
    lines = src.splitlines()
    seen, out = set(), []
    for line, rule in sorted(v.hits):
        if (line, rule) in seen:
            continue
        seen.add((line, rule))
        code = lines[line - 1].strip() if 0 < line <= len(lines) else ""
        if "lookahead: ok" in code:  # inline opt-out for a deliberate, reviewed use
            continue
        out.append(Issue(path, line, rule, RULES[rule], code))
    return out


def iter_py_files(path: str) -> Iterator[str]:
    if os.path.isfile(path):
        yield path
        return
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("venv", "node_modules", "__pycache__")]
        for f in sorted(files):
            if f.endswith(".py"):
                yield os.path.join(root, f)


def check_path(path: str) -> List[Issue]:
    out = []
    for p in iter_py_files(path):
        with open(p, encoding="utf-8", errors="replace") as fh:
            src = fh.read()
        try:
            out.extend(check_source(src, p))
        except SyntaxError as exc:
            out.append(Issue(p, exc.lineno or 0, "PARSE", f"could not parse: {exc.msg}", ""))
    return out
