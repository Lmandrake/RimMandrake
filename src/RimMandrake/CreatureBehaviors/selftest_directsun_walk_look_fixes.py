#!/usr/bin/env python3
"""Offline tests for the DirectSun visit 2 walk_look visual and staging fixes.

Covers the faults named by the 3-pass Opus walk look
(/mnt/d/ClaudeWork/rimmandrake/showings/walk_stage_DirectSun_20261215_162223/walk_look.md):
  1. Overhead shade canopies (RM_ShadeTent, RM_LureAwning, RM_DecoyShadeTarp) draw above Pawn altitude.
  2. RM_Parasol draws overhead (drawData layer >= 80, positive z offset, scale > 1) instead of behind the head as a Belt pack.
  3. RM_SunGoggles and RM_SunGogglesGlass scale worn goggles to fit the head width (drawData scale <= 0.80).
  4. Ordinary tree canopy shade in RM_ShadeOverlay.RebuildTint uses a smooth bilinear texture (StampCrownShadow), not hard 1x1 cell quads.
  5. RM_MapComponent_ShadeGrid keeps lone tree trunks out of drawnSolids (no 1x1 dark rectangle under the trunk base).
  6. walk_build_direct_sun.py places D4 Charlie on an interior PavedTile cell away from the Sand border, heals spawned colonists
     (jawa/pawn_health healAll, clearing cataracts), and centers the D2 in-band camp inside full-shade cells.
"""
import contextlib
import io
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

# Verse.AltitudeLayer indices (from plant_draw_layers.py / Verse/AltitudeLayer.cs)
ALT_ORDER = [
    "BelowTerrain", "TerrainEdges", "Terrain", "TerrainScatter", "Floor", "Conduits",
    "FloorCoverings", "FloorEmplacement", "Filth", "Zone", "SmallWire", "LowPlant", "MoteLow",
    "Shadows", "DoorMoveable", "Building", "BuildingBelowTop", "BuildingOnTop", "Item",
    "ItemImportant", "LayingPawn", "PawnRope", "Projectile", "Pawn", "PawnUnused", "PawnState",
    "Blueprint", "MoteOverheadLow", "MoteOverhead", "Gas", "Skyfaller", "Weather",
    "LightingOverlay", "VisEffects", "FogOfWar", "Darkness", "WorldClipper", "Silhouettes",
    "MapDataOverlay", "MetaOverlays",
]
ALT_IDX = {name: i for i, name in enumerate(ALT_ORDER)}


def _read(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as f:
        return f.read()


def _thingdef(rel, def_name):
    root = ET.parse(os.path.join(REPO, rel)).getroot()
    for td in root.findall("ThingDef"):
        if td.findtext("defName") == def_name:
            return td
    raise AssertionError("%s not found in %s" % (def_name, rel))


def _vec3(text):
    parts = [float(x.strip()) for x in text.strip().strip("()").split(",")]
    assert len(parts) == 3, "expected Vector3, got %r" % (text,)
    return tuple(parts)


def test_overhead_canopy_altitude_layers():
    pawn_idx = ALT_IDX["Pawn"]
    canopies = [
        ("src/RimMandrake/EnvironmentalHazards/Defs/ThingDefs_Buildings/RM_ShadeGear.xml", "RM_ShadeTent"),
        ("src/RimMandrake/LongShade/Defs/ThingDefs_Buildings/RM_LureAwning.xml", "RM_LureAwning"),
        ("src/RimMandrake/EnvironmentalHazards/Defs/ThingDefs_Buildings/RM_DecoyShadeTarp.xml", "RM_DecoyShadeTarp"),
    ]
    for rel, name in canopies:
        td = _thingdef(rel, name)
        alt = (td.findtext("altitudeLayer") or "").strip()
        assert alt in ALT_IDX, "%s has unknown altitudeLayer %r" % (name, alt)
        assert ALT_IDX[alt] > pawn_idx, (
            "%s altitudeLayer=%s (%d) is not above Pawn (%d): colonists draw on top of the canopy"
            % (name, alt, ALT_IDX[alt], pawn_idx)
        )


def test_parasol_draws_overhead():
    td = _thingdef("src/RimMandrake/EnvironmentalHazards/Defs/ThingDefs_Buildings/RM_ShadeGear.xml", "RM_Parasol")
    dd = td.find("apparel/drawData")
    assert dd is not None, "RM_Parasol lacks apparel/drawData (Belt layer defaults to behind the head)"
    layer_txt = dd.findtext("defaultData/layer")
    assert layer_txt is not None and float(layer_txt) >= 80.0, (
        "RM_Parasol drawData/defaultData/layer=%r must be >= 80 (above Head/Hair/Overhead)" % (layer_txt,)
    )
    off_txt = dd.findtext("defaultData/offset")
    assert off_txt is not None, "RM_Parasol drawData/defaultData/offset missing"
    _ox, _oy, oz = _vec3(off_txt)
    assert oz >= 0.25, "RM_Parasol z offset %.2f must lift the canopy overhead (>= 0.25)" % oz
    scale_txt = dd.findtext("scale")
    assert scale_txt is not None and float(scale_txt) > 1.0, (
        "RM_Parasol drawData/scale=%r must be > 1.0 so the canopy covers the colonist" % (scale_txt,)
    )


def test_goggles_draw_scale_fits_head():
    rel = "src/RimMandrake/Stillsand/Defs/ThingDefs_Apparel/RM_SunGoggles.xml"
    for name in ("RM_SunGoggles", "RM_SunGogglesGlass"):
        td = _thingdef(rel, name)
        scale_txt = td.findtext("apparel/drawData/scale")
        assert scale_txt is not None, "%s lacks apparel/drawData/scale (straps stick out past head)" % name
        scale = float(scale_txt)
        assert 0.55 <= scale <= 0.80, "%s drawData/scale=%.2f outside [0.55, 0.80]" % (name, scale)


def test_ordinary_tree_tint_is_smooth_not_cell_quads():
    src = _read("src/RimMandrake/CreatureBehaviors/Source/RM_ShadeOverlay.cs")
    m = re.search(r"private void RebuildTint\(\)([\s\S]*)", src)
    assert m, "RebuildTint not found in RM_ShadeOverlay.cs"
    body = m.group(1)
    assert "new Vector3(x + 1, y, z + 1)" not in body, (
        "RebuildTint still draws hard 1x1 cell-grid quads for non-greatbole trees (D5 2x2 square box)"
    )
    assert "StampCrownShadow" in body, "RebuildTint must stamp smooth radial crown discs (StampCrownShadow)"
    assert "FilterMode.Bilinear" in body or "tintLayer" in body, "RebuildTint must draw through a bilinear Texture2D"
    assert "renderedCrownShadows && grid.RenderedCrownOwnsIndex(ci)" in body, (
        "RebuildTint must still skip cells owned by a rendered crown shadow"
    )


def test_tree_trunks_not_stamped_as_solid_1x1_blocks():
    src = _read("src/RimMandrake/CreatureBehaviors/Source/RM_MapComponent_ShadeGrid.cs")
    assert re.search(r"CasterHeight\(IntVec3 cell,\s*out Plant tree,\s*out float solidHeight\)", src), (
        "CasterHeight must return solidHeight separately so lone trees are not stamped as 1x1 solid wall blocks"
    )
    assert "solidHeight > 0f" in src, "drawnSolids must gate on solidHeight > 0f, not tree height"


def test_walk_build_staging_fixes():
    src = _read("src/RimMandrake/CreatureBehaviors/walk_build_direct_sun.py")
    assert "healAll" in src, "walk_build_direct_sun.py must heal spawned colonists (clears cataracts / grey X eyes)"
    assert 'later("D4 bare on the paving", (gx + 1, gz - 2)' not in src, (
        "D4 Charlie still stands on NW border corner (gx + 1, gz - 2) where Sand bleeds over PavedTile"
    )
    m_pave = re.search(r'later\("D4 bare on the paving",\s*\(gx\s*\+\s*(\d+),\s*gz\s*-\s*(\d+)\)', src)
    assert m_pave, "D4 bare on the paving placement not found in walk_build_direct_sun.py"
    dx_p, dz_p = int(m_pave.group(1)), int(m_pave.group(2))
    # PavedTile is (gx+1, gz-5, 4, 4) -> x in [gx+1..gx+4], z in [gz-5..gz-2]; interior is x in [gx+2..gx+3], z in [gz-4..gz-3]
    assert 2 <= dx_p <= 3 and 3 <= dz_p <= 4, (
        "D4 Charlie at (gx+%d, gz-%d) is on the PavedTile border instead of interior [gx+2..3, gz-4..-3]" % (dx_p, dz_p)
    )
    assert "candidates" in src and "len(pool) // 2" in src, (
        "D2 camp picker must collect all full-shade placements and pick the centered one, not break on the western edge"
    )


def test_quicktest_timeout_reports_could_not_look():
    import walk_build_direct_sun as walk

    output = io.StringIO()
    modules = {"reviewmap": mock.Mock(), "look_changed_labels": mock.Mock()}
    timeout = subprocess.TimeoutExpired("prove_quicktest_world.py", 900)
    with tempfile.TemporaryDirectory() as out, mock.patch.dict(sys.modules, modules), \
            mock.patch.object(subprocess, "run", side_effect=timeout), contextlib.redirect_stdout(output):
        result = walk.main([out])
    assert result == 2, result
    assert "COULD NOT LOOK" in output.getvalue() and "900" in output.getvalue(), output.getvalue()


TESTS = [
    test_quicktest_timeout_reports_could_not_look,
    test_overhead_canopy_altitude_layers,
    test_parasol_draws_overhead,
    test_goggles_draw_scale_fits_head,
    test_ordinary_tree_tint_is_smooth_not_cell_quads,
    test_tree_trunks_not_stamped_as_solid_1x1_blocks,
    test_walk_build_staging_fixes,
]


def main():
    fails = 0
    for fn in TESTS:
        try:
            fn()
            print("PASS", fn.__name__)
        except AssertionError as e:
            fails += 1
            print("FAIL", fn.__name__, ":", e)
    print("%d/%d passed" % (len(TESTS) - fails, len(TESTS)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
