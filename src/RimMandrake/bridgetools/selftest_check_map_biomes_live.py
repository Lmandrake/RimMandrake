"""selftest_check_map_biomes_live.py - check_map_biomes_live exits by what it found.

Bridge code review 2026-12-13, biome-check-exits-0-on-missing-biomes: the check printed 'Do NOT stamp the planet' and
still exited 0, and it counted a get_defs row with no `found` field as found. Exit 1 when a biome is MISSING, 0 when
every one resolves, 2 when get_defs could not be read. The script runs on a fake bridge; the planet's tiles CSV is the
real one. Offline.
"""
import io
import os
import runpy
import sys
import types
from contextlib import redirect_stdout
from unittest.mock import patch

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "check_map_biomes_live.py")


def run(rows_for, *, refuse_connect=False):
    class Bridge:
        def connect(self):
            if refuse_connect:
                raise ConnectionRefusedError("game is down")

        def call(self, tool, p):
            names = [d.split("/", 1)[1] for d in p["defs"].split(";")]
            return rows_for(names)

    modules = {
        "rimbridge_client": types.SimpleNamespace(resolve_endpoint=lambda: ("fake", 0, "t"),
                                                  RimBridge=lambda **kw: Bridge()),
        "verify_frozen": types.SimpleNamespace(warn_if_stale=lambda *a: None),
    }
    out = io.StringIO()
    with patch.dict(sys.modules, modules), patch.object(sys, "path", sys.path[:]), redirect_stdout(out):
        try:
            runpy.run_path(PATH, run_name="__main__")
            code = 0
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    return code, out.getvalue()


every = lambda names: {"success": True, "defs": [{"defName": n, "found": True} for n in names]}
one_unmarked = lambda names: {"success": True, "defs": [{"defName": n, "found": True} for n in names[1:]] +
                                               [{"defName": names[0]}]}
one_not_found = lambda names: {"success": True, "defs": [{"defName": n, "found": True} for n in names[1:]],
                               "notFound": ["BiomeDef/" + names[0]]}
refused = lambda names: {"success": False, "message": "no game"}
bad = []
for name, rows, want in (("every biome resolves", every, 0), ("a row with no found field", one_unmarked, 1),
                         ("a biome in notFound", one_not_found, 1), ("get_defs refused", refused, 2)):
    code, out = run(rows)
    print("%s %s -> exit %r" % ("ok  " if code == want else "FAIL", name, code))
    if code != want:
        bad.append(name)
try:
    code, _ = run(every, refuse_connect=True)
except ConnectionRefusedError:
    code = 1
print("%s connection refused -> exit %r" % ("ok  " if code == 2 else "FAIL", code))
if code != 2:
    bad.append("connection refused")
print("selftest_check_map_biomes_live: %s" % ("PASS" if not bad else "FAIL"))
sys.exit(1 if bad else 0)
