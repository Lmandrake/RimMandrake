"""Offline guard (bar blast_show_fire_and_flash): the thrown dirt and stone are drawn over the fireball, in the game's frame.

The danger: the clods and chips (RM_KnockbackBlastDirt, RM_KnockbackBlastStone) sit on altitude MoteOverhead, above the
fireball's Gas, but the game's camera draws transparent materials in render-queue order first: their Mote shader is queue
3000 and the glow (MoteGlow) is 3151, so the additive fireball is drawn over them and washes them out for its whole life.
In-game visit 2 of 0.3.0: art judge 7 refused blast_show_fire_and_flash because the game's own frame showed no thrown stones
over the fireball on he_rough, he_soil and ied_soil (the off-screen capture, which orders by altitude, drew 8 to 12 there;
visit_2/evidence/art_judge_sc_blast_show_7.md). Shader queues read from RimWorld 1.7's resources.assets: Custom/Mote
Transparent (3000), Custom/Mote glow Transparent+151, Custom/Mote Psychic* Transparent+152, Custom/Sun shadow +170,
Custom/Fog of war Transparent+175.

Each debris graphic names a renderQueue (GraphicData.renderQueue, passed into its material by Graphic_Single) above the
glow and the psychic motes (3152) and below the sun shadow (3170), so the fog of war still covers it. The live check
(proof/scene_blast_show.py, its _screen shots, and a fresh judge) decides the bar; this test keeps the queue from going
back. Exit 0 green, 1 red.
"""
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
FLECKS = os.path.join(HERE, "Defs", "FleckDefs", "RM_KnockbackBlast_Flecks.xml")
DEBRIS = ("RM_KnockbackBlastDirt", "RM_KnockbackBlastStone")
ABOVE, BELOW = 3152, 3170       # Custom/Mote Psychic* (the highest glow), Custom/Sun shadow


def debris_queue_faults(path=FLECKS):
    """-> (debris graphics read, [fault]) for each debris graphic whose renderQueue is not above ABOVE and below BELOW."""
    faults, n, seen = [], 0, set()
    for fd in ET.parse(path).getroot().iter("FleckDef"):
        name = (fd.findtext("defName") or "").strip()
        if name not in DEBRIS:
            continue
        seen.add(name)
        graphics = list(fd.iter("li")) or ([fd.find("graphicData")] if fd.find("graphicData") is not None else [])
        if not graphics:
            faults.append("%s: no graphic read" % name)
        for g in graphics:
            n += 1
            tex = (g.findtext("texPath") or "?").strip()
            q = (g.findtext("renderQueue") or "").strip()
            if not q.isdigit() or not ABOVE < int(q) < BELOW:
                faults.append("%s %s: renderQueue %s, want one above %d (the glow) and below %d (sun shadow, fog of war "
                              "after it): at its shader's own queue the fireball is drawn over it" % (name, tex, q or "(none)",
                                                                                                    ABOVE, BELOW))
    for name in DEBRIS:
        if name not in seen:
            faults.append("%s: no such FleckDef in %s" % (name, path))
    return n, faults


def main():
    n, faults = debris_queue_faults()
    for f in faults:
        print("RED: " + f)
    print("%s: %d debris graphics, %d drawn under the fireball" % ("RED" if faults else "GREEN", n, len(faults)))
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
