"""Usage: function_level_floor.py <clone> [<door-reads store>] (item RIMMANDRAKE_CHARGE_PUBLISH_ONLY_ITS_OWN_CHANGE_STALE_RECORDS_REFRESH_AT_TIP).
Lower and upper bounds of a function-level door selection for each Dec 3 replay delta (commit vs its parent).
lower: tests whose records (any kept) read a changed non-.py file, a .py file with a module-level semantic change
(AST outside function bodies, docstrings dropped), or the test itself; upper: plus readers of .py files changed only
inside function bodies. file: today's rule (any reader of any changed path)."""
import ast, json, os, re, subprocess, sys, statistics
top = sys.argv[1]
store = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.environ.get("RM_ROOT", os.path.expanduser("~/rm")), "door-reads")
table = open(os.path.join(top, "design/specs/2026-12-01-publish-door-delta/replay-2026-12-03.md")).read()
commits = re.findall(r"^\| \d\d:\d\d:\d\d \| `([0-9a-f]+)`", table, re.M)
readers = {}
for d in os.scandir(store):
    if not d.is_dir(): continue
    files = set(); test = None
    for e in os.scandir(d.path):
        if e.name.endswith(".json") and not e.name.startswith("."):
            try: doc = json.load(open(e.path))
            except Exception: continue
            test = doc.get("test"); files |= set(doc.get("files") or {})
    if test: readers[test] = files
def git(*a):
    r = subprocess.run(["git", "-C", top] + list(a), capture_output=True, text=True); return r
def strip(tree):
    """module-level skeleton: function bodies emptied, docstrings dropped."""
    class T(ast.NodeTransformer):
        def _fn(self, n):
            n.body = [ast.Pass()]; return n
        visit_FunctionDef = visit_AsyncFunctionDef = _fn
        def generic_visit(self, n):
            super().generic_visit(n)
            b = getattr(n, "body", None)
            if isinstance(b, list) and b and isinstance(b[0], ast.Expr) and isinstance(getattr(b[0], "value", None), ast.Constant) and isinstance(b[0].value.value, str):
                n.body = b[1:] or [ast.Pass()]
            return n
    return ast.dump(T().visit(tree))
rows = []
for c in commits:
    if git("cat-file", "-e", c + "^{commit}").returncode:
        rows.append((c, None)); continue
    ch = [p for p in git("diff", "--name-only", c + "^", c).stdout.split() if p]
    mod, body = set(), set()
    for p in ch:
        if not p.endswith(".py"): mod.add(p); continue
        a, b = git("show", "%s^:%s" % (c, p)), git("show", "%s:%s" % (c, p))
        try:
            same = a.returncode == 0 and b.returncode == 0 and strip(ast.parse(a.stdout)) == strip(ast.parse(b.stdout))
        except SyntaxError:
            same = False
        (body if same else mod).add(p)
    allch = set(ch)
    filel = sum(1 for t, f in readers.items() if t in allch or f & allch)
    low = sum(1 for t, f in readers.items() if t in allch or f & mod)
    rows.append((c, (len(ch), len(mod), len(body), filel, low)))
ok = [r[1] for r in rows if r[1]]
for c, v in rows: print(c, v if v else "not in this clone")
print("deltas read", len(ok), "of", len(rows))
print("median file-level", statistics.median(v[3] for v in ok), "median lower bound", statistics.median(v[4] for v in ok),
      "deltas with lower bound <=40:", sum(1 for v in ok if v[4] <= 40))
