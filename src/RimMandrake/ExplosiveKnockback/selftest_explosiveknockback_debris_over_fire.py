"""Offline guard (bar blast_show_fire_and_flash): in the game's frame the burst is drawn over the sun's shadows, and the
thrown dirt and stone over the burst.

The game's camera draws transparent materials in render-queue order first, and altitude only orders materials of one queue.
Shader queues read from RimWorld 1.7's resources.assets: Custom/Mote Transparent (3000), Custom/Mote glow Transparent+151,
Custom/Mote Psychic* +152, Custom/Indoor mask +160, Custom/Sun shadow +170, Custom/Fog of war +175. Two faults, each seen in
the game's own frame (the off-screen capture orders by altitude and draws no sun shadow, so it showed neither):
- The danger of the light at its shader's queue: the sun shadow of a wall (3170) is drawn over the flash, fireball and sparks
  (3151) as a flat stripe at 0.82 of their brightness. Art judge 8 of visit 2 of 0.3.0 refused blast_show_fire_and_flash on
  it (he_tile_fireball_screen.png; visit_2/evidence/art_judge_sc_blast_show_8.md).
- The danger of the debris at its shader's queue: the clods and chips (Mote, 3000) sit under the additive fireball, which
  washes them out for its whole life. Art judge 7 refused the bar on it (no thrown stones over the fireball on he_rough,
  he_soil and ied_soil; art_judge_sc_blast_show_7.md).
So each light graphic names a renderQueue above the sun shadow, each debris graphic one above every light graphic, and both
stay below fog of war, which must still cover a blast in unseen ground. The live check (proof/scene_blast_show.py, its
_screen shots, and a fresh judge) decides the bar; this test keeps the order from going back. Exit 0 green, 1 red.
"""
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
FLECKS = os.path.join(HERE, "Defs", "FleckDefs", "RM_KnockbackBlast_Flecks.xml")
LIGHT = ("RM_KnockbackBlastFlash", "RM_KnockbackBlastFireball", "RM_KnockbackBlastSpark")
DEBRIS = ("RM_KnockbackBlastDirt", "RM_KnockbackBlastStone")
SUN_SHADOW, FOG = 3170, 3175


def queues(path=FLECKS):
    """-> ({defName: [(texPath, renderQueue or None)]} of the light and debris flecks, [fault])."""
    out, faults = {}, []
    for fd in ET.parse(path).getroot().iter("FleckDef"):
        name = (fd.findtext("defName") or "").strip()
        if name not in LIGHT + DEBRIS:
            continue
        graphics = list(fd.iter("li")) or [g for g in [fd.find("graphicData")] if g is not None]
        if not graphics:
            faults.append("%s: no graphic read" % name)
        rows = out.setdefault(name, [])
        for g in graphics:
            q = (g.findtext("renderQueue") or "").strip()
            rows.append(((g.findtext("texPath") or "?").strip(), int(q) if q.isdigit() else None))
    for name in LIGHT + DEBRIS:
        if name not in out:
            faults.append("%s: no such FleckDef in %s" % (name, path))
    return out, faults


def order_faults(path=FLECKS):
    """-> (graphics read, [fault]) for each light graphic not above the sun shadow and each debris graphic not above
    every light graphic, or either kind not below fog of war."""
    got, faults = queues(path)
    light = [q for n in LIGHT for _t, q in got.get(n, [])]
    top_light = max([q for q in light if q is not None] or [SUN_SHADOW])
    for n in LIGHT:
        for tex, q in got.get(n, []):
            if q is None or not SUN_SHADOW < q < FOG:
                faults.append("%s %s: renderQueue %s, want above %d (a wall's sun shadow is drawn over the burst) and below %d "
                              "(fog of war)" % (n, tex, q if q is not None else "(none: the glow's 3151)", SUN_SHADOW, FOG))
    for n in DEBRIS:
        for tex, q in got.get(n, []):
            if q is None or not top_light < q < FOG:
                faults.append("%s %s: renderQueue %s, want above %d (the burst's light washes it out) and below %d (fog of war)"
                              % (n, tex, q if q is not None else "(none: the Mote shader's 3000)", top_light, FOG))
    return sum(len(v) for v in got.values()), faults


def main():
    n, faults = order_faults()
    for f in faults:
        print("RED: " + f)
    print("%s: %d light and debris graphics, %d out of order" % ("RED" if faults else "GREEN", n, len(faults)))
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
