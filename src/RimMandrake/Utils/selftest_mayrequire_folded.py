#!/usr/bin/env python3
"""Selftest: MayRequire naming a FOLDED packageId (MAYREQUIRE_REPAIR_GUARDS_NAME_A_GHOST).

A composed mod drops every folded packageId from the mod list, so a MayRequire
naming one can never be satisfied and RimWorld silently drops the guarded node.
Deploy rewrites them to the composed id in the DEPLOYED copy (compose and
ordinary mods alike); this test proves the rewrite, the staging and the scanner
on planted trees, and prints the measured census of the real src/.

    python3 src/RimMandrake/Utils/selftest_mayrequire_folded.py
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import biomes_compose as B                                      # noqa: E402

SRC = os.path.abspath(os.path.join(HERE, "..", ".."))
SRC = os.path.join(SRC, "src") if os.path.basename(SRC) != "src" else SRC
fails = []


def check(ok, what):
    print("  %s %s" % ("ok  " if ok else "FAIL", what))
    if not ok:
        fails.append(what)


M = {"a.folded": "x.composed", "b.folded": "x.composed"}
t, h = B.rewrite_mayrequire('<li MayRequire="a.folded"/> <li MayRequireAnyOf="a.folded,b.folded,c.keep"/>'
                            ' <li MayRequire="c.keep"/>', M)
check(t == '<li MayRequire="x.composed"/> <li MayRequireAnyOf="x.composed,c.keep"/> <li MayRequire="c.keep"/>',
      "rewrites single + comma list, dedupes, leaves others (%r)" % t)
check(len(h) == 3, "3 hits")
t2, h2 = B.rewrite_mayrequire('<li MayRequire="C.KEEP"/>', M)
check(not h2 and t2 == '<li MayRequire="C.KEEP"/>', "untouched when nothing folded")

tmp = tempfile.mkdtemp(prefix="st_mr_")
try:
    d = os.path.join(tmp, "Mod")
    os.makedirs(os.path.join(d, "Defs"))
    for n, txt in (("Defs/bad.xml", '<Defs><X MayRequire="a.folded"/></Defs>'),
                   ("Defs/ok.xml", "<Defs><X/></Defs>")):
        with open(os.path.join(d, n), "w", encoding="utf-8") as fh:
            fh.write(txt)
    st = B.stage_rewritten(d, M, log=lambda *_: None)
    check(st is not None, "stage produced for an offending mod")
    if st:
        got = open(os.path.join(st, "Defs", "bad.xml"), encoding="utf-8").read()
        check('MayRequire="x.composed"' in got, "staged copy rewritten")
        check(os.path.islink(os.path.join(st, "Defs", "ok.xml")), "clean file is a link, untouched")
        check('a.folded' in open(os.path.join(d, "Defs", "bad.xml")).read(), "source never modified")
        shutil.rmtree(os.path.dirname(st), ignore_errors=True)
    os.remove(os.path.join(d, "Defs", "bad.xml"))
    check(B.stage_rewritten(d, M, log=lambda *_: None) is None, "no stage when clean")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# FindMod by NAME (FINDMOD_GUARDS_REPAIR_GHOSTS_BY_NAME_TOO)
NM = {"old kit": "New Composed"}
x = "<Patch><Operation Class=\"PatchOperationFindMod\"><mods>\n<li>Old Kit</li><li>Other</li><li>New Composed</li></mods></Operation></Patch>"
t, h = B.rewrite_findmod(x, NM)
check(t.count("New Composed") == 1 and "<li>Other</li>" in t and h == ["Old Kit"],
      "FindMod name rewritten to the composed name, de-duplicated, others kept (%r)" % t)
check(B.rewrite_findmod("<li>Old Kit</li>", NM)[1] == [], "an <li> outside <mods> is not touched")
check(B.rewrite_findmod("<mods><li>Core</li></mods>", NM)[0] == "<mods><li>Core</li></mods>", "unrelated FindMod untouched")
tmp = tempfile.mkdtemp(prefix="st_fm_")
try:
    d = os.path.join(tmp, "Mod")
    os.makedirs(os.path.join(d, "Patches"))
    open(os.path.join(d, "Patches", "p.xml"), "w", encoding="utf-8").write(x)
    st = B.stage_rewritten(d, {}, log=lambda *_: None, names=NM)
    check(st is not None and "<li>New Composed</li>" in open(os.path.join(st, "Patches", "p.xml"), encoding="utf-8").read(),
          "stage rewrites a FindMod name in the deployed copy")
    check("Old Kit" in open(os.path.join(d, "Patches", "p.xml")).read(), "source never modified (FindMod)")
    if st:
        shutil.rmtree(os.path.dirname(st), ignore_errors=True)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
fn_ = B.folded_names(SRC)
check(len(fn_) > 0, "real src: %d folded mod names" % len(fn_))
# Sanity probe on a planted tree: the probes were two real FlowWorks files, and went red when FlowWorks deleted them.
tmp = tempfile.mkdtemp(prefix="st_ghost_")
try:
    os.makedirs(os.path.join(tmp, "Mod", "Patches"))
    with open(os.path.join(tmp, "Mod", "Patches", "planted.xml"), "w", encoding="utf-8") as fh:
        fh.write(x.replace("<Patch>", '<Patch><Operation MayRequire="a.folded"/>'))
    check([f[2] for f in B.scan_ghost_findmods(tmp, NM)] == ["Old Kit"], "scanner sees a planted FindMod guard by name")
    check([f[3:] for f in B.scan_ghost_guards(tmp, M)] == [("a.folded", True)], "scanner sees a planted MayRequire ghost")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
fmods = B.scan_ghost_findmods(SRC)
print("MEASURED: %d FindMod <li> site(s) in src/ name a folded mod by NAME (deploy rewrites to the composed name):" % len(fmods))
for f in fmods:
    print("  %s:%d %r" % (f[0], f[1], f[2]))

fm = B.folded_ids(SRC)
check(len(fm) > 0, "real src: %d folded ids" % len(fm))
found = B.scan_ghost_guards(SRC)
print("\nMEASURED: %d MayRequire site(s) in src/ name a folded id; %d are true ghosts (no satisfiable member):"
      % (len(found), sum(1 for f in found if f[4])))
for f in found:
    print("  %s %s:%d %s=%s" % ("GHOST" if f[4] else "warn ", f[0], f[1], f[2], f[3]))
print("(deploy rewrites all of them in the deployed copy; src/ is untouched)")
print("PASS" if not fails else "FAIL: %d" % len(fails))
sys.exit(1 if fails else 0)
