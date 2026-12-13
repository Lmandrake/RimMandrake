"""Offline guard (bar blast_show_fire_and_flash): the show's light (flash, fireball, sparks) is drawn above the game's dust.

The danger: a building the blast destroys throws the game's white dust puffs (Building.DoDestroyEffects ->
FleckMaker.ThrowDustPuffThick: DustPuffThick, an alpha-blended fleck on layer MoteOverhead). With our additive glow flecks on
the same layer, the dust was drawn over the white-hot flash as flat light-grey sheets (RGB about 214) for its 1.4 s. In-game
visit 2 of 0.3.0: the art judge refused blast_show_fire_and_flash on ied_soil (an IED is a building; visit_2/evidence/
art_judge_sc_blast_show_2.md), 43% of that frame flat grey, and every shell pad 0%. A light fleck one layer up (Gas: above
MoteOverhead, below Weather and LightingOverlay) adds its light over the dust instead.

The live check proof/ied_flash_dust.py decides the bar; this test keeps the layer from going back. Exit 0 green, 1 red.
"""
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
FLECKS = os.path.join(HERE, "Defs", "FleckDefs", "RM_KnockbackBlast_Flecks.xml")
LIGHT = ("RM_KnockbackBlastFlash", "RM_KnockbackBlastFireball", "RM_KnockbackBlastSpark")
# Verse.AltitudeLayer, in order (RimWorld 1.6/1.7 Assembly-CSharp)
ORDER = ("BelowTerrain TerrainEdges Terrain TerrainScatter Floor Conduits FloorCoverings FloorEmplacement Filth Zone SmallWire "
         "LowPlant MoteLow Shadows DoorMoveable Building BuildingBelowTop BuildingOnTop Item ItemImportant LayingPawn PawnRope "
         "Projectile Pawn PawnUnused PawnState Blueprint MoteOverheadLow MoteOverhead Gas Skyfaller Weather LightingOverlay "
         "VisEffects FogOfWar Darkness WorldClipper Silhouettes MapDataOverlay MetaOverlays").split()


def flash_layer_faults(path=FLECKS):
    """-> (number of light flecks read, [defName: fault]) for each light fleck not drawn above MoteOverhead and below
    LightingOverlay (the night's darkness still falls on it, as on every vanilla fleck)."""
    faults, n = [], 0
    lo, hi = ORDER.index("MoteOverhead"), ORDER.index("LightingOverlay")
    for fd in ET.parse(path).getroot().iter("FleckDef"):
        name = (fd.findtext("defName") or "").strip()
        if name not in LIGHT:
            continue
        n += 1
        layer = (fd.findtext("altitudeLayer") or "").strip()
        if layer not in ORDER or not lo < ORDER.index(layer) < hi:
            faults.append("%s: altitudeLayer %s, want one above MoteOverhead and below LightingOverlay (the game's dust "
                          "puffs on MoteOverhead are drawn over it as flat grey)" % (name, layer or "(inherited)"))
    if n != len(LIGHT):
        faults.append("read %d of the %d light flecks %s" % (n, len(LIGHT), ", ".join(LIGHT)))
    return n, faults


def main():
    n, faults = flash_layer_faults()
    for f in faults:
        print("RED: " + f)
    print("%s: %d light flecks, %d under the game's dust" % ("RED" if faults else "GREEN", n, len(faults)))
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
