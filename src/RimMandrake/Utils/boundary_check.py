#!/usr/bin/env python3
"""boundary_check.py — every promise on a boundary page has a test of the same name.

Owner by card 2026-11-18 (`design/RimMandrake/standing_rulings.md` §A boundary page before pipeline code; design
`design/specs/2026-11-18-review-growth-cycle/01-design.md` §5.2). A page's `## PROMISES` and `## SURVIVES` sections list
entries `- **some-name.** ...`; each is owed a module-level test `t_some_name` (a def, or a name bound to one) in the
page's tests file, which that file's `main()` runs (names it, or the def it is bound to). `## DOES NOT SURVIVE`,
`## ACCEPTS` and `## LIFE CYCLES` entries are not promises.

  boundary_check.py <boundary.md> --tests <selftest.py>    one page
  boundary_check.py                                        every design/specs/*/boundary.md (what ./publish runs on a
                                                           change to one, pipeline_tests.d); each must have its
                                                           row in boundary_pages.d/, the page list beside this file
                                                           (one file per row: shared_lists.py add-page)

Exit 0: `promises covered N of N`. 1: a promise has no test, or one `main()` never runs (each named; `promises covered
N of M`). 0 also: PLANNED, a page before its code (a `PLANNED:` line that names its build item, and a tests file not
yet written; once the tests file exists the line changes nothing); and a promise whose entry line says `(PLANNED:
<ITEM>)` and has no test yet counts planned, not missing (`promises covered N of M, K planned`). 3: UNREADABLE, the
page or tests file could not be read or parsed, its `main()` is absent or a promised test runs only with a runtime CLI
option (`runtime_optional_test_counted`), its test selection is dynamic, a page has no row in boundary_pages.d/, or
a row there cannot be read (cause named, no count printed), or, in the run over every page, a page has no `Code:` or
`Source:` line (the files it names cannot be read). 4: NO PROMISES, the page lists none.
"""
import argparse
import ast
import glob
import os
import re
import sys

TOP = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_lists  # noqa: E402

PAGES_DIR = os.path.join(TOP, shared_lists.PAGES_DIR)


SECTIONS = ("PROMISES", "SURVIVES")
HEAD_RX = re.compile(r"^##\s+(\S+)")
ENTRY_RX = re.compile(r"^- \*\*(.+?)[.:]?\*\*")
# A page before its code (standing_rulings.md §A boundary page before pipeline code, Decision 1: the page comes first)
# says so on a line of its own and names the item that builds it (RIMMANDRAKE_LET_PAGE_LAND_BEFORE_ITS_CODE_PLANNED_LINE).
PLANNED_RX = re.compile(r"^PLANNED:.*?\b([A-Z][A-Z0-9]*(?:_[A-Z0-9]+){2,})\b", re.M)
# A promise that a later item of a staged build builds says so on its entry line: `- **name.** (PLANNED: <ITEM>) ...`.
PLANNED_ENTRY_RX = re.compile(r"\(PLANNED:\s*([A-Z][A-Z0-9]*(?:_[A-Z0-9]+){2,})\)")
# The line that names a page's files; code_review_status.py `check` reads them from it.
CODE_LINE_RX = re.compile(r"(Code|Source):\s")


class Unreadable(Exception):
    pass


def load_pages(root=TOP):
    """-> {page: tests file}, repo-relative, from the folder boundary_pages.d/ of the tree at `root`, one file per row
    (shared_lists.read_boundary_pages). Raises Unreadable, the cause named, when the folder is absent, a row cannot be
    read or parsed, is not an object, names a page that another row names, or gives a tests file that is not a
    non-empty string."""
    try:
        pages = shared_lists.read_boundary_pages(root)
    except shared_lists.Unreadable as e:
        raise Unreadable("%s: %s" % (shared_lists.PAGES_DIR, e))
    if pages is None:
        raise Unreadable("%s: no such folder under %s" % (shared_lists.PAGES_DIR, root))
    return pages


# page -> its tests file, repo-relative, from PAGES_DIR. A new boundary page adds its row there, not here.
# PAGES_UNREADABLE holds the cause when a row cannot be read; main() then answers UNREADABLE (exit 3).
try:
    PAGES, PAGES_UNREADABLE = load_pages(), None
except Unreadable as _e:
    PAGES, PAGES_UNREADABLE = {}, str(_e)


def promises(page):
    """-> the page's promise and SURVIVES entry names, in order. Raises Unreadable."""
    try:
        with open(page, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except (OSError, UnicodeDecodeError) as e:
        raise Unreadable("%s: %s" % (page, e))
    out, cur, seen = [], None, False
    for ln in lines:
        h = HEAD_RX.match(ln)
        if h:
            cur = h.group(1).upper()
            seen = seen or cur == "PROMISES"
            continue
        m = ENTRY_RX.match(ln) if cur in SECTIONS else None
        if m:
            out.append(m.group(1).strip())
    if not seen:
        raise Unreadable("%s: no `## PROMISES` section, so it is not a boundary page this tool can read" % page)
    return out


def planned_entries(page):
    """-> {promise name: the item that its entry line's `(PLANNED: <ITEM>)` names}. Raises Unreadable."""
    try:
        with open(page, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except (OSError, UnicodeDecodeError) as e:
        raise Unreadable("%s: %s" % (page, e))
    out = {}
    for ln in lines:
        m, p = ENTRY_RX.match(ln), PLANNED_ENTRY_RX.search(ln)
        if m and p:
            out[m.group(1).strip()] = p.group(1)
    return out


def planned(page):
    """-> the build item that the page's `PLANNED:` line names, or None (no such line, or it names no item)."""
    try:
        with open(page, encoding="utf-8") as f:
            m = PLANNED_RX.search(f.read())
    except (OSError, UnicodeDecodeError) as e:
        raise Unreadable("%s: %s" % (page, e))
    return m.group(1) if m else None


def no_code_line(page):
    """-> True when the page can be read and has no `Code:` or `Source:` line. `code_review_status.py check` then cannot
    say which files it names, and answers UNREADABLE for every file that no other page names. A page that cannot be read
    is False: check() already says so."""
    try:
        with open(page, encoding="utf-8") as f:
            return not any(CODE_LINE_RX.match(ln) for ln in f.read().splitlines())
    except (OSError, UnicodeDecodeError):
        return False


def test_name(promise):
    return "t_" + re.sub(r"[^a-z0-9]+", "_", promise.lower().replace("'", "")).strip("_")


def _offline_names(main):
    """Names referenced by main() with no explicit CLI option, for direct flag guards."""
    argv = {arg.arg for arg in main.args.posonlyargs + main.args.args + main.args.kwonlyargs}
    parsed = {t.id for n in ast.walk(main) if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call)
              and isinstance(n.value.func, ast.Attribute) and n.value.func.attr == "parse_args"
              for t in n.targets if isinstance(t, ast.Name)}

    def default(test):
        if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And):
            if any(default(value) is False for value in test.values):
                return False
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            value = default(test.operand)
            return None if value is None else not value
        if isinstance(test, ast.Attribute) and isinstance(test.value, ast.Name) and test.value.id in parsed:
            return False
        if isinstance(test, ast.Compare) and len(test.ops) == 1:
            parts = list(ast.walk(test))
            if (any(isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.startswith("--") for n in parts)
                    and any((isinstance(n, ast.Name) and n.id in argv) or
                            (isinstance(n, ast.Attribute) and n.attr == "argv") for n in parts)):
                if isinstance(test.ops[0], (ast.In, ast.Eq)):
                    return False
                if isinstance(test.ops[0], (ast.NotIn, ast.NotEq)):
                    return True
        return None

    def names(node):
        if isinstance(node, ast.Name):
            yield node.id
        if isinstance(node, ast.If):
            value = default(node.test)
            if value is not None:
                yield from names(node.test)
                for child in node.body if value else node.orelse:
                    yield from names(child)
                return
        for child in ast.iter_child_nodes(node):
            yield from names(child)

    return set(names(main))


def tests_in(path, promised=()):
    """-> (module-level names bound to a function: `def t_x` or `t_x = t_y`, the subset `main()` runs). Raises
    Unreadable when there is no `main()`, it picks its tests at run time, or a name in `promised` is CLI-only."""
    try:
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read(), path)
    except (OSError, UnicodeDecodeError, SyntaxError, ValueError) as e:
        raise Unreadable("%s: %s" % (path, e))
    defs = {n.name: n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    for n in tree.body:
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Name) and n.value.id in defs:
            defs.update((t.id, defs[n.value.id]) for t in n.targets if isinstance(t, ast.Name))
    main = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main"]
    if not main:
        raise Unreadable("%s: no main(), so which tests it runs cannot be read" % path)
    used = {x.id for x in ast.walk(main[-1]) if isinstance(x, ast.Name)}
    dynamic = used & {"globals", "locals", "vars", "getattr"}
    if dynamic:
        raise Unreadable("%s: main() picks its tests at run time (%s), so which run cannot be read"
                         % (path, ", ".join(sorted(dynamic))))
    ran = {defs[u] for u in _offline_names(main[-1]) if u in defs}
    optional = {defs[u] for u in used if u in defs} - ran
    guarded = sorted(n for n in promised if defs.get(n) in optional)
    if guarded:
        raise Unreadable("%s: main() selects %s at run time through a CLI option" % (path, ", ".join(guarded)))
    return set(defs), {n for n, d in defs.items() if d in ran}


def check(page, tests):
    """-> exit code, printing the verdict for one page."""
    try:
        names = promises(page)
        item = planned(page) if names and not os.path.exists(tests) else None
        if item:
            print("PLANNED %s: %d promises owed, no code yet; %s builds it, and its tests file %s is not written"
                  % (page, len(names), item, tests))
            return 0
        have, run = tests_in(tests, map(test_name, names))
    except Unreadable as e:
        print("UNREADABLE %s" % e)
        return 3
    if not names:
        print("NO PROMISES on %s: its PROMISES section lists no `- **name.**` entry" % page)
        return 4
    later = planned_entries(page)
    missing = [p for p in names if test_name(p) not in run]
    staged = [p for p in missing if p in later]
    missing = [p for p in missing if p not in later]
    for p in staged:
        print("PLANNED promise %s: %s builds it; no test %s yet" % (p, later[p], test_name(p)))
    for p in missing:
        print("FAIL promise %s: %s %s in %s" % (p, "main() never runs test" if test_name(p) in have else "no test",
                                                test_name(p), tests))
    print("promises covered %d of %d%s  (%s)" % (len(names) - len(missing) - len(staged), len(names),
                                                ", %d planned" % len(staged) if staged else "", page))
    return 1 if missing else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("page", nargs="?")
    ap.add_argument("--tests")
    a = ap.parse_args(argv)
    if a.page and a.tests:
        return check(a.page, a.tests)
    if a.page or a.tests:
        ap.error("give both a page and --tests, or neither")
    if PAGES_UNREADABLE:
        print("UNREADABLE %s: the page list cannot be read, so no page is checked" % PAGES_UNREADABLE)
        return 3
    rcs = [check(os.path.join(TOP, p), os.path.join(TOP, t)) for p, t in PAGES.items()]
    found = sorted(glob.glob(os.path.join(TOP, "design", "specs", "*", "boundary.md")))
    for p in found:
        if os.path.relpath(p, TOP).replace(os.sep, "/") not in PAGES:
            print("UNREADABLE %s: no tests file registered for it in boundary_pages.d/ (shared_lists.py add-page)" % p)
            rcs.append(3)
    for p in sorted(set(found) | {os.path.join(TOP, rel) for rel in PAGES}):
        if no_code_line(p):
            print("UNREADABLE %s: no `Code:` or `Source:` line, so code_review_status.py check cannot say which files "
                  "it names; add a line that starts `Code:` and names them in backticks" % p)
            rcs.append(3)
    return max(rcs)


if __name__ == "__main__":
    sys.exit(main())
