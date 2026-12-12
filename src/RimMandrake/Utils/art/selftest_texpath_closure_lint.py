#!/usr/bin/env python3
"""Offline: texpath_closure_lint classes each reference right on a hand-built src tree, and goes red on the planted
fault it exists for (a def of one package naming a picture that only a mod outside its dependency closure ships: the
TruffleMole case of RIMMANDRAKE_FIX_BIVALVE_LATTICE_FROSTBITE_CONFIG_ERRORS).

    python3 src/RimMandrake/Utils/art/selftest_texpath_closure_lint.py
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import texpath_closure_lint as C  # noqa: E402
import lint_def_type_refs as T  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, detail))
    if not cond:
        FAILS.append(name)


def about(root, pkg, deps=()):
    (root / "About").mkdir(parents=True, exist_ok=True)
    d = "".join("<li><packageId>%s</packageId></li>" % x for x in deps)
    (root / "About" / "About.xml").write_text(
        "<ModMetaData><packageId>%s</packageId><name>%s</name><modDependencies>%s</modDependencies></ModMetaData>"
        % (pkg, pkg, d))


def png(root, rel):
    p = root / "Textures" / (rel + ".png")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"\x89PNG")


def defs(root, body):
    p = root / "Defs" / "D.xml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<Defs>%s</Defs>" % body)
    return p


def run(a_deps=(), a_body="", vanilla=lambda tp: False):
    tmp = Path(tempfile.mkdtemp(prefix="closure_"))
    old_src = T.SRC
    try:
        src = tmp / "src"
        a, b = src / "RimMandrake" / "A", src / "RimStarWars" / "B"
        about(a, "mandrake.rm.a", a_deps)
        about(b, "mandrake.rsw.b")
        png(a, "Things/Own/Own_south")
        png(b, "swanimals/Mole/Mole_south")       # a Graphic_Multi facing
        png(b, "Things/Pawn/Animal/Iguana/Dessicated_Iguana_south")   # a vanilla path an outside mod also ships
        f = defs(a, a_body)
        T.SRC = str(src)
        graph = T.DepGraph(str(src))
        roots = sorted(p for p in src.glob("*/*/Textures"))
        rows = C.census(files=[f], roots=roots, graph=graph, vanilla=vanilla)
        return {r["texPath"]: r["class"] for r in rows}
    finally:
        T.SRC = old_src
        shutil.rmtree(tmp)


def thing(tex, attr=""):
    return "<ThingDef%s><defName>X</defName><graphicData><texPath>%s</texPath></graphicData></ThingDef>" % (attr, tex)


r = run(a_body=thing("Things/Own/Own"))
check("own picture reads IN_CLOSURE", r.get("Things/Own/Own") == "IN_CLOSURE", r)
r = run(a_body=thing("swanimals/Mole/Mole"))
check("planted: outside-only picture reads OUT_OF_CLOSURE", r.get("swanimals/Mole/Mole") == C.FAIL_CLASS, r)
r = run(a_deps=("mandrake.rsw.b",), a_body=thing("swanimals/Mole/Mole"))
check("a hard dependency on the shipper reads IN_CLOSURE", r.get("swanimals/Mole/Mole") == "IN_CLOSURE", r)
r = run(a_body=thing("swanimals/Mole/Mole", ' MayRequire="mandrake.rsw.b"'))
check("MayRequire naming the shipper reads GUARDED", r.get("swanimals/Mole/Mole") == "GUARDED", r)
r = run(a_body=thing("swanimals/Mole/Mole", ' MayRequire="ludeon.rimworld.odyssey"'))
check("MayRequire naming another mod stays OUT_OF_CLOSURE", r.get("swanimals/Mole/Mole") == C.FAIL_CLASS, r)
r = run(a_body=thing("swanimals/Mole/Mole", ' MayRequireAnyOf="mandrake.rsw.b,mandrake.rsw.c"'))
check("MayRequireAnyOf can load without the shipper", r.get("swanimals/Mole/Mole") == C.FAIL_CLASS, r)
r = run(a_body=thing("swanimals/Mole/Mole", ' MayRequireAnyOf="mandrake.rsw.b"'))
check("MayRequireAnyOf with one shipper reads GUARDED", r.get("swanimals/Mole/Mole") == "GUARDED", r)

for branch, expected in (("match", "GUARDED"), ("nomatch", C.FAIL_CLASS)):
    r = run(a_body=(
        '<Operation Class="PatchOperationFindMod"><mods><li>mandrake.rsw.b</li></mods>'
        '<{branch} Class="PatchOperationAdd"><xpath>Defs</xpath><value>{body}</value></{branch}></Operation>'
    ).format(branch=branch, body=thing("swanimals/Mole/Mole")))
    check(f"PatchOperationFindMod {branch} reads {expected}", r.get("swanimals/Mole/Mole") == expected, r)

r = run(a_body=thing("Things/Pawn/Animal/Iguana/Dessicated_Iguana"),
        vanilla=lambda tp: tp == "Things/Pawn/Animal/Iguana/Dessicated_Iguana")
check("a base-game path an outside mod also ships reads VANILLA",
      r.get("Things/Pawn/Animal/Iguana/Dessicated_Iguana") == "VANILLA", r)
r = run(a_body=thing("swanimals/Mole/Mole"), vanilla=None)
check("no base-game archive: UNMEASURED, never a pass", r.get("swanimals/Mole/Mole") == "UNMEASURED", r)
r = run(a_body=thing("Nowhere/Gone") + thing("UI/Icons/X"))
check("a path no src mod ships, and UI/, are not judged here", not r, r)
print("\n%s" % ("ALL OK" if not FAILS else "FAILED: %s" % FAILS))
sys.exit(1 if FAILS else 0)
