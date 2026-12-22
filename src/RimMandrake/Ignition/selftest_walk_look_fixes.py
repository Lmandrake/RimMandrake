#!/usr/bin/env python3
"""selftest_walk_look_fixes.py - offline checks for the Ignition 0.2.0 walk-look faults (walk_look_arrival_1.json).

Guards four regressions seen by the fresh walk-look judge on build a3c125742b9f:
  1. Pre-staged dev-only fixtures drew RimWorld's hollow PartySpot square across all 10 walk stations.
     RM_IgnitionFixtureBase must set drawerType=None and no graphicData, while the two user-spawned
     Station 10 fixtures (RM_IgnitionFixture_AshFall, RM_IgnitionFixture_WindScript_Gale) keep PartySpot
     so the owner can locate and destroy them after the ash storm.
  2. Tar smoke colour (RM_SmokePaint.ColorOf) painted at 0.10 over dark soil read as a near-black stain
     rather than a dark-grey smoke bank. The owner's order of 2026-12-22 ("thick black smoke") replaced that grey:
     neutral in [0.10, 0.16], and still Lum(Tar) + 0.2 < Lum(Grass) (0.47).
  3. walk_stage.json station LOOK/TEST NOW lines must match what is staged at +600 (Refuge A's closed west
     door, Station 1's active ash fall, Station 3's bush, Station 5's green grass, Station 6's lit hay,
     Station 9's delayed device mark).
Exit 0 all PASS, 1 any FAIL.
"""
import colorsys
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FIXTURES_XML = os.path.join(HERE, "Defs", "Fixtures", "RM_IgnitionFixtures.xml")
SOOT_COLOR_XML = os.path.join(HERE, "Defs", "ColorDefs", "RM_Ignition_Soot.xml")
SMOKE_PAINT_CS = os.path.join(HERE, "Source", "Kernel", "RM_SmokePaint.cs")
SMOKE_PAINT_GAME_CS = os.path.join(HERE, "Source", "Game", "SmokePaint.cs")
AIR_GAME_CS = os.path.join(HERE, "Source", "Game", "Air.cs")
ASH_COVER_LOOK_CS = os.path.join(HERE, "Source", "Kernel", "RM_AshCoverLook.cs")
SOOT_KERNEL_CS = os.path.join(HERE, "Source", "Kernel", "RM_SootKernel.cs")
SOOT_GAME_CS = os.path.join(HERE, "Source", "Game", "Soot.cs")
COMPS_GAME_CS = os.path.join(HERE, "Source", "Game", "Comps.cs")
MAKE_MARK_PY = os.path.join(HERE, "make_fire_start_mark_texture.py")
WALK_STAGE_JSON = os.path.join(REPO, "design", "concepts", "Ignition", "version", "walk_stage.json")
BLAST_GAME_CS = os.path.join(HERE, "Source", "Game", "Blast.cs")
FIRE_GAME_CS = os.path.join(HERE, "Source", "Game", "Fire.cs")
FIRE_MARK_GAME_CS = os.path.join(HERE, "Source", "Game", "FireStartMark.cs")
PATCHES_GAME_CS = os.path.join(HERE, "Source", "Game", "Patches.cs")
HEAT_ASH_SKY_CS = os.path.join(HERE, "Source", "Game", "HeatAshSky.cs")
WK_WHOLE_FIRE_PY = os.path.join(HERE, "northstar", "wk_whole_fire.py")
WK_FOAM_PATH_PY = os.path.join(HERE, "northstar", "wk_foam_path.py")
WK_ASH_LANE_PY = os.path.join(HERE, "northstar", "wk_ash_lane.py")
MARK_XML = os.path.join(HERE, "Defs", "ThingDefs", "RM_Ignition_FireStartMark.xml")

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
    # The owner's order of 2026-12-22 (oil and tar "thick black smoke", chemfuel "black smoke") replaced the grey tar.
    check("tar_smoke_is_neutral_black",
          r == g == b and 0.10 <= r <= 0.16,
          "Tar RGB=(%.3f, %.3f, %.3f), expected neutral in [0.10, 0.16]" % (r, g, b))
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
          "marked steel stack" not in s1_low and "(148, 15)" in s1_low and "(149, 15)" in s1_low,
          s1["look"])
    check("station1_whole_fire_names_granite_tile_break_far_grass_mark_and_embers",
          "granite tile firebreak" in s1_low
          and "134..136" in s1_low
          and "fire-start mark" in s1_low
          and "ember" in s1_low,
          s1["look"])
    check("station1_whole_fire_names_upwind_lighter",
          "lighter" in s1_low and "(114, 12)" in s1_low,
          s1["look"])

    s8 = by_name["Foam path"]["look"].lower()
    check("station8_foam_path_notes_sprayer_equipped_drawn_when_drafted",
          "firefoam sprayer" in s8 and "drafted" in s8,
          s8)

    s2 = by_name["Plumes"]["look"].lower()
    check("station2_plumes_names_lit_grass_fire_start_mark",
          "fire-start mark" in s2,
          s2)
    check("station1_and_2_describe_ground_scorch_mark_and_unseen_tar_emitter",
          ("scorch" in s1_low or "coal" in s1_low) and ("scorch" in s2 or "coal" in s2)
          and ("unseen" in s2 or "invisible" in s2),
          (s1_low, s2))

    s3 = by_name["Ash"]["look"].lower()
    check("station3_ash_names_bush_and_no_marked_stacks",
          "bush" in s3 and "marked stacks" not in s3,
          s3)
    check("station3_ash_names_active_eastward_ash_dusting_north_of_roof",
          "(71, 13)" in s3 and ("dust" in s3 or "speckl" in s3) and "north" in s3 and "roofed" in s3,
          s3)
    check("station3_ash_names_exact_visible_dusting_span",
          "72..76" in s3 and "13..14" in s3 and "bare soil" in s3,
          s3)

    s5 = by_name["Incoming fire"]["look"].lower()
    check("station5_incoming_fire_no_dry_grass_mismatch",
          "dry grass" not in s5 and "grass" in s5,
          s5)

    s6 = by_name["Blast"]["look"].lower()
    check("station6_blast_mentions_lit_hay",
          "hay" in s6 and ("lit" in s6 or "burning" in s6),
          s6)
    check("station6_blast_names_paved_tile_and_lingering_smoke",
          "paved" in s6 and "gone when the save loads" not in s6 and "lingering" in s6,
          s6)
    s6_test = by_name["Blast"]["test_now"].lower()
    check("station6_blast_names_4x4_floor_and_granite_room_north_wall_char",
          "4 x 4" in s6 and "4 x 4" in s6_test and "north wall" in s6 and "north wall" in s6_test,
          (s6, s6_test))

    s9 = by_name["Fire-start marks"]["look"].lower()
    s9_test = by_name["Fire-start marks"]["test_now"].lower()
    check("station9_fire_start_marks_notes_delayed_device_mark",
          "device" in s9 and ("later" in s9 or "press play" in s9 or "shortly after" in s9),
          s9)
    check("station9_fire_start_marks_notes_radial_blast_scorch",
          ("radial" in s9 or "blast center" in s9 or "blast centre" in s9)
          and ("radial" in s9_test or "scorch" in s9_test or "blast center" in s9_test or "blast centre" in s9_test),
          (s9, s9_test))
    check("station9_fire_start_marks_notes_blast_smoke_over_middle_patch",
          "blast smoke" in s9,
          s9)
    check("station9_fire_start_marks_no_standing_grass_over_mark_apology",
          "standing grass draws over ground marks" not in s9,
          s9)


def check_tar_billow_contrast():
    ktxt = open(SMOKE_PAINT_CS, encoding="utf-8").read()
    gtxt = open(SMOKE_PAINT_GAME_CS, encoding="utf-8").read()
    check("smoke_paint_kernel_defines_flow_sheet_color",
          "void FlowSheetColor(" in ktxt,
          "RM_SmokePaint.FlowSheetColor missing")
    m_shift = re.search(r"tar\s*\?\s*([0-9.]+)\s*:.*-\(tar\s*\?\s*([0-9.]+)", ktxt)
    crest = float(m_shift.group(1)) if m_shift else 0.0
    crevice = float(m_shift.group(2)) if m_shift else 0.0
    # The same order (2026-12-22) replaced the pale crests: a small lift keeps the billows without greying the black smoke.
    check("tar_flow_sheet_color_keeps_black_billows",
          0.05 <= crest <= 0.15 and 0.05 <= crevice <= 0.12,
          "tar FlowSheetColor crest=+%.3f crevice=-%.3f, expected crest in [0.05, 0.15] crevice in [0.05, 0.12]" % (crest, crevice))
    check("smoke_paint_game_uses_flow_sheet_color",
          "RM_SmokePaint.FlowSheetColor(" in gtxt,
          "SmokePaint.cs AddSheet does not call RM_SmokePaint.FlowSheetColor")
    mnb = re.search(r"NightBrightness\s*=\s*([0-9.]+)", ktxt)
    nb = float(mnb.group(1)) if mnb else 0.0
    check("smoke_paint_night_brightness_keeps_dawn_plumes_visible",
          nb >= 0.55,
          "RM_SmokePaint.NightBrightness=%.3f, expected >= 0.55 so dawn/night campfire & tar smoke stay readable" % nb)
    check("smoke_paint_draws_crevice_sheet_before_crest_sheet",
          re.search(r"for\s*\(\s*int\s+j\s*=\s*1\s*;\s*j\s*>=\s*0\s*;\s*j--\s*\)", gtxt) is not None,
          "SmokePaint.cs Regenerate must draw sheet 1 (crevice) before sheet 0 (billow crest) so crests sit on top")


def check_pawn_soot_head_and_animal():
    ktxt = open(SOOT_KERNEL_CS, encoding="utf-8").read()
    gtxt = open(SOOT_GAME_CS, encoding="utf-8").read()
    mt = re.search(r"Tint\s*=\s*\{\s*([0-9.]+)\s*,\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\}", ktxt)
    tint = tuple(float(mt.group(i)) for i in (1, 2, 3)) if mt else (0.0, 0.0, 0.0)
    check("pawn_soot_tint_is_charcoal_not_pitch_black",
          tint[0] == tint[1] == tint[2] and 0.09 <= tint[0] <= 0.15,
          "Tint=%r, expected neutral charcoal in [0.09, 0.15]" % (tint,))
    mh = re.search(r"HeadTintAlpha\s*=\s*([0-9.]+)", ktxt)
    ma = re.search(r"AnimalTintAlpha\s*=\s*([0-9.]+)", ktxt)
    check("pawn_soot_defines_gentler_head_and_animal_tint",
          mh is not None and float(mh.group(1)) <= 0.50
          and ma is not None and float(ma.group(1)) <= 0.55
          and "HeadTint" in ktxt and "AnimalTint" in ktxt,
          "HeadTintAlpha=%s AnimalTintAlpha=%s" % (mh and mh.group(1), ma and ma.group(1)))
    ms = re.search(r"SmudgeDust\s*=\s*([0-9.]+)", ktxt)
    check("pawn_soot_dust_allows_visible_streak_contrast",
          ms is not None and float(ms.group(1)) <= 0.68,
          "SmudgeDust=%s, expected <= 0.68" % (ms and ms.group(1)))
    check("pawn_soot_drawer_applies_head_and_animal_tints",
          "HeadTint" in gtxt and "AnimalTint" in gtxt and "HeadGraphic == null" in gtxt,
          "RM_PawnSootDrawer.WriteCache must distinguish head and animal overlays")
    mtiles = re.search(r"TextureTiles\s*=\s*([0-9.]+)f", gtxt)
    check("pawn_soot_drawer_tiles_streaks_and_modulates_dust_vs_streaks",
          mtiles is not None and float(mtiles.group(1)) >= 2.0
          and "AnimalSmudgeTex" in gtxt
          and "new Color32(255, 255, 255," not in gtxt,
          "TextureTiles=%s AnimalSmudgeTex=%s" % (mtiles and mtiles.group(1), "AnimalSmudgeTex" in gtxt))
    check("pawn_soot_smudge_uses_diagonal_not_flat_horizontal_bars",
          "Lattice(u, v + u," in ktxt or "Lattice(u + 2 * v" in ktxt,
          "SmudgeAlpha still uses horizontal Lattice(u + v, v, 2, 6, ...)")


def check_soot_wall_paint_colors():
    root = ET.parse(SOOT_COLOR_XML).getroot()
    colors = {}
    for cd in root.findall("ColorDef"):
        dn = (cd.findtext("defName") or "").strip()
        col = (cd.findtext("color") or "").strip().strip("()")
        if dn and col:
            colors[dn] = tuple(int(p.strip()) for p in col.split(",")[:3])
    sm = colors.get("RM_IgnitionSoot_Smudged")
    ch = colors.get("RM_IgnitionSoot_Charred")
    check("soot_smudged_wall_color_is_darker_warm_charcoal_not_green_grey",
          sm is not None and ch is not None
          and ch[0] < sm[0] <= 82 and ch[1] < sm[1] <= 75 and ch[2] < sm[2] <= 72
          and (sm[0] - sm[1]) >= 5 and sm[1] >= sm[2],
          "Smudged=%r Charred=%r (want darker warm charcoal between charred and granite)" % (sm, ch))
    check("soot_charred_vs_smudged_has_visible_fade_contrast",
          sm is not None and ch is not None
          and (sm[0] - ch[0]) >= 38 and (sm[0] / float(max(1, ch[0]))) >= 1.9,
          "Smudged=%r Charred=%r (need Smudged-Charred >= 38 and ratio >= 1.9x so near-dark vs far-smudge reads clearly)" % (sm, ch))
    btxt = open(BLAST_GAME_CS, encoding="utf-8").read()
    check("blast_skips_ash_filth_on_sooted_built_floors",
          "FloorTakesSoot" in btxt,
          "Blast.cs still spawns Filth_Ash blotches over built concrete floors that already take floor soot")
    check("blast_skips_ash_filth_adjacent_to_sooted_built_floors",
          "NearSootedFloor(" in btxt,
          "Blast.cs must skip drawSize=3 Filth_Ash on cells adjacent to sooted built floors so clumps never bleed onto charred tiles")
    m_nsf = re.search(r"bool NearSootedFloor\(IntVec3 c\)\s*\{(.*?)\n        \}", btxt, re.S)
    nsf_body = m_nsf.group(1) if m_nsf else ""
    check("blast_skips_ash_filth_within_two_cells_of_sooted_built_floors",
          re.search(r"dz\s*=\s*-2\s*;\s*dz\s*<=\s*2", nsf_body) is not None
          and re.search(r"dx\s*=\s*-2\s*;\s*dx\s*<=\s*2", nsf_body) is not None,
          "Blast.cs NearSootedFloor must span [-2..2] so Graphic_Cluster Filth_Ash (drawSize 3 + scatter) never bleeds pale spots onto charred concrete")


def check_campfire_and_ash_cover():
    atxt = open(AIR_GAME_CS, encoding="utf-8").read()
    mc = re.search(r"CampfireSmokePerStep\s*=\s*([0-9.]+)", atxt)
    check("campfire_smoke_per_step_paints_continuous_near_plume",
          mc is not None and float(mc.group(1)) >= 0.90,
          "CampfireSmokePerStep=%s, expected >= 0.90 so the dawn campfire plume shows clearly over firelit soil" % (mc and mc.group(1)))
    ctxt = open(ASH_COVER_LOOK_CS, encoding="utf-8").read()
    check("ash_cover_texture_has_visible_granular_contrast",
          "void SubQuadUV(" in ctxt and "cinder" in ctxt and "fleck" in ctxt,
          "RM_AshCoverLook.cs missing SubQuadUV or powdery cinder/fleck relief")


def check_ember_look_compact():
    # The walk-look fixes that stay with the Ember look he approved (RM_EmberShow; his words 11:00 AM PST 2026-12-15): a
    # compact spark, never a blob, and a fresh ember leaving its flame's top, not pasted over the flame. The pictures are
    # made in code (Comps.cs MakeDot, MakeStreak) with a clamped edge, so bilinear sampling never wraps a bright border.
    stxt = open(os.path.join(HERE, "Source", "Kernel", "RM_EmberShow.cs"), encoding="utf-8").read()
    cpp = re.search(r"CellsPerPixel\s*=\s*([0-9.]+);", stxt)
    body = re.search(r"BodySigma\s*=\s*([0-9.]+)\s*\*\s*CellsPerPixel", stxt)
    # the body is a gaussian picture: its visible width is its width at half opacity, 2.355 sigma, at the largest size
    # factor 1.25 (the old picture filled its quad, so the old check read the quad)
    biggest = cpp and body and float(cpp.group(1)) * float(body.group(1)) * 2.355 * 1.25
    check("ember_draw_compact_sparks",
          biggest is not None and biggest <= 0.28,
          "largest ember body %s cells at half opacity (want <= 0.28: a compact spark, never a blob)" % biggest)
    top = re.search(r"FlameTop\s*=\s*([0-9.]+);", stxt)
    hts = re.search(r"HeightToScreen\s*=\s*([0-9.]+);", stxt)
    check("ember_draw_starts_above_its_flame",
          top is not None and hts is not None and float(top.group(1)) * float(hts.group(1)) >= 0.25,
          "FlameTop=%s HeightToScreen=%s (want a fresh ember leaving the flame top, >= 0.25 cells above its centre)"
          % (top and top.group(1), hts and hts.group(1)))
    ctxt = open(COMPS_GAME_CS, encoding="utf-8").read()
    for factory in ("MakeDot", "MakeStreak"):
        method = re.search(r"static\s+Texture2D\s+" + factory + r"\([^)]*\)\s*\{(.*?)\n        \}", ctxt, re.S)
        body_text = method.group(1) if method else ""
        clamped = re.search(r"var\s+tex\s*=\s*new\s+Texture2D\([^;]*\)\s*\{"
                            r"[^}]*\bwrapMode\s*=\s*TextureWrapMode\.Clamp\b", body_text)
        check("ember_draw_sets_texture_wrap_clamp_" + factory,
              clamped is not None and "return tex;" in body_text,
              "Comps.cs " + factory + " must clamp its returned ember texture")


def check_fire_start_mark_organic():
    from PIL import Image
    mtxt = open(MAKE_MARK_PY, encoding="utf-8").read()
    check("fire_start_mark_not_hard_vector_ui_rings",
          "d.ellipse(" not in mtxt and "d.polygon(" not in mtxt,
          "make_fire_start_mark_texture.py still draws hard vector ellipse/polygon badge")
    with tempfile.TemporaryDirectory(prefix="ign_mark_check_") as td:
        out = os.path.join(td, "RM_FireStartMark.png")
        rc = subprocess.call([sys.executable, MAKE_MARK_PY, out])
        check("fire_start_mark_generator_runs", rc == 0 and os.path.isfile(out), "rc=%d" % rc)
        if os.path.isfile(out):
            im = Image.open(out).convert("RGBA")
            w, h = im.size
            px = im.load()
            border_a = max(
                [px[x, y][3] for x in range(w) for y in (0, 1, h - 2, h - 1)]
                + [px[x, y][3] for y in range(h) for x in (0, 1, w - 2, w - 1)]
            )
            ember = 0
            for y in range(h):
                for x in range(w):
                    r, g, b, a = px[x, y]
                    if a / 255.0 < 0.5:
                        continue
                    hue, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
                    if hue <= 1 / 6 and s >= 0.5 and v >= 0.6:
                        ember += 1
            share = ember / float(w * h)
            cx, cy = (w - 1) / 2.0, (h - 1) / 2.0
            core_ember = 0
            core_total = 0
            for y in range(h):
                for x in range(w):
                    if ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 <= 0.25 * (w / 2.0):
                        core_total += 1
                        r, g, b, a = px[x, y]
                        if a / 255.0 >= 0.5:
                            hue, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
                            if hue <= 1 / 6 and s >= 0.5 and v >= 0.6:
                                core_ember += 1
            core_share = core_ember / float(max(1, core_total))
            check("fire_start_mark_has_clean_border_and_hollow_ember_ring",
                  border_a == 0 and 0.155 <= share <= 0.24 and core_share <= 0.12,
                  "border_alpha=%d ember_share=%.3f core_ember_share=%.3f (want organic coal bed 0.155..0.24, hollow core <=0.12)"
                  % (border_a, share, core_share))
            ember_rgb = [(px[x, y][0], px[x, y][1], px[x, y][2])
                         for y in range(h) for x in range(w)
                         if px[x, y][3] / 255.0 >= 0.5
                         and colorsys.rgb_to_hsv(px[x, y][0] / 255.0, px[x, y][1] / 255.0, px[x, y][2] / 255.0)[1] >= 0.5
                         and colorsys.rgb_to_hsv(px[x, y][0] / 255.0, px[x, y][1] / 255.0, px[x, y][2] / 255.0)[2] >= 0.6]
            max_r = max((p[0] for p in ember_rgb), default=255)
            mean_g = sum(p[1] for p in ember_rgb) / float(max(1, len(ember_rgb)))
            ember_sats = [colorsys.rgb_to_hsv(p[0] / 255.0, p[1] / 255.0, p[2] / 255.0)[1] for p in ember_rgb]
            mean_s = sum(ember_sats) / float(max(1, len(ember_sats)))
            check("fire_start_mark_uses_muted_smoky_ember_coals_not_cherry_red_reticle",
                  bool(ember_rgb) and max_r <= 170 and 42.0 <= mean_g <= 95.0 and mean_s <= 0.72,
                  "ember max_r=%d mean_g=%.1f mean_s=%.3f (want muted smoky ember-coal tone max_r<=170, 42<=mean_g<=95, mean_s<=0.72, never 96%% cherry-red paint or bright orange starburst)"
                  % (max_r, mean_g, mean_s))
            core35_ember = sum(
                1 for y in range(h) for x in range(w)
                if ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 <= 0.35 * (w / 2.0)
                and px[x, y][3] / 255.0 >= 0.5
                and colorsys.rgb_to_hsv(px[x, y][0] / 255.0, px[x, y][1] / 255.0, px[x, y][2] / 255.0)[1] >= 0.5
                and colorsys.rgb_to_hsv(px[x, y][0] / 255.0, px[x, y][1] / 255.0, px[x, y][2] / 255.0)[2] >= 0.6
            )
            center_px = [px[x, y] for y in range(h) for x in range(w)
                         if ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 <= 0.25 * (w / 2.0)]
            center_mean_a = sum(p[3] / 255.0 for p in center_px) / float(max(1, len(center_px)))
            center_mean_r = sum(p[0] for p in center_px) / float(max(1, len(center_px)))
            check("fire_start_mark_has_hollow_dark_charred_core_r35",
                  core35_ember == 0 and center_mean_a >= 0.60 and center_mean_r <= 35.0,
                  "core35_ember=%d center_mean_a=%.3f center_mean_r=%.1f (want 0 ember px in r<=0.35 and dark charred pit >=0.60 alpha, mean_r<=35)"
                  % (core35_ember, center_mean_a, center_mean_r))
            outer_px = [px[x, y] for y in range(h) for x in range(w)
                        if 0.84 * (w / 2.0) <= ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 <= 0.94 * (w / 2.0)]
            outer_mean_a = sum(p[3] / 255.0 for p in outer_px) / float(max(1, len(outer_px)))
            outer_ember = sum(
                1 for r, g, b, a in outer_px
                if a / 255.0 >= 0.5
                and colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)[1] >= 0.5
                and colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)[2] >= 0.6
            )
            outer_ember_share = outer_ember / float(max(1, len(outer_px)))
            outer_opaque_r = [p[0] for p in outer_px if p[3] >= 64]
            outer_mean_r = sum(outer_opaque_r) / float(max(1, len(outer_opaque_r)))
            check("fire_start_mark_has_dark_charred_outer_scorch_ring_without_red_spikes",
                  outer_mean_a >= 0.45 and outer_mean_r <= 45.0 and outer_ember_share <= 0.02,
                  "outer_ring mean_a=%.3f mean_r=%.1f ember_share=%.3f (want dark scorched ground ring >=0.45 alpha, mean_r<=45, <=2%% red outside coals)"
                  % (outer_mean_a, outer_mean_r, outer_ember_share))
            ann_px = [px[x, y] for y in range(h) for x in range(w)
                      if 0.28 * (w / 2.0) <= ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 <= 0.64 * (w / 2.0)]
            ann_dark_share = sum(1 for p in ann_px if p[0] <= 65) / float(max(1, len(ann_px)))
            ember_alpha = [px[x, y][3] for y in range(h) for x in range(w)
                           if px[x, y][3] / 255.0 >= 0.5
                           and colorsys.rgb_to_hsv(px[x, y][0] / 255.0, px[x, y][1] / 255.0, px[x, y][2] / 255.0)[1] >= 0.5
                           and colorsys.rgb_to_hsv(px[x, y][0] / 255.0, px[x, y][1] / 255.0, px[x, y][2] / 255.0)[2] >= 0.6]
            mean_ember_a = sum(ember_alpha) / float(max(1, len(ember_alpha)))
            check("fire_start_mark_coals_fractured_and_translucent",
                  ann_dark_share >= 0.48 and mean_ember_a <= 150.0,
                  "ann_dark_share=%.3f mean_ember_a=%.1f (want >=48%% dark charcoal fissures in coal ring and low-alpha smoldering coals <=150, not a solid red badge)"
                  % (ann_dark_share, mean_ember_a))
            # Check around 16 angular sectors (22.5 deg each) in the visible coal ring r=0.38..0.74:
            # discrete coal chunks separated by charcoal gaps must leave >= 5 dark sectors (<22% ember),
            # never a continuous unbroken red ring around the flame (Run 12 Stations 1 & 2).
            import math
            sector_ember = [0] * 16
            sector_total = [0] * 16
            for y in range(h):
                for x in range(w):
                    dx = (x - cx) / (w / 2.0)
                    dy = (y - cy) / (h / 2.0)
                    rr = math.hypot(dx, dy)
                    if 0.38 <= rr <= 0.74:
                        ang = math.atan2(dy, dx)
                        sec = int(((ang + math.pi) / (2.0 * math.pi)) * 16) % 16
                        sector_total[sec] += 1
                        r, g, b, a = px[x, y]
                        if a / 255.0 >= 0.5:
                            _hh, ss, vv = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
                            if ss >= 0.5 and vv >= 0.6:
                                sector_ember[sec] += 1
            dark_sectors = sum(
                1 for e, tot in zip(sector_ember, sector_total)
                if tot > 0 and (e / float(tot)) < 0.22
            )
            check("fire_start_mark_ring_broken_into_discrete_coals_around_circumference",
                  dark_sectors >= 5,
                  "dark_sectors=%d/16 (want >=5 sectors with <22%% ember so coals read as broken dark chunks, not a solid red disc)"
                  % dark_sectors)
    mark_root = ET.parse(MARK_XML).getroot()
    shader = (mark_root.findtext("ThingDef/graphicData/shaderType") or "").strip()
    check("fire_start_mark_uses_transparent_shader_for_soft_scorch_edges",
          shader == "Transparent",
          "RM_FireStartMark shaderType=%r (want 'Transparent'; default Cutout clips alpha at 0.5 into a hard-rimmed badge)" % (shader,))
    ds = (mark_root.findtext("ThingDef/graphicData/drawSize") or "").strip().strip("()")
    dims = [float(p.strip()) for p in ds.split(",")[:2]] if ds else [1.0, 1.0]
    check("fire_start_mark_drawsize_frames_scorch_ring_within_one_cell",
          0.88 <= min(dims) and max(dims) <= 0.98,
          "RM_FireStartMark drawSize=%r (want 0.88..0.98 so the dark ground scorch ring extends past the flame base without exceeding one cell)" % (dims,))


def check_shut_room_haze_isolation():
    gtxt = open(SMOKE_PAINT_GAME_CS, encoding="utf-8").read()
    check("smoke_paint_skips_blocking_cells_and_overhead_inside_rooms",
          "BlocksAirAt(" in gtxt and "SpaceIdAt(" in gtxt,
          "SmokePaint.cs must skip air-blocking cells (closed doors/walls) and roof-overhead puffs inside closed rooms")


def check_run11_walk_look_fixes():
    ftxt = open(FIRE_GAME_CS, encoding="utf-8").read()
    m_alf = re.search(r"private\s+void\s+AfterLoadFire\(\)\s*\{(.*?)\n        \}", ftxt, re.S)
    alf_body = m_alf.group(1) if m_alf else ""
    check("ember_after_load_restores_flights_and_warm_starts_fires",
          "S.EmbersOn" in alf_body and "ShowNewFlights(" in alf_body and "WarmStart(" in alf_body and "lastFireWind" in alf_body,
          "Fire.cs AfterLoadFire() must restore saved flights and warm-start active fires using saved lastFireWind when S.EmbersOn")

    mtxt = open(FIRE_MARK_GAME_CS, encoding="utf-8").read()
    ptxt = open(PATCHES_GAME_CS, encoding="utf-8").read()
    check("fire_start_mark_hides_standing_fuel_plant_until_regrown",
          "FireStartMarkHidesPlantAt(" in ptxt
          and "bool FireStartMarkHidesPlantAt(Plant" in mtxt
          and "IsTree" in mtxt
          and "FuelRegrown(" in mtxt,
          "Patches.cs Plant.Print and FireStartMark.cs must hide standing non-tree fuel plants under an active fire-start mark until post-burn regrowth")

    wtxt = open(WK_WHOLE_FIRE_PY, encoding="utf-8").read()
    check("station1_lighter_waits_only_once_on_lighter_rest",
          "rd.pos(" in wtxt and "LIGHTER_REST" in wtxt,
          "wk_whole_fire.py must verify lighter has reached LIGHTER_REST via rd.pos before issuing Wait")


def check_run12_walk_look_fixes():
    # Defect 1 (St1/3/10 ash seam): FlushAshCover must dirty adjacent sections too, and ShapeBoundary must stay
    # linear between covered cells (only concave when fading into bare ground lo == 0).
    htxt = open(HEAT_ASH_SKY_CS, encoding="utf-8").read()
    m_flush = re.search(r"private\s+void\s+FlushAshCover\(\)\s*\{(.*?)\n        \}", htxt, re.S)
    flush_body = m_flush.group(1) if m_flush else ""
    check("ash_cover_flush_marks_adjacent_sections_dirty",
          "MapMeshDirty(c, f, true, true)" in flush_body,
          "HeatAshSky.cs FlushAshCover must pass regenAdjacentSections=true so section-border ash never clips")

    atxt = open(ASH_COVER_LOOK_CS, encoding="utf-8").read()
    m_sb = re.search(r"private\s+static\s+double\s+ShapeBoundary\([^)]*\)\s*\{(.*?)\n        \}", atxt, re.S)
    sb_body = m_sb.group(1) if m_sb else ""
    check("ash_cover_shape_boundary_linear_between_covered_cells",
          "if (lo > 0" in sb_body or "lo > 0.0" in sb_body,
          "RM_AshCoverLook.ShapeBoundary must stay linear between covered cells (lo > 0) and only curve into bare ground")

    # Defect 4 (St9/1/2/6 blast smoke vertical cutoff): SectionLayer_RMSmoke must draw a soft radially feathered
    # procedural cloud (RM_SmokePaint.CloudAlpha, Clamp) instead of axis-aligned hard-edged GasCloudThickA.
    stxt = open(SMOKE_PAINT_GAME_CS, encoding="utf-8").read()
    sktxt = open(SMOKE_PAINT_CS, encoding="utf-8").read()
    check("smoke_paint_uses_soft_radial_procedural_cloud_not_hard_gascloudthicka",
          "CloudAlpha(" in sktxt and "RM_SmokePaint.CloudAlpha()" in stxt
          and "GasCloudThickA" not in stxt and "TextureWrapMode.Clamp" in stxt,
          "SmokePaint.cs must build its cloud texture from RM_SmokePaint.CloudAlpha() with Clamp wrap (no hard-edged GasCloudThickA)")

    # Defect 7 (St6 Blast Richards' soot over Apparel_Parka): RM_PawnSootDrawer must union BodyGraphic with worn
    # body apparel masks via ApparelGraphicRecordGetter so wider outer clothes (Parka/Duster/Jacket) are sooted whole.
    soot_txt = open(SOOT_GAME_CS, encoding="utf-8").read()
    check("pawn_soot_drawer_unions_worn_body_apparel_masks",
          "TryGetGraphicApparel(" in soot_txt and "ApparelLayerDefOf.Overhead" in soot_txt
          and "RenderTexture.GetTemporary(" in soot_txt,
          "Soot.cs RM_PawnSootDrawer must union BodyGraphic with worn torso apparel graphics (Parka/Duster/Jacket)")


def check_run13_walk_look_fixes():
    # Run 13 Station 2 Plumes: campfire trickle at 8.5/s packed ~11 embers into a tiny cluster with bright 0.1s streaks
    # having a 0.15 tail floor, forming a star-map web. Keep campfire trickle moderate and MakeStreak tapered to 0 at tail.
    ftxt = open(FIRE_GAME_CS, encoding="utf-8").read()
    mh = re.search(r"HearthTricklePerSecond\s*=\s*([0-9.]+)", ftxt)
    ht = float(mh.group(1)) if mh else 99.0
    check("campfire_ember_trickle_avoids_dense_star_map_cluster",
          2.0 <= ht <= 4.5,
          "Fire.cs HearthTricklePerSecond=%.2f (want 2.0..4.5 so single campfire throws spaced drifting sparks, not an 11-spark cluster)" % ht)

    ctxt = open(COMPS_GAME_CS, encoding="utf-8").read()
    ms = re.search(r"static\s+Texture2D\s+MakeStreak\([^)]*\)\s*\{(.*?)\n        \}", ctxt, re.S)
    ms_body = ms.group(1) if ms else ""
    check("ember_streak_texture_tapers_smoothly_to_zero_at_tail",
          bool(ms_body) and "0.15f +" not in ms_body and "q * q * q" in ms_body,
          "Comps.cs MakeStreak must taper cleanly to 0 at tail (q*q*q, no flat 0.15f tail floor)")


def main():
    check_fixtures()
    check_tar_smoke_colour()
    check_tar_billow_contrast()
    check_soot_wall_paint_colors()
    check_pawn_soot_head_and_animal()
    check_campfire_and_ash_cover()
    check_ember_look_compact()
    check_fire_start_mark_organic()
    check_shut_room_haze_isolation()
    check_run11_walk_look_fixes()
    check_run12_walk_look_fixes()
    check_run13_walk_look_fixes()
    check_walk_stage_prose()
    bad = [n for n, ok in RESULTS if not ok]
    print("selftest_walk_look_fixes: %s (%d of %d)" % ("FAIL" if bad else "PASS", len(RESULTS) - len(bad), len(RESULTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
