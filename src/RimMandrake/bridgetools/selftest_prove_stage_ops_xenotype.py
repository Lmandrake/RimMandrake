#!/usr/bin/env python3
"""selftest_prove_stage_ops_xenotype.py - prove_stage_ops' R3 asks for a xenotype that the running game has.

Danger guarded: R3 asked for 'Hussar' only. On a list whose Cherry Picker config removes Hussar (Steve2, 2026-12-14:
every Biotech xenotype but Baseliner and Sanguophage removed), spawn_pawn refused "No XenotypeDef named 'Hussar'" with
no readBack block, R3 read FAIL and the proof exited 1, which the SteveDesktop worker books as a mod FAIL. The same R3,
asked as Sanguophage, held. The check: pick_xenotype returns the first candidate that jawa/get_defs resolves, never
Baseliner, and None (R3 could not look) when no candidate resolves. Offline; exit 0 on pass.
"""
import argparse
import ast
import contextlib
import io
import time
import types
import os
import sys

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prove_stage_ops.py")
tree = ast.parse(open(PATH, encoding="utf-8").read())
need = ("call", "pick_xenotype")
fns = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in need]
consts = [n for n in tree.body if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "XENOTYPES" for t in n.targets)]
if len(fns) != len(need) or not consts:
    print("FAIL: prove_stage_ops has no pick_xenotype / XENOTYPES")
    print("selftest_prove_stage_ops_xenotype: FAIL")
    sys.exit(1)
ns = {}
exec(compile(ast.Module(body=consts + fns, type_ignores=[]), PATH, "exec"), ns)
pick = ns["pick_xenotype"]


class Fake:
    def __init__(self, present):
        self.present = set(present)
        self.asked = []

    def call(self, tool, args, check=True):
        assert tool == "jawa/get_defs", tool
        name = args["defs"].split("/", 1)[1]
        self.asked.append(name)
        return {"success": True, "foundCount": int(name in self.present)}


bad = []
for name, present, want in [
        ("Hussar present", ["Baseliner", "Hussar", "Sanguophage"], "Hussar"),
        ("Hussar removed, Sanguophage kept (Steve2's Cherry Picker)", ["Baseliner", "Sanguophage"], "Sanguophage"),
        ("only Baseliner", ["Baseliner"], None),
        ("nothing answers", [], None)]:
    got = pick(Fake(present))
    print("%s %s -> %s" % ("ok  " if got == want else "FAIL", name, got))
    if got != want:
        bad.append(name)
if "Baseliner" in ns["XENOTYPES"]:
    print("FAIL: Baseliner is a candidate; a Muffalo given no xenotype reads as asked, so R3 could not see a wrong row")
    bad.append("baseliner candidate")
# Run the real main on a stand-in scene; only the actual R3 spawn is observed.
class Scene(Fake):
    def __init__(self):
        super().__init__(["Baseliner", "Sanguophage"])
        self.spawned = []

    def call(self, tool, args, check=True):
        if tool == "jawa/get_defs":
            return super().call(tool, args, check)
        if tool == "jawa/map_info":
            return {"sizeX": 250, "sizeZ": 250}
        if tool == "jawa/spawn_pawn":
            self.spawned.append(args["xenotype"])
            return {"success": False}
        return {}


scene = Scene()
ns.update(argparse=argparse, time=time, SIDE=20, KIND="Muffalo",
          proof_exit=types.SimpleNamespace(connect=lambda **kw: scene),
          build=lambda *args: ({}, {}, []),
          clean=lambda c, x, z, notes: (notes.append("offline") or {}, []),
          digests=lambda *args: ("terrain", "wall", ["pawn"]),
          blocks_ok=lambda *args: None)
main_fns = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("main", "block")]
exec(compile(ast.Module(body=main_fns, type_ignores=[]), PATH, "exec"), ns)
with contextlib.redirect_stdout(io.StringIO()):
    ns["main"]([])
if scene.spawned != ["Sanguophage"]:
    print("FAIL: R3 spawn requested", scene.spawned)
    bad.append("R3 spawn request")

print("selftest_prove_stage_ops_xenotype: %s" % ("FAIL" if bad else "PASS"))
sys.exit(1 if bad else 0)
