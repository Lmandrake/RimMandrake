#!/usr/bin/env python3
"""bare_number_checks_scan.py - the scan behind design/RimMandrake/bare_number_checks_2026-12-10.md.

The owner, 7:27 PM PST 2026-12-10: "I don't like 0.5 limit vs 0.473 measure... bars shouldn't be defined by simple numbers
like that, so 0.51 should never fail a 0.5-oriented limit, because the impact is roughly the same."

For each advancing mod, every code file that a check of `design/concepts/<Mod>/version/test_table.json` names is read; a
hit is one comparison with one bare number (a literal, or a module constant bound to one literal) whose branch decides a
FAIL: a call whose name holds `fail`, a raise, a `return False` / `return (False, ...)`, the string "FAIL", or the
comparison's own value returned or kept as the verdict. The numbers 0 and 1 are left out (presence, not a hairline),
and so is a comparison whose failing branch only makes the row UNMEASURED. Python files are read by `ast`; C# files by
a line pattern (an `if` on a comparison with a number, with a fail word on that line or the next three).

    python3 design/RimMandrake/bare_number_checks_scan.py [--json OUT]

A read the scan cannot make (a file missing, a parse error) is printed as `NOT READ: <file>: <cause>`, never dropped.
"""
import ast
import json
import os
import re
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
MODS = ("FlowWorks", "Pyrelands", "UtilityCreatures", "GimmeSomeSlack", "Ignition", "WreckedMachines", "DirectSun",
        "ExplosiveKnockback", "LeaningScrub", "Graffiti")
PRESENCE = (0, 1, -1)
FAIL_NAME = re.compile(r"fail", re.I)
NOT_FAIL_NAME = re.compile(r"unmeasured|restart|skip|could_not|unread", re.I)
VERDICT_NAME = re.compile(r"^(ok|passe?d?|good|verdict|v|result|res|holds|keeps?)$|_ok$|^ok_|passes", re.I)


def _num(node, consts):
    """-> (value, name) when `node` is a bare number: a literal, a negated literal or a module constant bound to one."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value, None
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        v = _num(node.operand, consts)
        return (-v[0], v[1]) if v else None
    if isinstance(node, ast.Name) and node.id in consts:
        return consts[node.id], node.id
    if isinstance(node, ast.Attribute) and node.attr in consts and node.attr.isupper():
        return consts[node.attr], node.attr
    return None


def _thresholds(test, consts):
    """-> [(compare node, value, name)] for each comparison in `test` with one bare number on one side."""
    out = []
    for n in ast.walk(test):
        if not isinstance(n, ast.Compare) or len(n.ops) != 1:
            continue
        if not isinstance(n.ops[0], (ast.Lt, ast.LtE, ast.Gt, ast.GtE)):
            continue
        for side, other in ((n.left, n.comparators[0]), (n.comparators[0], n.left)):
            v = _num(side, consts)
            if v and _num(other, consts) is None and v[0] not in PRESENCE:
                if isinstance(other, ast.Call) and getattr(other.func, "id", "") == "len" and isinstance(v[0], int) \
                        and abs(v[0]) <= 3:
                    continue   # "at least two reads": a sample floor, not a reading of a quantity
                out.append((n, v[0], v[1]))
                break
    return out


def _fails(stmts):
    """True when the statements decide a FAIL (see the module text)."""
    for s in stmts:
        for n in ast.walk(s):
            if isinstance(n, ast.Call):
                f = n.func
                name = getattr(f, "id", None) or getattr(f, "attr", "") or ""
                if FAIL_NAME.search(name) and not NOT_FAIL_NAME.search(name):
                    return True
            if isinstance(n, ast.Raise) and n.exc is not None:
                text = ast.unparse(n.exc)
                if "ExpectationFailed" in text or "AssertionError" in text:
                    return True
            if isinstance(n, ast.Return) and n.value is not None:
                v = n.value
                if isinstance(v, ast.Constant) and v.value is False:
                    return True
                if isinstance(v, ast.Tuple) and v.elts and isinstance(v.elts[0], ast.Constant) and v.elts[0].value is False:
                    return True
            if isinstance(n, ast.Constant) and n.value == "FAIL":
                return True
    return False


def _consts(tree):
    out = {}
    for s in tree.body:
        if isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name):
            v = _num(s.value, {})
            if v:
                out[s.targets[0].id] = v[0]
        if isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Tuple) \
                and isinstance(s.value, ast.Tuple) and len(s.targets[0].elts) == len(s.value.elts):
            for t, val in zip(s.targets[0].elts, s.value.elts):
                v = _num(val, {})
                if isinstance(t, ast.Name) and v:
                    out[t.id] = v[0]
    return out


def classify(expr, value, name):
    """-> the kind of bare number: `tolerance` (two readings must agree within it: abs(a - b) or a value within a hair of
    zero), `pixel` (one pixel's channel or alpha sorted into a class), `count` (a whole-number floor or ceiling on a
    count) or `quantity` (a measured quantity held against a number: the hairline this census is about)."""
    e = expr.replace(" ", "")
    if "abs(" in e and abs(value) <= 0.06 or abs(value) <= 1e-3:
        return "tolerance"
    if re.search(r"alpha|ALPHA|OPAQUE|\[3\]|\[\.\.\.,3\]|getpixel|lum|sat|blue|\bc\[0\]", expr) and \
            (abs(value) >= 20 or re.search(r"lum|sat|blue|key", expr)):
        return "pixel"
    if isinstance(value, int) or float(value).is_integer() and not re.search(r"\d\.\d", str(value)):
        return "count"
    return "quantity"


class _Scan(ast.NodeVisitor):
    def __init__(self, rel, consts, src):
        self.rel, self.consts, self.src, self.hits = rel, consts, src, []
        self.func, self.comp = [], []

    def visit_FunctionDef(self, node):
        # a parameter with a number for its default is a bare number inside its function (burned_share_verdict's `most`)
        a = node.args
        pos = a.posonlyargs + a.args
        own = dict((arg.arg, _num(d, self.consts)[0]) for arg, d in zip(pos[len(pos) - len(a.defaults):], a.defaults)
                   if _num(d, self.consts))
        own.update((arg.arg, _num(d, self.consts)[0]) for arg, d in zip(a.kwonlyargs, a.kw_defaults)
                   if d is not None and _num(d, self.consts))
        saved = self.consts
        self.consts = dict(saved, **own)
        self.func.append(node.name)
        self.generic_visit(node)
        self.func.pop()
        self.consts = saved

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_With(self, node):
        name = None
        for item in node.items:
            c = item.context_expr
            if isinstance(c, ast.Call):
                for a in c.args:
                    if isinstance(a, ast.Constant) and isinstance(a.value, str):
                        name = a.value
                        break
        self.comp.append(name)
        self.generic_visit(node)
        self.comp.pop()

    def _hit(self, cmp_, value, name, how):
        expr = ast.unparse(cmp_)
        self.hits.append({"file": self.rel, "line": cmp_.lineno, "function": self.func[-1] if self.func else None,
                          "top": self.func[0] if self.func else None,
                          "component": next((c for c in reversed(self.comp) if c), None),
                          "expr": expr, "number": value, "constant": name, "how": how, "class": classify(expr, value, name)})

    def visit_If(self, node):
        th = _thresholds(node.test, self.consts)
        if th and (_fails(node.body) or _fails(node.orelse)):
            for c, v, n in th:
                self._hit(c, v, n, "if")
        self.generic_visit(node)

    def visit_IfExp(self, node):
        th = _thresholds(node.test, self.consts)
        if th and any(isinstance(b, ast.Constant) and b.value in ("FAIL", False) for b in (node.body, node.orelse)):
            for c, v, n in th:
                self._hit(c, v, n, "ifexp")
        self.generic_visit(node)

    def visit_Return(self, node):
        if node.value is not None and isinstance(node.value, (ast.Compare, ast.BoolOp)):
            for c, v, n in _thresholds(node.value, self.consts):
                self._hit(c, v, n, "return")
        self.generic_visit(node)

    def visit_Assign(self, node):
        tg = node.targets[0] if len(node.targets) == 1 else None
        if isinstance(tg, ast.Name) and VERDICT_NAME.search(tg.id) and isinstance(node.value, (ast.Compare, ast.BoolOp)):
            for c, v, n in _thresholds(node.value, self.consts):
                self._hit(c, v, n, "assign")
        self.generic_visit(node)


CS_IF = re.compile(r"\bif\s*\((?P<cond>[^;{]*?(?P<op><=|>=|<|>)\s*(?P<num>-?\d+(?:\.\d+)?)f?\b[^;{]*)\)")
CS_IF_LEFT = re.compile(
    r"\bif\s*\((?P<cond>(?:[^;{]*?[(|&]\s*)?\s*(?P<num>-?\d+(?:\.\d+)?)f?\b\s*(?:<=|>=|<|>)[^;{]*)\)"
)
CS_FAIL = re.compile(r"\bFail\w*\(|\"FAIL|return false|ok\s*=\s*false|Assert", re.I)


def scan_cs(rel, text):
    hits, lines = [], text.splitlines()
    for i, line in enumerate(lines):
        m = CS_IF.search(line) or CS_IF_LEFT.search(line)
        if not m:
            continue
        v = float(m.group("num"))
        if v in PRESENCE:
            continue
        if CS_FAIL.search(" ".join(lines[i:i + 4])):
            hits.append({"file": rel, "line": i + 1, "function": None, "component": None,
                         "expr": m.group("cond").strip()[:160], "number": v, "constant": None, "how": "cs-if",
                         "class": classify(m.group("cond"), v, None)})
    return hits


def call_graph(tree):
    """-> ({top-level function: set of names it calls, its nested functions' calls included}, {chain name: function})
    for one Python file. A name is a called Name or a called attribute's last part."""
    calls, chains = {}, {}
    for s in tree.body:
        if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        names = set()
        for n in ast.walk(s):
            if isinstance(n, ast.Call):
                f = n.func
                names.add(getattr(f, "id", None) or getattr(f, "attr", None))
                for a in n.args:   # a function handed on by name: _comp(t, ..., fn) or suite.run(fn)
                    if isinstance(a, ast.Name):
                        names.add(a.id)
        calls[s.name] = names - {None}
        for d in s.decorator_list:
            if isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "chain" and d.args \
                    and isinstance(d.args[0], ast.Constant):
                chains[str(d.args[0].value)] = s.name
    return calls, chains


def reach(calls, start):
    seen, todo = set(), [start]
    while todo:
        f = todo.pop()
        if f in seen or f not in calls:
            continue
        seen.add(f)
        todo.extend(calls[f])
    return seen


GRAPHS = {}


def scan_file(rel):
    """-> ([hits], None) or ([], cause)."""
    p = os.path.join(ROOT, rel)
    if not os.path.isfile(p):
        return [], "the file is missing"
    try:
        text = open(p, encoding="utf-8", errors="replace").read()
    except OSError as ex:
        return [], "unreadable: %s" % ex
    if rel.endswith(".cs"):
        return scan_cs(rel, text), None
    if not rel.endswith(".py"):
        return [], "not code (%s)" % os.path.splitext(rel)[1]
    try:
        tree = ast.parse(text)
    except SyntaxError as ex:
        return [], "does not parse: %s" % ex
    GRAPHS[rel] = call_graph(tree)
    s = _Scan(rel, _consts(tree), text)
    s.visit(tree)
    return s.hits, None


def checks_by_file(mod):
    t = json.load(open(os.path.join(ROOT, "design/concepts/%s/version/test_table.json" % mod)))["tests"]
    out = {}
    for cid, v in t.items():
        f = (v.get("file") or "").split("::")[0]
        if f.startswith("src/") or f.startswith("design/"):
            out.setdefault(f, []).append({"id": cid, "kind": v.get("kind"), "entry": v.get("entry"),
                                          "stage": v.get("stage")})
    return out


def attribute(hit, checks):
    """-> the check ids this hit belongs to: the only check of its file; else the checks whose entry function (or chain)
    reaches the hit's top-level function in the file's call graph; else the checks whose entry names the hit's function
    or component; else every check of the file (the page says so)."""
    if len(checks) == 1:
        return [checks[0]["id"]], "only"
    calls, chains = GRAPHS.get(hit["file"], ({}, {}))
    if hit.get("top") in calls:
        by_graph = []
        for c in checks:
            e = str(c.get("entry") or "")
            start = chains.get(e, e)
            if start in calls and hit["top"] in reach(calls, start):
                by_graph.append(c["id"])
        if by_graph:
            return by_graph, "calls"
    keys = [k for k in (hit.get("function"), hit.get("component")) if k]
    named = [c["id"] for c in checks if c.get("entry") and any(str(c["entry"]).strip("_") in k or k in str(c["entry"])
                                                                for k in keys)]
    if named:
        return named, "entry"
    return [c["id"] for c in checks], "file"


def main(argv):
    rows, unread = [], []
    for mod in MODS:
        for rel, checks in sorted(checks_by_file(mod).items()):
            hits, cause = scan_file(rel)
            if cause:
                unread.append({"mod": mod, "file": rel, "cause": cause, "checks": [c["id"] for c in checks]})
                continue
            for h in hits:
                ids, by = attribute(h, checks)
                kinds = sorted(set(c["kind"] or "?" for c in checks if c["id"] in ids))
                rows.append(dict(h, mod=mod, checks=ids, attributed_by=by, kinds=kinds))
    out = {"hits": rows, "not_read": unread}
    if "--json" in argv:
        with open(argv[argv.index("--json") + 1], "w") as f:
            json.dump(out, f, indent=1)
    for r in rows:
        print("%-18s %s:%d %s %s = %r [%s] %s" % (r["mod"], r["file"], r["line"], r["function"], r["constant"] or "",
                                                 r["number"], ",".join(r["kinds"]), r["expr"][:90]))
    for u in unread:
        print("NOT READ: %s %s: %s" % (u["mod"], u["file"], u["cause"]))
    print("hits %d, files not read %d" % (len(rows), len(unread)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
