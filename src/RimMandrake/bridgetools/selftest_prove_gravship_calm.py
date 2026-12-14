"""selftest_prove_gravship_calm.py - prove_gravship's site calm that fails is UNMEASURED (exit 2), never a FAIL (exit 1).

Bridge code review 2026-12-13, exit-one-gravship-calm-failure: a quicktest map whose jawa/quiet_site calm did not read
CALM went through need() and exited 1, a FAIL of the gravship, though the site and not the gravship failed.
prove_gravship.py is a top-level script that connects at import, so its calm_site and need functions are read out of
the file and run on a fake bridge. The entry point also runs with a fake bridge to verify that a failed calm stops
the script before any gravship operation. Offline.
"""
import ast
import io
import os
import runpy
import sys
import types
from contextlib import redirect_stdout
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "prove_gravship.py")


def functions(*names):
    tree = ast.parse(open(PATH, encoding="utf-8").read())
    keep = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    return compile(ast.Module(body=keep, type_ignores=[]), PATH, "exec")


def run(reply):
    calls = []

    def call(tool, **p):
        calls.append((tool, p.get("action")))
        return reply if p.get("action") == "calm" else {"success": True}
    ns = {"call": call, "sys": sys, "print": lambda *a, **k: None}
    exec(functions("need", "calm_site"), ns)
    try:
        ns["calm_site"]()
        return 0, calls
    except SystemExit as e:
        return e.code, calls


def run_entrypoint(calm_reply):
    class ReachedGravship(Exception):
        pass

    class Bridge:
        def connect(self):
            pass

        def call(self, tool, args):
            if tool == "rimworld/get_game_info":
                return {"status": "main_menu"}
            if tool in ("rimworld/start_debug_game_ready", "jawa/get_roof_batch", "jawa/get_terrain_batch"):
                return {"success": True}
            if tool == "jawa/quiet_site" and args["action"] == "calm":
                return calm_reply
            raise ReachedGravship(tool)

    modules = {
        "rimbridge_client": types.SimpleNamespace(
            resolve_endpoint=lambda: ("fake", 0, ""), RimBridge=lambda **kwargs: Bridge()
        ),
        "await_lifecycle": types.SimpleNamespace(await_lifecycle=lambda *args: types.SimpleNamespace(ok=True)),
    }
    out = io.StringIO()
    with patch.dict(sys.modules, modules), patch("atexit.register"), patch.object(sys, "path", sys.path[:]), redirect_stdout(out):
        try:
            runpy.run_path(PATH, run_name="__main__")
        except SystemExit as e:
            return e.code, out.getvalue()
        except ReachedGravship as e:
            return None, "the proof continued to %s" % e
    return None, "the proof returned without stopping"


bad = []
code, _ = run({"success": True, "verdict": "CALM"})
if code != 0:
    bad.append("a CALM site stopped the proof (exit %r)" % code)
for reply in ({"success": True, "verdict": "NOT CALM"}, {"success": False, "error": "no map"}):
    code, _ = run(reply)
    if code != 2:
        bad.append("a calm that failed (%s) exits %r, not 2 (UNMEASURED)" % (reply, code))
code, output = run_entrypoint({"success": True, "verdict": "NOT CALM"})
if code != 2 or "UNMEASURED:" not in output:
    bad.append("the entry point did not stop at calm (exit %r): %s" % (code, output.strip()))
for b in bad:
    print("FAIL:", b)
print("selftest_prove_gravship_calm: %s" % ("PASS" if not bad else "FAIL"))
sys.exit(1 if bad else 0)
