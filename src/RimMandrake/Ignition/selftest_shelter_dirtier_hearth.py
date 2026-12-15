#!/usr/bin/env python3
"""selftest_shelter_dirtier_hearth.py - sc_shelter's dirtier hearth stays dirtier than a campfire, and its outside premise asks
only what its rows read.

Danger it guards: a tuning change to the campfire's smoke (Game/Air.cs CampfireSmokePerStep) silently makes the shelter scene's
"dirtier hearth" (RM_IgnitionFixture_TarSmoke) the cleaner one, and the scene reads UNMEASURED live after a 16-minute run
(sitting of 2026-12-14: staged_dirtier INVALID [0.137, 0.217] after e18047bb2f raised the campfire from 0.30 to 0.95).
The scene was designed with tar at twice a campfire's emission (0.6 against 0.30); this test re-derives that from both
sources: TAR_SOURCES x the fixture's amount >= 2 x CampfireSmokePerStep x the vanilla Campfire's fireSize (1, read from
Data/Core/Defs/ThingDefs_Buildings/Buildings_Temperature.xml on 2026-12-15).

Cases: the shipped constants hold the ratio; a planted single tar source fails it; the staging puts TAR_SOURCES tar fixtures in
each tar room on free interior cells; staged_outside reads OK when C's own vent is smokier than a lone bank but cleaner than
E's (the reading of 2026-12-14), and INVALID when E's bank is missing.
Exit 0 all PASS, 1 a FAIL.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "scenes"))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "Utils")))
import sc_shelter  # noqa: E402

CAMPFIRE_FIRE_SIZE = 1.0      # vanilla Campfire CompProperties_FireOverlay.fireSize (read 2026-12-15, see the docstring)
DESIGN_RATIO = 2.0            # tar against a campfire, the scene's design (0.6 against 0.30 before e18047bb2f)
fails = []


def say(ok, text):
    print(("PASS  " if ok else "FAIL  ") + text)
    if not ok:
        fails.append(text)


def campfire_per_step():
    src = open(os.path.join(HERE, "Source", "Game", "Air.cs"), encoding="utf-8").read()
    m = re.search(r"const double CampfireSmokePerStep\s*=\s*([0-9.]+)", src)
    return float(m.group(1)) if m else None


def tar_amount():
    root = ET.parse(os.path.join(HERE, "Defs", "Fixtures", "RM_IgnitionFixtures.xml")).getroot()
    for td in root.iter("ThingDef"):
        if td.findtext("defName") == "RM_IgnitionFixture_TarSmoke":
            for li in td.iter("li"):
                if li.findtext("amount") is not None:
                    return float(li.findtext("amount"))
    return None


def holds(sources, tar, camp):
    return sources * tar >= DESIGN_RATIO * camp * CAMPFIRE_FIRE_SIZE


camp, tar = campfire_per_step(), tar_amount()
say(camp is not None and tar is not None, "read CampfireSmokePerStep (%s) and the TarSmoke fixture's amount (%s)" % (camp, tar))
if camp is not None and tar is not None:
    say(holds(sc_shelter.TAR_SOURCES, tar, camp),
        "%d tar sources x %.2f >= %.1f x campfire %.2f: the tar rooms stay the dirtier hearth" % (
            sc_shelter.TAR_SOURCES, tar, DESIGN_RATIO, camp))
    say(not holds(1, tar, camp), "planted fault: one tar source (%.2f) fails the ratio against %.2f" % (tar, camp))

th, _ = sc_shelter._stage()
walls = {tuple(v["at"]) for k, v in th.items() if k.startswith("w_")}
for r in ("F", "G", "H"):
    g = sc_shelter._geo(r)
    hearth = th.get(r + "_hearth", {})
    extra = th.get(r + "_tar_more", {})
    tar_def = "RM_IgnitionFixture_TarSmoke"
    primary = hearth.get("thing") == tar_def and hearth.get("at") == g["hearth"]
    cells = [hearth["at"]] if primary else []
    if extra.get("thing") == tar_def:
        cells.extend(extra["at"])
    inside = all(g["bx"] < x < g["bx"] + 6 and g["wz"] < z < g["wz"] + 6 for x, z in cells)
    clear = not ({tuple(g["inside"]), tuple(g["centre"]), tuple(g["vent"]), tuple(g["door"])} & set(cells)) and not (walls & set(cells))
    say(primary and len(cells) == len(set(cells)) == sc_shelter.TAR_SOURCES and inside and clear,
        "room %s burns %d tar fixtures on free interior cells %s" % (r, len(cells), cells))


def staged_outside(readings):
    rows = sc_shelter.decide(readings)
    return [row for row in rows if row["id"] == "staged_outside"][0]["verdict"]


good = sc_shelter._good()
seen = dict(good, **{"E.outside": 0.882, "I.outside": 0.380, "J.outside": 0.380, "C.outside": 0.477})
v = staged_outside(seen)
say(v == "PASS", "staged_outside on the reading of 2026-12-14 (E 0.882, I 0.380, J 0.380, C 0.477) stands (got %s)" % v)
# E's own campfire can leave smoke outside even when the bank never registered.
v = staged_outside(dict(seen, **{"E.outside": 0.50, "E.bank_applied": False}))
say(v == "INVALID", "an inactive E bank with vented campfire smoke reads INVALID (got %s)" % v)
v = staged_outside(dict(seen, **{"E.outside": 0.0}))
say(v == "INVALID", "planted fault: no bank before E reads INVALID (got %s)" % v)
v = staged_outside(dict(seen, **{"C.outside": 0.9}))
say(v == "INVALID", "planted fault: C's outside denser than E's reads INVALID (got %s)" % v)

print("RESULT: %s" % ("GREEN" if not fails else "RED (%d)" % len(fails)))
sys.exit(1 if fails else 0)
