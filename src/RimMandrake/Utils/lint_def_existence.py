#!/usr/bin/env python3
"""lint_def_existence.py - refuse a new Python file that reads the def dump directly. No AI.

Owner, 2026-12-03: "whenever we search for ThingDef, it should be done through an ACCESSOR that takes CherryPicker into
account so that nobody gets confused again." The dump holds a cut ThingDef (infrastructure/state/facts/
dump-is-pre-cherrypicker.md), so a lookup against it answers "is it in the game" wrong. The accessor is game_defs.py.
Page: design/specs/2026-12-03-one-def-list-after-cherry-picker/boundary.md.

A file READS THE DUMP when its parsed code imports or references a dump symbol (DEF_DUMP, DUMP_ROOT, iter_live_defs,
defindex) or constructs a DefDump / defs.sqlite path; comments, docstrings and non-path prose strings that merely
mention the dump are ignored. A file that mentions one of READS and fails to parse is still refused for not parsing.
Such a file passes when it is in the baseline (lint_def_existence.baseline.json: each file that read the dump on
2026-12-03, with why), or when it imports game_defs and calls the accessor (it may still read the dump's fields). Any
other such file is refused, with the repair.

    python3 lint_def_existence.py [--root DIR]      one line per refused file; exit 0 none, 1 refused, 2 could not look
"""
import argparse
import ast
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
BASELINE = os.path.join(HERE, "lint_def_existence.baseline.json")
SCAN = ("src", "skills")
SKIP_DIRS = {".git", "__pycache__", "bin", "obj", "Transient", "node_modules"}
# Fast pre-filter before ast.parse; _reads_dump_tree decides whether parsed code actually reads the dump.
READS = re.compile(r"\bDEF_DUMP\b|\bDUMP_ROOT\b|defs\.sqlite|DefDump|\biter_live_defs\b|\bdefindex\b")
# Each READS match holds one of these literals, so a file with none skips the regex (3.5 s of a 9 s whole-tree run).
READS_LITERALS = ("DEF_DUMP", "DUMP_ROOT", "defs.sqlite", "DefDump", "iter_live_defs", "defindex")
DUMP_NAMES = {"DEF_DUMP", "DUMP_ROOT", "iter_live_defs"}
DUMP_STRINGS = DUMP_NAMES | {"defindex"}
DUMP_PATH = re.compile(r"(?:^|[/\\])DefDump(?:[/\\_]|$)|(?<![A-Za-z0-9_])DefDump[/\\_]|(?:^|[/\\:])defs\.sqlite\b")
ACCESSOR_METHODS = {"in_game", "ask", "defined", "census"}
# The accessor, its builder and this lint name the dump on purpose.
OWN = {"src/RimMandrake/Utils/game_defs.py", "src/RimMandrake/Utils/def_index_build.py",
       "src/RimMandrake/Utils/lint_def_existence.py", "src/RimMandrake/Utils/selftest_game_defs.py"}


def load_baseline(path=BASELINE):
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    files = d.get("files") if isinstance(d, dict) else None
    if not isinstance(files, dict):
        raise ValueError("%s holds no 'files' map" % path)
    return files


def _docstrings(tree):
    """-> ids of ast.Constant string nodes that are module, class or function docstrings."""
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)
                    and isinstance(first.value.value, str)):
                out.add(id(first.value))
    return out


def _reads_dump_tree(tree, nodes):
    """-> True when parsed code imports/references a dump symbol or constructs a DefDump / defs.sqlite path."""
    docs = _docstrings(tree)
    for node in nodes:
        if isinstance(node, ast.Import):
            if any(alias.name == "defindex" or alias.name.endswith(".defindex") for alias in node.names):
                return True
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod == "defindex" or mod.endswith(".defindex"):
                return True
            if any(alias.name == "defindex" or alias.name in DUMP_NAMES for alias in node.names):
                return True
        elif isinstance(node, ast.Name) and node.id in DUMP_NAMES:
            return True
        elif isinstance(node, ast.Attribute) and node.attr in DUMP_NAMES:
            return True
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
            if node.value in DUMP_STRINGS or DUMP_PATH.search(node.value):
                return True
    return False


def _asks_accessor_nodes(nodes):
    imports_module = any(isinstance(node, ast.Import) and any(alias.name == "game_defs" for alias in node.names)
                         for node in nodes)
    imports_from = [node for node in nodes if isinstance(node, ast.ImportFrom) and node.module == "game_defs"]
    imported_calls = {alias.asname or alias.name for node in imports_from for alias in node.names
                      if alias.name in ACCESSOR_METHODS}
    for node in nodes:
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id in imported_calls:
            return True
        # Existing callers can get the module or an accessor instance from a helper.
        if (imports_module or imports_from) and isinstance(func, ast.Attribute) and func.attr in ACCESSOR_METHODS:
            return True
    return False


def asks_accessor(source):
    """-> True when the code calls the accessor, False when it does not, None when it does not parse (so whether it
    asks cannot be read; lint() refuses it for that, never for asking nothing)."""
    try:
        nodes = list(ast.walk(ast.parse(source)))
    except SyntaxError:
        return None
    return _asks_accessor_nodes(nodes)


def _inspect(source):
    """-> (reads_dump, asks_accessor). Unparseable code returns (True, None) so lint() refuses it for not parsing."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return True, None
    nodes = list(ast.walk(tree))
    if not _reads_dump_tree(tree, nodes):
        return False, False
    return True, _asks_accessor_nodes(nodes)


def scanned(rel):
    """-> True when the whole-tree run reads repo-relative `rel`: a .py file under SCAN, in no SKIP_DIRS folder."""
    parts = rel.split("/")
    return rel.endswith(".py") and parts[0] in SCAN and not any(d in SKIP_DIRS for d in parts[:-1])


def _files(root, only):
    if only is not None:
        for rel in sorted(set(only)):
            if scanned(rel) and os.path.isfile(os.path.join(root, rel)):
                yield os.path.join(root, rel)
        return
    for top in SCAN:
        for dp, dn, fn in os.walk(os.path.join(root, top)):
            dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
            for f in sorted(fn):
                if f.endswith(".py"):
                    yield os.path.join(dp, f)


def readers(root, only=None):
    """-> sorted repo-relative paths of the .py files under SCAN that read the dump, each with whether it asks game_defs.
    only: repo-relative paths to read instead of the whole tree (the style door's changed files)."""
    out = []
    for p in _files(root, only):
        with open(p, encoding="utf-8", errors="replace") as fh:     # unreadable: OSError, main() exit 2
            text = fh.read()
        if any(w in text for w in READS_LITERALS) and READS.search(text):
            reads, asks = _inspect(text)
            if reads:
                out.append((os.path.relpath(p, root).replace(os.sep, "/"), asks))
    return out


def lint(root=REPO, baseline=BASELINE, only=None):
    """-> [(path, why and repair)] of each refused file (of `only` when given, else of the whole tree)."""
    base = load_baseline(baseline)
    bad = []
    for rel, asks in readers(root, only):
        if rel in base or rel in OWN or asks:
            continue
        if asks is None:
            bad.append((rel, "reads the def dump, and does not parse, so whether it asks game_defs cannot be read: "
                             "make it parse"))
            continue
        bad.append((rel, "reads the def dump directly, and the dump holds a def that Cherry Picker cuts. To ask whether "
                         "a def is in the game, call game_defs.in_game(<Type>, <defName>) (import game_defs). If the file "
                         "reads the dump's fields and asks no existence question, add it to %s with the reason"
                    % os.path.relpath(baseline, root).replace(os.sep, "/")))
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=REPO)
    ap.add_argument("--baseline", default=BASELINE)
    a = ap.parse_args(argv)
    try:
        bad = lint(a.root, a.baseline)
    except (OSError, ValueError) as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    for rel, why in bad:
        print("REFUSED  %s: %s" % (rel, why))
    print("def dump lint: %d file(s) refused" % len(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
