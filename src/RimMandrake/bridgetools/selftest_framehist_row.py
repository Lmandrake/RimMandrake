"""selftest_framehist_row.py - prove_companion_safety_fixes' framehist_json_parses row can go red.

Bridge code review 2026-12-13, framehist-row-cannot-fail: jawa/health's frameHist arrives as a dict whose members
`merged` and `session` are JSON TEXT (JawaBenchHealthTools.cs). The row gave PASS for any dict, so a FrameHist.Json that
left its slow array open (the bug bc6032c051 fixed) still read PASS. The row must parse the text members. Offline.
"""
import ast
import contextlib
import io
import runpy
import types
from unittest.mock import patch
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

# settings_set_non_modsettings_refused decides on WHY the set was refused, not on one wording: the live reply of
# 2026-12-14 (Steve2) said "is neither a Verse.ModSettings class ..." and the row read FAIL on a correct refusal.
sfn = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "settings_refusal_verdict"]
if not sfn:
    print("FAIL: prove_companion_safety_fixes has no settings_refusal_verdict")
    bad.append("no settings_refusal_verdict")
else:
    exec(compile(ast.Module(body=[ast.parse("import json").body[0]] + sfn, type_ignores=[]), PATH, "exec"), ns)
    sv = ns["settings_refusal_verdict"]
    live = ("REFUSED: 'Verse.DebugSettings' is neither a Verse.ModSettings class nor a static *Settings class of a "
            "running mod's assembly; set writes only a mod's settings (list and get still read any type).")
    for name, reply, want in [
            ("the 2026-12-14 refusal", {"success": False, "message": live}, "PASS"),
            ("the 2026-11-15 refusal", {"success": False, "message": "Verse.DebugSettings does not derive from Verse.ModSettings"}, "PASS"),
            ("a write that went through", {"success": True, "message": "set"}, "FAIL"),
            ("refused for a missing field, not the type", {"success": False, "message": "No public field 'godMode' on Verse.DebugSettings"}, "FAIL")]:
        got = sv(reply)
        print("%s %s -> %s" % ("ok  " if got == want else "FAIL", name, got))
        if got != want:
            bad.append(name)
def call(tool, params, check=True):
    if tool == "jawa/mod_settings_field":
        action = params["action"]
        return {"get": {"value": False}, "set": {"success": False, "message": "REFUSED: not a Verse.ModSettings class"},
                "list": {"success": True, "count": 1}}[action]
    return {
        "jawa/map_info": {"success": True},
        "jawa/bridge_arg_report": {"ownStrict": True, "installed": True},
        "jawa/set_fog": {"success": False, "message": "does not declare"},
        "jawa/set_terrain_batch": {"success": False, "message": "No loaded map"},
        "jawa/flowworks_excavation_drive": {"success": False, "message": "0..64"},
        "jawa/world_cache_audit": {"refused": "more than 100000"},
        "jawa/health": {"success": True},
    }.get(tool, {})


bridge = types.SimpleNamespace(connect=lambda: None, call=call)
rb = types.SimpleNamespace(resolve_endpoint=lambda: ("fake", 1, "token"), RimBridge=lambda **kw: bridge)
out = io.StringIO()
with patch.dict(sys.modules, {"rimbridge_client": rb}), contextlib.redirect_stdout(out):
    try:
        runpy.run_path(PATH, run_name="__main__")
    except SystemExit as exc:
        rc = exc.code
    else:
        rc = 0
if rc != 2:
    print("FAIL missing histogram proof exit", rc, out.getvalue())
    bad.append("missing histogram proof exit")

print("selftest_framehist_row: %s" % ("PASS" if not bad else "FAIL"))
sys.exit(1 if bad else 0)
