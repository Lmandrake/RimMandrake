"""RIMMANDRAKE_REPLACE_ROPE_BRIDGE_MENU_ICON_HIS_KEEP_HOLDS_OLD_PLANKS: the rope bridge's build-menu icon is the owner's
pick A (his words, 2026-11-29: "Rope bridge A is better."), and only the menu icon changed.

1. The def RM_SuspensionDeck_Rope draws its menu icon from uiIconPath, and that picture is A
   (art_source/NextArt_2026-11-29/g9_11_options/ropeicon_A_span.png), byte for byte.
2. The def's world graphic (texPath, also what its blueprint draws) is the rope atlas, not the menu icon.
3. The rope atlas that art_source/SuspensionLooks/build_deck_atlas.py builds is pixel-identical to the installed atlas,
   so a rebuild (build_deck_atlas.py --install --only Rope) does not turn the menu icon into the deck. The builder once
   took the rope atlas from the menu icon file itself; this check is red when it does so again.

Can-fail: --canfail plants two faults in memory (the old plank icon as the menu icon; the builder reading the menu icon
as its rope source) and each must FAIL.
    python3 src/RimMandrake/FlowWorks/selftest_flowworks_rope_icon.py [--canfail]
"""
from __future__ import annotations

import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "Textures")
DEFS = os.path.join(HERE, "Defs", "Pits", "ThingDefs", "RM_SuspensionBridges.xml")
PICK = os.path.join(HERE, "art_source", "NextArt_2026-11-29", "g9_11_options", "ropeicon_A_span.png")
OLD_ICON_AT = "412d4c08d3"    # a commit whose menu icon is the old plank picture he kept (ccefd127b84a)
sys.path.insert(0, os.path.join(HERE, "art_source", "SuspensionLooks"))
import build_deck_atlas as B  # noqa: E402


def rope_def():
    for d in ET.parse(DEFS).getroot().findall("ThingDef"):
        if d.findtext("defName") == "RM_SuspensionDeck_Rope":
            return d
    return None


def check(icon_bytes=None, atlas_source=None):
    """icon_bytes / atlas_source: a planted fault (the can-fail run); None reads the real files and the real builder."""
    fails = []
    d = rope_def()
    if d is None:
        return ["RM_SuspensionDeck_Rope: no such ThingDef in %s" % DEFS]
    icon = d.findtext("uiIconPath")
    tex = d.findtext("graphicData/texPath")
    if not icon:
        return ["RM_SuspensionDeck_Rope has no uiIconPath: the menu would show its atlas"]
    if icon_bytes is None:
        with open(os.path.join(TEX, icon + ".png"), "rb") as f:
            icon_bytes = f.read()
    with open(PICK, "rb") as f:
        if icon_bytes != f.read():
            fails.append("menu icon %s is not his pick A (%s)" % (icon, os.path.relpath(PICK, HERE)))
    if not tex or tex == icon:
        fails.append("RM_SuspensionDeck_Rope graphic texPath %r is the menu icon: the blueprint and the deck would draw it" % tex)
    job = next((j for j in B.JOBS if j[1] == tex), None)
    if job is None:
        fails.append("build_deck_atlas.py has no job that writes %s" % tex)
        return fails
    if atlas_source is None:   # the builder's own source for this job (source_png), else its plain Textures path
        atlas_source = B.source_png(job[0]) if hasattr(B, "source_png") else os.path.join(TEX, job[0] + ".png")
    src = Path(atlas_source)
    built = np.asarray(B.build(src, job[2]), dtype=np.int16)
    shipped = np.asarray(Image.open(os.path.join(TEX, tex + ".png")).convert("RGBA"), dtype=np.int16)
    if built.shape != shipped.shape or np.abs(built - shipped).max() > 0:
        fails.append("build_deck_atlas.py would change the installed rope atlas %s (its source %s): a rebuild changes how "
                     "the rope bridge and its blueprint draw" % (tex, job[0]))
    return fails


def main():
    if "--canfail" in sys.argv[1:]:
        d = rope_def()
        icon = d.findtext("uiIconPath")
        planted = {
            "old plank icon": dict(icon_bytes=subprocess.run(
                ["git", "-C", HERE, "show", "%s:./Textures/%s.png" % (OLD_ICON_AT, icon)], capture_output=True, check=True).stdout),
            "builder reads the menu icon": dict(atlas_source=os.path.join(TEX, icon + ".png")),
        }
        bad = 0
        for name, kw in planted.items():
            f = check(**kw)
            print("planted %-28s -> %s" % (name, "FAIL (good): " + f[0] if f else "PASS (BAD: the check cannot fail)"))
            bad += not f
        return 1 if bad else 0
    fails = check()
    for f in fails:
        print("FAIL", f)
    print("selftest_flowworks_rope_icon: %s" % ("FAIL (%d)" % len(fails) if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
