"""selftest_framehist_row.py - prove_companion_safety_fixes' framehist_json_parses row can go red.

Bridge code review 2026-12-13, framehist-row-cannot-fail: jawa/health's frameHist arrives as a dict whose members
`merged` and `session` are JSON TEXT (JawaBenchHealthTools.cs). The row gave PASS for any dict, so a FrameHist.Json that
left its slow array open (the bug bc6032c051 fixed) still read PASS. The row must parse the text members. Offline.
"""
import ast
import os
import sys

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prove_companion_safety_fixes.py")
tree = ast.parse(open(PATH, encoding="utf-8").read())
fn = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "framehist_verdict"]
if not fn:
    print("FAIL: prove_companion_safety_fixes has no framehist_verdict")
    print("selftest_framehist_row: FAIL")
    sys.exit(1)
ns = {}
exec(compile(ast.Module(body=[ast.parse("import json").body[0]] + fn, type_ignores=[]), PATH, "exec"), ns)
v = ns["framehist_verdict"]

good = '{"windows":3,"plusOpenWindow":true,"hist":{"fast":[1,2],"slow":[3]}}'
cases = [
    ("merged parses", {"frameHist": {"merged": good, "session": '{"n":4}'}}, "PASS"),
    ("merged left its slow array open", {"frameHist": {"merged": good.replace("[3]", "[3"), "session": '{"n":4}'}}, "FAIL"),
    ("session does not parse", {"frameHist": {"merged": good, "session": '{"n":'}}, "FAIL"),
    ("no merged member", {"frameHist": {"session": '{"n":4}'}}, "UNMEASURED"),
    ("no frameHist", {"success": True}, "UNMEASURED"),
    ("frameHist is whole JSON text", {"frameHist": good}, "PASS"),
    ("frameHist is broken JSON text", {"frameHist": good[:-1]}, "FAIL"),
]
bad = []
for name, reply, want in cases:
    got = v(reply)[0]
    print("%s %s -> %s" % ("ok  " if got == want else "FAIL", name, got))
    if got != want:
        bad.append(name)
print("selftest_framehist_row: %s" % ("PASS" if not bad else "FAIL"))
sys.exit(1 if bad else 0)
