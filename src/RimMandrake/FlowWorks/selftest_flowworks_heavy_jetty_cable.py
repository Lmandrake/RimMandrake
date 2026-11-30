"""RIMMANDRAKE_MATCH_HEAVY_JETTY_CABLE_TO_HIS_BRIDGE_PICK: a heavy jetty draws the same cable as the heavy bridge.

The owner's 2026-11-29 picks gave the heavy bridge a thin steel wire rope (Scrapper) and a thin black steel cable
(Industrial), installed through the art ledger at 4da9e52be1. A heavy jetty beside a heavy bridge must show that same
cable: in each of the two looks, the heavy jetty style's RM_DeckArtExtension names the same `cable` texture and the same
`cableThick` as the heavy bridge style of that look, and that texture is installed.

Can-fail: --canfail plants two faults in memory (the Scrapper jetty back on the old chain; the Industrial jetty at the old
rope thickness) and each must FAIL.
    python3 src/RimMandrake/FlowWorks/selftest_flowworks_heavy_jetty_cable.py [--canfail]
"""
from __future__ import annotations

import copy
import os
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "Textures")
STYLES = os.path.join(HERE, "Defs", "Pits", "ThingDefs", "RM_SuspensionStyles.xml")
LOOKS = ("Scrapper", "Industrial")


def _styles():
    return {d.findtext("defName"): d for d in ET.parse(STYLES).getroot().iter("ThingStyleDef")}


def _cable(style):
    ext = style.find("modExtensions/li") if style is not None else None
    if ext is None:
        return None, None
    try:
        thick = float(ext.findtext("cableThick"))
    except (TypeError, ValueError):
        thick = None
    return ext.findtext("cable"), thick


def _installed(rel):
    """The PNG is on disk, or tracked by git (a slim clone holds no media on disk; git still lists it)."""
    path = os.path.join(TEX, rel + ".png")
    if os.path.isfile(path):
        return True
    r = subprocess.run(["git", "-C", HERE, "ls-files", "--error-unmatch", path], capture_output=True)
    return r.returncode == 0


def check(styles=None):
    styles = styles if styles is not None else _styles()
    fails = []
    for look in LOOKS:
        bridge, jetty = "RM_SuspensionDeck_Heavy_" + look, "RM_SuspensionJetty_Heavy_" + look
        if bridge not in styles or jetty not in styles:
            fails.append("%s: no such ThingStyleDef" % (bridge if bridge not in styles else jetty))
            continue
        bc, bt = _cable(styles[bridge])
        jc, jt = _cable(styles[jetty])
        if not bc or bt is None:
            fails.append("%s: no cable or cableThick to match" % bridge)
            continue
        if jc != bc:
            fails.append("%s: cable %s, the heavy bridge draws %s" % (jetty, jc, bc))
        if jt is None or abs(jt - bt) > 1e-6:
            fails.append("%s: cableThick %s, the heavy bridge draws %s" % (jetty, jt, bt))
        if jc and not _installed(jc):
            fails.append("%s: cable texture not installed: %s" % (jetty, jc))
    return fails


def canfail():
    real = _styles()
    plants = []
    s = copy.deepcopy(real)
    s["RM_SuspensionJetty_Heavy_Scrapper"].find("modExtensions/li/cable").text = \
        "RimMandrake/FlowWorks/SuspensionBridge/Cables/RM_Cable_Chain"
    plants.append(("Scrapper jetty back on the old chain", s))
    s = copy.deepcopy(real)
    s["RM_SuspensionJetty_Heavy_Industrial"].find("modExtensions/li/cableThick").text = "0.081"
    plants.append(("Industrial jetty at the old rope thickness", s))
    ok = True
    for what, styles in plants:
        got = check(styles)
        print("%s  planted: %s -> %s" % ("FAIL (good)" if got else "PASS (BAD)", what, got[:1]))
        ok = ok and bool(got)
    return ok


def main():
    if "--canfail" in sys.argv:
        ok = canfail()
        print("can-fail OK" if ok else "can-fail BROKEN: a planted fault passed")
        return 0 if ok else 1
    fails = check()
    for f in fails:
        print("FAIL", f)
    print("PASS selftest_flowworks_heavy_jetty_cable" if not fails
          else "FAIL selftest_flowworks_heavy_jetty_cable (%d)" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
