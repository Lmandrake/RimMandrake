#!/usr/bin/env python3
"""Write Defs/Fixtures/RM_IgnitionFixtures.xml: the dev-only fixtures the live scenes place (runtime_surface.md, table
"Test fixtures"). Each fixture is one RM_CompAirFixture with the kind and parameters of its row; the C# kinds are in
Source/Game/Fixtures.cs. Strengths are RM_WindLevels (ordinary 3, gust 7, hard gale 18).

    python3 src/RimMandrake/Ignition/make_fixture_defs.py [--check]
"""
import os
import sys
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "Defs", "Fixtures", "RM_IgnitionFixtures.xml")
sys.path.insert(0, os.path.join(HERE, "scenes"))
import surface as S  # noqa: E402

O, G, GALE = 3, 7, 18


def wind(*segs):
    return {"kind": "WindForcing", "segments": [dict(zip(("from", "to", "strength", "bearing", "strengthTo"), s)) for s in segs]}


def smoke(w=3, h=3, amount=0.6, material="OrdinaryFire", layer="Head", heat=1.0, **kw):
    d = {"kind": "SmokeSource", "w": w, "h": h, "amount": amount, "material": material, "layer": layer, "heat": heat}
    d.update(kw)
    return d


def rect(kind, w, h, dx=None, dz=None, **kw):
    d = {"kind": kind, "w": w, "h": h}
    if dx is not None:
        d.update(centred="false", dx=dx, dz=dz)
    d.update(kw)
    return d


def spill(**kw):
    d = {"kind": "Spill"}
    d.update(kw)
    return d


def gas(kind, g, amount):
    return {"kind": kind, "gas": g, "amount": amount, "releaseTicks": 60}


F = {
    "RM_IgnitionFixture_SprayReader": {"kind": "Reader"},
    "RM_IgnitionFixture_WindScript_Turn": wind((0, 1200, O, 30), (1200, 2000, G, 30), (2000, 2400, O, 30), (2400, 3200, 0, 30),
                                               (3200, 3600, O, 30), (3600, 5400, O, 130), (5400, 6600, G, 130),
                                               (6600, 7800, 0, 130), (7800, -1, O, 130)),
    "RM_IgnitionFixture_WindScript_Steady": wind((0, -1, O, 0)),
    "RM_IgnitionFixture_WindScript_Gale": wind((0, -1, GALE, 0)),
    "RM_IgnitionFixture_WindScript_Calm": wind((0, -1, 0, 0)),
    "RM_IgnitionFixture_WindScript_TurnNorth": wind((0, 1500, O, 0), (1500, -1, O, 90)),
    "RM_IgnitionFixture_WindScript_EdgeDay": wind((0, 1800, 0, 0), (1800, 6000, O, 0), (6000, 7800, GALE, 0), (7800, 9600, O, 0),
                                                  (9600, -1, O, 90)),
    "RM_IgnitionFixture_WindScript_Ramp": wind((0, 1800, 0, 0), (1800, 5400, 0, 0, GALE), (5400, -1, GALE, 0)),
    "RM_IgnitionFixture_PrevailingBearing": {"kind": "Prevailing", "bearing": 60},
    "RM_IgnitionFixture_TarSmoke": smoke(1, 1, 0.6, "Tar"),
    "RM_IgnitionFixture_SmokeBank": smoke(),
    "RM_IgnitionFixture_SmokeBank_Shift": smoke(shiftAt=1500, shiftCells=4),
    "RM_IgnitionFixture_SmokeBank_Overhead": smoke(layer="Overhead"),
    "RM_IgnitionFixture_SmokeField": smoke(7, 5, 1.2),
    "RM_IgnitionFixture_UnderDeckSmoke": smoke(1, 1, 0.4, layer="UnderDeck"),
    "RM_IgnitionFixture_WeatherBank": smoke(5, 1, 0.8, "Weather", heat=0.0),
    "RM_IgnitionFixture_CoolSmoke": smoke(8, 12, 1.6, heat=0.0),
    # a broad pall aloft (sc_red_sun): its rect and amounts are SkyTests' PallSide, PallLowAmount and PallHighAmount, which
    # read it through the real plume and sky kernels (selftest_ignition.py staged_pall_matches_sky_test checks the match)
    "RM_IgnitionFixture_PallScript": dict(smoke(61, 61, 0.0, "Tar", layer="Overhead"),
                                          schedule=[(0, 900, 0.0), (900, 2400, 40.0), (2400, 4800, 150.0), (4800, -1, 0.0)]),
    "RM_IgnitionFixture_SmokyWeatherHeld": {"kind": "SmokyWeather"},
    "RM_IgnitionFixture_HotBlast": {"kind": "Blast", "heat": 1.0, "radius": 4},
    "RM_IgnitionFixture_HotBlastRadiusSix": {"kind": "Blast", "heat": 1.0, "radius": 6},
    "RM_IgnitionFixture_HarmlessBlast": {"kind": "Blast", "heat": 0.0, "radius": 6},
    "RM_IgnitionFixture_BlastReplay": {"kind": "BlastReplay"},
    # sc_each_effect_once (Ignition 0.2.0): a vanilla Bomb explosion (measure_knockback.py's W: radius 3.9, damage 12 so a
    # colonist beside it lives to be read) and the camera on a cell (Explosive Knockback draws its show only in view)
    "RM_IgnitionFixture_VanillaBomb": {"kind": "VanillaBomb", "radius": 3.9, "amount": 6},   # under a brain's 10 HP
    "RM_IgnitionFixture_CameraHere": {"kind": "CameraHere"},
    "RM_IgnitionFixture_LiquidFlash": {"kind": "LiquidFlash"},
    "RM_IgnitionFixture_GasFlash": {"kind": "GasFlash", "radius": 2},
    "RM_IgnitionFixture_InertGasSpark": {"kind": "InertGasSpark", "radius": 2, "delay": 60},
    "RM_IgnitionFixture_PushConsumer": {"kind": "PushConsumer"},
    "RM_IgnitionFixture_AshFall": {"kind": "AshFall"},
    "RM_IgnitionFixture_AshPlumeWhole": {"kind": "AshPlume", "delay": 6000},
    "RM_IgnitionFixture_SandCacheWhole": rect("SandCache", 3, 3),
    "RM_IgnitionFixture_HeatSource": {"kind": "HeatSource", "heat": 1.0},
    "RM_IgnitionFixture_HotGround": rect("HeatSource", 3, 3, heat=1.0, surface="true"),
    "RM_IgnitionFixture_HeatPulse": {"kind": "HeatSource", "heat": 1.0, "delay": 2400},
    "RM_IgnitionFixture_ShadeCanopy": rect("ShadeCanopy", 5, 5),
    "RM_IgnitionFixture_RoofFiveSquare": rect("Roof", 5, 5, 0, 0),
    "RM_IgnitionFixture_RoofEightByTwelve": rect("Roof", 8, 12, 0, 2),
    "RM_IgnitionFixture_RoofLaneWhole": rect("Roof", 5, 3),
    "RM_IgnitionFixture_RoofRoomWhole": rect("Roof", 7, 7),
    "RM_IgnitionFixture_Deck_Grated": rect("Deck", 3, 3, deck="Grated"),
    "RM_IgnitionFixture_Deck_Solid": rect("Deck", 3, 3, deck="Solid"),
    "RM_IgnitionFixture_DeckSpill_Grated": rect("DeckSpill", 3, 3, deck="Grated"),
    "RM_IgnitionFixture_DeckSpill_Solid": rect("DeckSpill", 3, 3, deck="Solid"),
    "RM_IgnitionFixture_GasPuff_BlindSmoke": gas("GasRelease", "BlindSmoke", 1200),
    "RM_IgnitionFixture_GasPuff_ToxGas": gas("GasRelease", "ToxGas", 1200),
    "RM_IgnitionFixture_GasPuff_RotStink": gas("GasRelease", "RotStink", 1200),
    "RM_IgnitionFixture_GasPuff_DeadlifeDust": gas("GasRelease", "DeadlifeDust", 1200),
    "RM_IgnitionFixture_GasHold_BlindSmoke": gas("GasHold", "BlindSmoke", 60),
    "RM_IgnitionFixture_GasHold_ToxGas": gas("GasHold", "ToxGas", 60),
    "RM_IgnitionFixture_SoakCell": rect("Soak", 1, 1, 0, -2),
    "RM_IgnitionFixture_SoakTwoSquare": rect("Soak", 2, 2, 0, 1),
    "RM_IgnitionFixture_RainWhole": {"kind": "Rain", "delay": 4000},
    "RM_IgnitionFixture_AttachFire": {"kind": "AttachFire", "dx": 0, "dz": -2},
    "RM_IgnitionFixture_BurnQuery": rect("BurnQuery", 9, 9, period=250),
    "RM_IgnitionFixture_SpillFuel": spill(),
    "RM_IgnitionFixture_SpillFuelWet": spill(wet="true"),
    "RM_IgnitionFixture_SpillSubmerged": spill(submerged="true"),
    "RM_IgnitionFixture_SpillFloating": spill(floating="true"),
    "RM_IgnitionFixture_SpillInert": spill(inert="true"),
    "RM_IgnitionFixture_DeclaredIgniter": {"kind": "Igniter", "heat": 1.0, "delay": 300, "dx": 1, "dz": 0},
    "RM_IgnitionFixture_DeclaredIgniterInert": {"kind": "Igniter", "heat": 0.0, "delay": 300, "dx": 1, "dz": 0},
    "RM_IgnitionFixture_OutsideHome": rect("OutsideHome", 41, 41),
    "RM_IgnitionFixture_ForbidDoorWestTwo": rect("ForbidDoors", 1, 1, -2, 0),
    "RM_IgnitionFixture_PackItemsHere": rect("PackItems", 1, 1, 0, 0),
    "RM_IgnitionFixture_ShotPreview": {"kind": "ShotPreview", "dx": 14, "dz": -2},
    "RM_IgnitionFixture_UndeclaredIgniter": {"kind": "Igniter", "heat": 0.0, "delay": 300, "dx": 1, "dz": 0, "undeclared": "true"},
    "RM_IgnitionFixture_LightningFire": {"kind": "LightningFire"},
    "RM_IgnitionFixture_HungryColonist": rect("HungryColonist", 7, 7),
}

COMPS_EXTRA = {
    "RM_IgnitionFixture_SprayReader": '      <li Class="RimMandrake.Ignition.CompProperties_WindReader">\n'
                                      '        <tailColor>(0.55, 0.75, 0.95)</tailColor>\n      </li>\n',
    "RM_IgnitionFixture_PushConsumer": '      <li Class="RimMandrake.Ignition.CompProperties_PushConsumer" />\n',
}
# Dev-only fixtures are invisible on the map by default (drawerType None, no graphicData), so pre-staged walk fixtures
# never draw placeholder squares across the walk stations (walk_look_arrival_1.json). Only the two fixtures that Station
# 10's TEST NOW instructs the owner to spawn in Dev mode and later destroy keep the pale blue PartySpot marker.
VISIBLE_FIXTURES = frozenset({
    "RM_IgnitionFixture_AshFall",
    "RM_IgnitionFixture_WindScript_Gale",
})
KNOWN = {"kind", "segments", "bearing", "material", "layer", "amount", "heat", "schedule", "dx", "dz", "w", "h", "centred",
         "shiftAt", "shiftCells", "gas", "releaseTicks", "deck", "delay", "period", "wet", "submerged", "floating", "inert",
         "radius", "surface", "undeclared"}


def field(k, v):
    if k == "segments":
        out = "        <segments>\n"
        for s in v:
            out += "          <li>" + "".join("<%s>%s</%s>" % (a, b, a) for a, b in s.items()) + "</li>\n"
        return out + "        </segments>\n"
    if k == "schedule":
        out = "        <schedule>\n"
        for a, b, c in v:
            out += "          <li><from>%s</from><to>%s</to><amount>%s</amount></li>\n" % (a, b, c)
        return out + "        </schedule>\n"
    return "        <%s>%s</%s>\n" % (k, escape(str(v)), k)


def render():
    out = ['<?xml version="1.0" encoding="utf-8"?>',
           "<!-- GENERATED by src/RimMandrake/Ignition/make_fixture_defs.py. Dev-only test fixtures (runtime_surface.md). -->",
           "<Defs>", "",
           '  <ThingDef Name="RM_IgnitionFixtureBase" Abstract="True">',
           "    <thingClass>Building</thingClass>",
           "    <category>Building</category>",
           "    <drawerType>None</drawerType>",
           "    <altitudeLayer>FloorEmplacement</altitudeLayer>",
           "    <passability>Standable</passability>",
           "    <useHitPoints>false</useHitPoints>",
           "    <tickerType>Normal</tickerType>",
           "    <rotatable>true</rotatable>",
           "    <selectable>true</selectable>",
           "    <building>",
           "      <isEdifice>false</isEdifice>",
           "      <claimable>false</claimable>",
           "      <deconstructible>true</deconstructible>",
           "    </building>",
           "    <statBases>",
           "      <Flammability>0</Flammability>",
           "    </statBases>",
           "  </ThingDef>", ""]
    for name in sorted(S.FIXTURES):
        spec = F.get(name)
        if spec is None:
            raise SystemExit("no fixture spec for %s (add it to F)" % name)
        bad = set(spec) - KNOWN
        if bad:
            raise SystemExit("%s: unknown fields %s" % (name, sorted(bad)))
        text = " ".join(S.FIXTURES[name].split())
        out += ['  <ThingDef ParentName="RM_IgnitionFixtureBase">',
                "    <defName>%s</defName>" % name,
                "    <label>%s</label>" % escape(name.replace("RM_IgnitionFixture_", "Ignition fixture: ").replace("_", " ")),
                "    <description>Dev-only test fixture. %s</description>" % escape(text)]
        if name in VISIBLE_FIXTURES:
            out += ["    <drawerType>MapMeshAndRealTime</drawerType>",
                    "    <graphicData>",
                    "      <texPath>Things/Building/Misc/PartySpot</texPath>",
                    "      <graphicClass>Graphic_Single</graphicClass>",
                    "      <color>(0.55, 0.85, 1.0)</color>",
                    "    </graphicData>"]
        out += ["    <comps>",
                '      <li Class="RimMandrake.Ignition.CompProperties_IgnitionFixture">']
        out.append("".join(field(k, v) for k, v in spec.items()).rstrip("\n"))
        out.append("      </li>")
        if name in COMPS_EXTRA:
            out.append(COMPS_EXTRA[name].rstrip("\n"))
        out += ["    </comps>", "  </ThingDef>", ""]
    out += ["</Defs>", ""]
    return "\n".join(out)


def main():
    text = render()
    if "--check" in sys.argv:
        cur = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
        print("FIXTURE_DEFS: CURRENT" if cur == text else "FIXTURE_DEFS: STALE (run make_fixture_defs.py)")
        return 0 if cur == text else 1
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("wrote " + os.path.relpath(OUT, HERE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
