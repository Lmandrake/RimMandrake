#!/usr/bin/env python3
"""selftest_retired_in_lists.py - no list that this repo keeps holds a retired mod, and the check can see one.

The user's card of 2026-12-23: the ten old face mods leave now. A list that still named one put it back into a game at the
next `modlist_swap.py --restore`. Offline: reads the committed lists and temp files."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import retired_in_lists as R  # noqa: E402
import retired_mods  # noqa: E402

FACE = ("nals.facialanimation", "nals.facialanimationexperimentals", "danzinagri.facialanimationcompatabilityproject",
        "vanillaexpanded.vtexe.facialanims", "reel.facialanims", "sd.fa.geneticheadsframework", "sd.fa.geneticheadsbiotech",
        "sd.fa.geneticheadsmods", "sd.fa.reelsadjustments", "sd.fa.vteadjustments")
STAY = ("lazyfridaystudio.genesexpandedeyes", "lts.geg", "eoralmilk.faceaddonframework")
XML = ('<?xml version="1.0" encoding="utf-8"?>\n<ModsConfigData>\n  <activeMods>\n%s  </activeMods>\n'
       "  <knownExpansions>\n  </knownExpansions>\n</ModsConfigData>\n")
fails = []


def check(what, ok):
    print(("  ok   " if ok else "  FAIL ") + what)
    if not ok:
        fails.append(what)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def listed(*ids):
    return XML % "".join("    <li>%s</li>\n" % i for i in ids)


def quiet(paths, *a):
    said = []
    return R.check(paths, *a, out=said.append), "\n".join(said)


print("the ten old face mods are retired from every list; the two eye-gene mods stay")
for i in FACE:
    check("%s may be in no list" % i, retired_mods.is_retired(i) and retired_mods.out_of_every_list(i))
for i in STAY:
    check("%s is not retired" % i, not retired_mods.is_retired(i))

print("the lists of this repo")
kept = R.repo_lists()
names = [os.path.basename(p) for p in kept]
for need in ("ModsConfig.FULL.LATEST.xml", "ModsConfig.MINIMAL.xml", "ModsConfig.SHIP.RULED_2026-10-20.xml", "manifest.FULL.json",
             "small_list.json"):
    check("%s is one of the lists read" % need, need in names)
(bad, blind), said = quiet(kept)
check("%d lists, none holds a retired mod and each was read%s" % (len(kept), "\n" + said if said else ""), (bad, blind) == (0, 0))

print("the check sees")
with tempfile.TemporaryDirectory() as t:
    (bad, blind), said = quiet([write(t + "/a.xml", listed("ludeon.rimworld", "Nals.FacialAnimation"))])
    check("one of the ten in a list, in any letter case, is a fault and is named", bad == 1 and "nals.facialanimation" in said)
    steam = [write(t + "/s.xml", listed("ludeon.rimworld", "Nals.FacialAnimation_steam"))]
    for how, args in (("in the repo", ()), ("on a machine", (retired_mods.out_of_every_list,))):
        (bad, blind), said = quiet(steam, *args)
        check("the Steam copy's id (_steam) is the same mod %s: a fault, and named" % how,
              (bad, blind) == (1, 0) and said.startswith("RETIRED") and "nals.facialanimation_steam" in said)
    (bad, blind), said = quiet([write(t + "/b.xml", listed("ludeon.rimworld", *STAY))])
    check("a list with the mods that stay is clean", (bad, blind, said) == (0, 0, ""))
    (bad, blind), said = quiet([write(t + "/c.json", json.dumps({"mod": "X", "why": "not reel.facialanims", "also": {}}))])
    check("prose that names a retired mod is no fault", (bad, blind) == (0, 0))
    (bad, blind), said = quiet([write(t + "/d.json", json.dumps({"also": {"reel.facialanims": "why"}}))])
    check("a small list that adds a retired mod by its key is a fault", bad == 1)
    (bad, blind), said = quiet([write(t + "/e.xml", "<ModsConfigData><activeMods>"), t + "/absent.xml"])
    check("a torn list and an absent list read NOT READ, never clean", (bad, blind) == (0, 2))
    start = write(t + "/f.xml", listed("ludeon.rimworld", "mlie.advancedbiomes"))
    (bad, blind), said = quiet([start], retired_mods.out_of_every_list)
    check("on a machine a biome donor of a start save is a note, no fault", bad == 0 and said.startswith("NOTE"))
    check("in the repo the same donor is a fault", quiet([start])[0][0] == 1)

    runs = t + "/hansolo/runs/First-1/"
    want = [write(runs + "outbox/ModsConfig.FIRSTLANDING.xml", ""), write(runs + "tools/live/ModsConfig.ARMS_FULL.xml", ""),
            write(runs + "work/ModsConfig.FIRSTLANDING.r10.xml", "")]
    write(runs + "work/ModsConfig.FIRSTLANDING.r9.xml", "")
    check("HanSolo's lists: outbox, tools/live and the newest work list", sorted(R.hansolo_lists(t + "/hansolo")) == sorted(want))
    check("a machine with no HanSolo folder has none", R.hansolo_lists(t + "/none") == [])

print("%s: %d failure(s)" % (os.path.basename(__file__), len(fails)))
sys.exit(1 if fails else 0)
