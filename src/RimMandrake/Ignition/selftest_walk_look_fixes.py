#!/usr/bin/env python3
"""selftest_walk_look_fixes.py - offline checks for the Ignition 0.2.0 walk-look faults (walk_look_arrival_1.json).

Guards four regressions seen by the fresh walk-look judge on build a3c125742b9f:
  1. Pre-staged dev-only fixtures drew RimWorld's hollow PartySpot square across all 10 walk stations.
     RM_IgnitionFixtureBase must set drawerType=None and no graphicData, while the two user-spawned
     Station 10 fixtures (RM_IgnitionFixture_AshFall, RM_IgnitionFixture_WindScript_Gale) keep PartySpot
     so the owner can locate and destroy them after the ash storm.
  2. Tar smoke colour (RM_SmokePaint.ColorOf) painted at 0.10 over dark soil read as a near-black stain
     rather than a dark-grey smoke bank. Neutral grey in [0.16, 0.25] keeps dark-grey tone while preserving
     Lum(Tar) + 0.2 < Lum(Grass) (0.47).
  3. walk_stage.json station LOOK/TEST NOW lines must match what is staged at +600 (Refuge A's closed west
     door, Station 1's active ash fall, Station 3's bush, Station 5's green grass, Station 6's lit hay,
     Station 9's delayed device mark).
Exit 0 all PASS, 1 any FAIL.
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FIXTURES_XML = os.path.join(HERE, "Defs", "Fixtures", "RM_IgnitionFixtures.xml")
SMOKE_PAINT_CS = os.path.join(HERE, "Source", "Kernel", "RM_SmokePaint.cs")
WALK_STAGE_JSON = os.path.join(REPO, "design", "concepts", "Ignition", "version", "walk_stage.json")

USER_SPAWNED_VISIBLE = frozenset({
    "RM_IgnitionFixture_AshFall",
    "RM_IgnitionFixture_WindScript_Gale",
})
WALK_STAGED_INVISIBLE = (
    "RM_IgnitionFixture_WindScript_TurnNorth",
    "RM_IgnitionFixture_OutsideHome",
    "RM_IgnitionFixture_RoofRoomWhole",
    "RM_IgnitionFixture_RoofLaneWhole",
    "RM_IgnitionFixture_RoofFiveSquare",
    "RM_IgnitionFixture_AshPlumeWhole",
    "RM_IgnitionFixture_TarSmoke",
    "RM_IgnitionFixture_WeatherBank",
    "RM_IgnitionFixture_Deck_Solid",
    "RM_IgnitionFixture_Deck_Grated",
    "RM_IgnitionFixture_UnderDeckSmoke",
    "RM_IgnitionFixture_ForbidDoorWestTwo",
    "RM_IgnitionFixture_SandCacheWhole",
    "RM_IgnitionFixture_PackItemsHere",
    "RM_IgnitionFixture_ShadeCanopy",
    "RM_IgnitionFixture_PallScript",
    "RM_IgnitionFixture_SmokyWeatherHeld",
    "RM_IgnitionFixture_BurnQuery",
    "RM_IgnitionFixture_HotBlastRadiusSix",
    "RM_IgnitionFixture_DeclaredIgniter",
    "RM_IgnitionFixture_HungryColonist",
    "RM_IgnitionFixture_LightningFire",
    "RM_IgnitionFixture_HotBlast",
)

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, ok))
    print("%-4s %-70s %s" % ("PASS" if ok else "FAIL", name, "" if ok else str(detail)[:400]))


def check_fixtures():
    root = ET.parse(FIXTURES_XML).getroot()
    base = None
    defs = {}
    for td in root.findall("ThingDef"):
        if td.get("Name") == "RM_IgnitionFixtureBase":
            base = td
        dn = td.findtext("defName")
        if dn:
            defs[dn] = td

    check("fixture_base_exists", base is not None, "RM_IgnitionFixtureBase missing")
    if base is None:
        return
    base_drawer = (base.findtext("drawerType") or "").strip()
    base_graphic = base.find("graphicData")
    check("fixture_base_draws_nothing",
          base_drawer == "None" and base_graphic is None,
          "drawerType=%r graphicData=%s" % (base_drawer, base_graphic is not None))

    bad_invisible = []
    for name in WALK_STAGED_INVISIBLE:
        td = defs.get(name)
        if td is None:
            bad_invisible.append("%s: missing" % name)
            continue
        if td.find("graphicData") is not None or (td.findtext("drawerType") or "").strip() not in ("", "None"):
            bad_invisible.append("%s: has own graphic/drawer" % name)
    check("walk_staged_fixtures_stay_invisible", not bad_invisible, bad_invisible[:5])

    bad_visible = []
    for name in sorted(USER_SPAWNED_VISIBLE):
        td = defs.get(name)
        if td is None:
            bad_visible.append("%s: missing" % name)
            continue
        tex = (td.findtext("graphicData/texPath") or "").strip()
        dt = (td.findtext("drawerType") or "").strip()
        graphic = (td.findtext("graphicData/graphicClass") or "").strip()
        color = (td.findtext("graphicData/color") or "").strip()
        if (tex != "Things/Building/Misc/PartySpot" or dt in ("", "None")
                or graphic != "Graphic_Single" or color != "(0.55, 0.85, 1.0)"):
            bad_visible.append("%s: tex=%r drawerType=%r graphicClass=%r color=%r" % (name, tex, dt, graphic, color))
    check("user_spawned_storm_fixtures_keep_partyspot", not bad_visible, bad_visible)


def check_tar_smoke_colour():
    text = open(SMOKE_PAINT_CS, encoding="utf-8").read()
    m = re.search(
        r"SmokeMaterialKind\.Tar\)\)\s*\{\s*r\s*=\s*([0-9.]+)\s*;\s*g\s*=\s*([0-9.]+)\s*;\s*b\s*=\s*([0-9.]+)\s*;",
        text,
    )
    check("tar_color_line_found", m is not None, "Tar colour line not found in RM_SmokePaint.cs")
    if not m:
        return
    r, g, b = (float(m.group(i)) for i in (1, 2, 3))
    check("tar_smoke_is_dark_grey_not_near_black",
          r == g == b and 0.16 <= r <= 0.25,
          "Tar RGB=(%.3f, %.3f, %.3f), expected neutral grey in [0.16, 0.25]" % (r, g, b))
    mg = re.search(
        r"SmokeMaterialKind\.Grass\)\)\s*\{\s*r\s*=\s*([0-9.]+)\s*;\s*g\s*=\s*([0-9.]+)\s*;\s*b\s*=\s*([0-9.]+)\s*;",
        text,
    )
    grass = float(mg.group(1)) if mg else 0.0
    check("tar_stays_darker_than_grass_by_0_20", r + 0.2 < grass, "tar=%.3f grass=%.3f" % (r, grass))


def check_walk_stage_prose():
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    import walk_stage as W  # noqa: E402
    cfg = W.load_config("Ignition")
    by_name = {s["name"]: s for s in cfg["stations"]}
    check("walk_stage_has_ten_stations", len(by_name) == 10, sorted(by_name))

    s1 = by_name["Whole fire"]
    s1_low = s1["look"].lower()
    check("station1_whole_fire_no_open_entry_claim",
          "open entry" not in s1_low and "open entry" not in s1["test_now"].lower(),
          s1["look"])
    check("station1_whole_fire_names_ash_fall_and_no_marked_stack",
          "marked steel stack" not in s1_low and "ash fall at (148, 15) drift east" in s1_low,
          s1["look"])

    s3 = by_name["Ash"]["look"].lower()
    check("station3_ash_names_bush_and_no_marked_stacks",
          "bush" in s3 and "marked stacks" not in s3,
          s3)

    s5 = by_name["Incoming fire"]["look"].lower()
    check("station5_incoming_fire_no_dry_grass_mismatch",
          "dry grass" not in s5 and "grass" in s5,
          s5)

    s6 = by_name["Blast"]["look"].lower()
    check("station6_blast_mentions_lit_hay",
          "hay" in s6 and ("lit" in s6 or "burning" in s6),
          s6)

    s9 = by_name["Fire-start marks"]["look"].lower()
    check("station9_fire_start_marks_notes_delayed_device_mark",
          "device" in s9 and ("later" in s9 or "press play" in s9 or "shortly after" in s9),
          s9)


def main():
    check_fixtures()
    check_tar_smoke_colour()
    check_walk_stage_prose()
    bad = [n for n, ok in RESULTS if not ok]
    print("selftest_walk_look_fixes: %s (%d of %d)" % ("FAIL" if bad else "PASS", len(RESULTS) - len(bad), len(RESULTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
