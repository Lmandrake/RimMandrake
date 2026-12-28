#!/usr/bin/env python3
"""brief_text.py - the bytes of a judge's brief file that its calibration hash reads (refusal_contract.brief_hash).

A docstring, a comment or a blank line between code lines of a `.py` file is not brief text: no model reads it, so its
edit must not reset the judge to UNTESTED. A brief entry `path.py::root,root` counts only the module-level statements that
those roots reach by name, so an edit of code that the judge never runs (a fixer's prompt beside the look) keeps the
calibration. Pages: design/specs/2026-11-24-brief-text-hash/boundary.md, old-pipeline:design/specs/2026-12-02-look-judge-calibration/boundary.md."""
import ast
import io
import sys
import tokenize

READERS = ("getdoc", "getsource", "getsourcelines")   # a call of one of these can put a docstring before a model
CLI_TEXT = ("description", "epilog")                  # argparse keywords: text a person reads
SKIP = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER,
        tokenize.ENCODING}


def _is_doc_name(n):
    return isinstance(n, ast.Name) and n.id == "__doc__" or isinstance(n, ast.Attribute) and n.attr == "__doc__"


def _reads_docstrings(tree):
    shown = set()   # the __doc__ names that a print or an argparse keyword takes
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        args = [k.value for k in n.keywords if k.arg in CLI_TEXT]
        if isinstance(n.func, ast.Name) and n.func.id == "print":
            args += n.args
        shown.update(id(m) for a in args for m in ast.walk(a) if _is_doc_name(m))
    for n in ast.walk(tree):
        if _is_doc_name(n) and id(n) not in shown:
            return True
        if isinstance(n, ast.Constant) and n.value == "__doc__":
            return True
        if getattr(n, "attr", None) in READERS or getattr(n, "id", None) in READERS:
            return True
        if isinstance(n, ast.alias) and n.name in READERS:
            return True
    return False


def _docstring_lines(tree):
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body:
            e = n.body[0]
            if isinstance(e, ast.Expr) and isinstance(e.value, ast.Constant) and isinstance(e.value.value, str):
                out.add((e.lineno, e.end_lineno))
    return out


def _binds(stmt):
    """-> the module-level names that one top-level statement binds."""
    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return {stmt.name}
    if isinstance(stmt, (ast.Import, ast.ImportFrom)):
        return {(a.asname or a.name).split(".")[0] for a in stmt.names}
    out = set()
    for n in ast.walk(stmt):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            out.add(n.id)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            out.update((a.asname or a.name).split(".")[0] for a in n.names)
    return out


def _is_main_guard(stmt):
    t = stmt.test if isinstance(stmt, ast.If) else None
    return (isinstance(t, ast.Compare) and isinstance(t.left, ast.Name) and t.left.id == "__name__"
            and len(t.ops) == 1 and isinstance(t.ops[0], ast.Eq)
            and isinstance(t.comparators[0], ast.Constant) and t.comparators[0].value == "__main__")


def reached_lines(tree, roots):
    """-> the source lines of the top-level statements that `roots` reach by name, or None when a root is not bound at
    module level (then the whole file counts). A module setup statement (a loop, an if, a try, a call; never the
    `__main__` guard) is always reached; a star import makes every statement reached."""
    defs = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Assign, ast.AnnAssign, ast.AugAssign,
            ast.Import, ast.ImportFrom)
    body = [s for s in tree.body if not _is_main_guard(s)]
    if any(isinstance(s, ast.ImportFrom) and any(a.name == "*" for a in s.names) for s in body):
        return None
    binds = [_binds(s) for s in body]
    bound = set().union(*binds) if binds else set()
    if not roots or any(r not in bound for r in roots):
        return None
    want = set(roots)
    take = {i for i, s in enumerate(body) if not isinstance(s, defs)
            and not (i == 0 and isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))}
    seen = set()
    while True:
        new = {i for i, b in enumerate(binds) if b & want} - take
        todo = (take | new) - seen
        if not todo:
            break
        take |= new
        for i in todo:
            want.update(n.id for n in ast.walk(body[i]) if isinstance(n, ast.Name))
            want.update(x for n in ast.walk(body[i]) if isinstance(n, (ast.Global, ast.Nonlocal)) for x in n.names)
        seen |= todo
    lines = set()
    for i in take:
        s = body[i]
        first = min([s.lineno] + [d.lineno for d in getattr(s, "decorator_list", ())])
        lines.update(range(first, s.end_lineno + 1))
    return lines


def rule_bytes(rel, data, roots=()):
    """-> the bytes of brief file `rel` that count. `data` whole for a file that is not Python, that does not parse or
    that reads its own docstrings; else its code lines, with no docstring, comment or blank line between them. With
    `roots` (names in a `.py` file), only the lines of the top-level statements those names reach (`reached_lines`).
    Inside a Dispatch tick scope each answer is made once for the same file bytes and roots (the tick hashed the same
    eight briefs four times, 4 s, 2026-12-11; tick_scope.py). A tick scope that keeps values across ticks
    (tick_scope.kept_dir) keeps each answer there until the file's bytes or this module's code change (each 60 s
    dispatch tick made the same seven answers again, 1.2 s of 4.3 s of judge_calibration_watch.readings, 2026-12-16)."""
    if not rel.endswith(".py"):
        return data
    try:
        import tick_scope as TS
    except ImportError:
        return _rule_bytes(rel, data, roots)
    import hashlib
    digest = hashlib.sha256(data).hexdigest()
    return TS.kept(("rule_bytes", rel, tuple(roots), digest), [],
                   lambda: _across(TS.kept_dir(), rel, tuple(roots), digest, lambda: _rule_bytes(rel, data, roots)))


_CODE = []


def _code():
    """-> the digest of this module's source and the interpreter's version (ast and tokenize come with it): an answer
    kept across ticks by other code is never served."""
    if not _CODE:
        import hashlib
        try:
            with open(__file__, "rb") as f:
                _CODE.append(hashlib.sha256(f.read() + sys.version.encode()).hexdigest())
        except OSError:
            _CODE.append(None)
    return _CODE[0]


def _across(d, rel, roots, digest, make):
    """-> make(), kept in d/brief_text.pickle: one slot per (rel, roots), replaced when its file's bytes change, so the
    store holds at most one answer per brief entry. No d, or no code digest: make() every time."""
    code = _code()
    if not d or not code:
        return make()
    import os
    import pickle
    store = os.path.join(d, "brief_text.pickle")
    try:
        with open(store, "rb") as f:
            got = pickle.load(f)
        got = got if isinstance(got, dict) else {}
    except Exception:       # noqa: BLE001  a kept record that cannot be read is made again, never trusted
        got = {}
    hit = got.get((rel, roots))
    if isinstance(hit, tuple) and len(hit) == 3 and hit[:2] == (code, digest):
        return hit[2]
    v = make()
    got[(rel, roots)] = (code, digest, v)
    try:
        os.makedirs(d, exist_ok=True)
        tmp = "%s.%d.tmp" % (store, os.getpid())
        with open(tmp, "wb") as f:
            pickle.dump(got, f, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, store)
    except OSError:     # not kept: made again next tick
        pass
    return v


def _rule_bytes(rel, data, roots=()):
    try:
        text = data.decode("utf-8")
        tree = ast.parse(text)
        toks = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (SyntaxError, ValueError, tokenize.TokenError):   # UnicodeDecodeError is a ValueError
        return data
    if _reads_docstrings(tree):
        return data
    docs = _docstring_lines(tree)
    reach = reached_lines(tree, roots) if roots else None
    keep, cut = set(), {}
    for t in toks:
        if t.type == tokenize.COMMENT:
            cut[t.start[0]] = t.start[1]
        elif t.type not in SKIP and not (t.type == tokenize.STRING and (t.start[0], t.end[0]) in docs):
            keep.update(range(t.start[0], t.end[0] + 1))
    lines = io.StringIO(text).readlines()                   # the same line split as the tokenizer's
    out = []
    if reach is not None:
        keep &= reach
    for i, line in enumerate(lines, 1):
        if i in keep:
            out.append(line[:cut[i]].rstrip() + "\n" if i in cut else line)
    return "".join(out).encode("utf-8")
