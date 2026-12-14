#!/usr/bin/env python3
"""Build Pyrelands 0.3.0's walk map from scratch on any game host (ArchBig, ArchSmall, Steve1-3).

Run under Windows python.exe from the repo root, game up on the Pyrelands small list (tier pyrelands), bridge held.
walk_stage.py runs it as step 0 of design/concepts/Pyrelands/version/walk_stage.json's rebuild:

    python.exe src/RimMandrake/Pyrelands/walk_build.py <out folder> [--save NAME] [--record-as NAME]

Why a self-contained builder (RIMMANDRAKE_FIX_PYRELANDS_WALK_LOOK_FAULTS_BEFORE_HIS_WALK):
- Until 2026-12-13, Pyrelands's walk_stage.json rebuild loaded NS_Pyrelands_site_1_417df172fdb5_v030walk (an ArchBig-only
  save) and ran visit_2/scripts/walk_save.py (random open-window coordinates, hardcoded D:\\ClaudeWork capture path,
  save_keeper refusal on repeat runs). Staging on Steve3 failed at step 0 because that save does not exist on SteveDesktop.
- Every Pyrelands fixture built by northstar_site.build_site carries jawaBenchTuned (isolate() writes mod settings), so
  this builds an UNTUNED fresh 250x250 RM_Pyrelands map via northstar_site's map steps with zero mod_settings_field writes.
- Every station is staged at fixed deterministic coordinates matching design/concepts/Pyrelands/version/walk_stage.json,
  far south of the colony centre (125, 125) and food cache (150..160, 125), with bare deep-ash firebreaks around each
  station so the 600-tick fire warm-up never crosses into another station.
- Station 5 (charred ruin) first checks that the newly generated Pyrelands map naturally charred at least 4 unowned walls
  with RM_FE_Charred (failing loudly if mapgen ruin charring broke), then stages a clean ruined granite structure painted
  RM_FE_Charred with Ignition ash at its fixed rect.

Writes <out>/walk_build.json and saves NAME (default PYRELANDS_0.3.0_WALK) via rimworld/save_game; walk_stage.py's next
step loads NAME back to verify reload cleanliness and re-arm the exception tap. Exit 0 built; 1 refused; 2 could not look.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS, os.path.join(UTILS, "modcheck")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

MOD = "Pyrelands"
SAVE = "PYRELANDS_0.3.0_WALK"
BIOME = "RM_Pyrelands"
DEEP_ASH = "RM_FE_Ash_Deep"
CHARRED_COLOR = "RM_FE_Charred"
ASH_FLUSH_TICKS = 60         # 1 air step before fire starts so Ignition flushes SectionLayer_RMAshCover meshes
FIRE_WARM_TICKS = 30         # both fire stations render cleanly (< 60-tick ember interval, no 8-col grid or smoke wall)
ADVANCE_TICKS = ASH_FLUSH_TICKS + FIRE_WARM_TICKS
LIGHT_ASH_DEPTH = 0.05       # CoverOpacity(0.05) ~= 0.38 (~34% tint) vs 0.75 deep ash (~90% tint)
MIN_NATURAL_CHARRED_WALLS = 4

# Organic gapped west-edge ignition line for Station 1 (01_burn_front): 12 varied fires along x=20..21 with natural
# 1-cell gaps so the 30-tick warm-up shows a real west-edge fire line rather than a rigid checkerboard or wide block.
BURN_FRONT_IGNITIONS = (
    (20, 20, 0.55),
    (21, 21, 0.90),
    (20, 22, 1.10),
    (21, 24, 0.70),
    (20, 25, 1.00),
    (20, 26, 0.45),
    (21, 28, 0.85),
    (20, 29, 0.60),
    (21, 30, 1.15),
    (20, 32, 0.75),
    (21, 33, 0.50),
    (20, 35, 0.65),
)

PY = "src/RimMandrake/Pyrelands/"
IG = "src/RimMandrake/Ignition/"

# Fixed deterministic stations on the 250x250 Pyrelands map (south half, z 20..74; colonists sit at 125,125).
# Must stay aligned with design/concepts/Pyrelands/version/walk_stage.json (checked by selftest_pyrelands_walk_build.py).
STATIONS = [
    {
        "key": "1",
        "name": "01_burn_front",
        "title": "burn front",
        "rect": [20, 20, 20, 16],
        "sign_at": [30, 37],
        "look": "a line of fire at the left edge of fresh ember grass",
        "do": "unpause and watch for a day at speed 3",
        "decide": "does it spread like a natural grass fire, and turn with the wind?",
        "inputs": [PY + "Source/MapComponent_BurnLine.cs", PY + "Source/PyrelandsFireFront.cs",
                   IG + "Source/Game/Fire.cs"],
    },
    {
        "key": "2",
        "name": "02_creatures",
        "title": "creatures",
        "rect": [60, 20, 20, 16],
        "sign_at": [70, 37],
        "look": "a herd of 6 ullai, one furnace-beast, 2 ashwallows",
        "do": "look while it is paused: once the clock runs they leave",
        "decide": "do they read well?",
        "inputs": [PY + "Defs/ThingDefs_Races"],
    },
    {
        "key": "3",
        "name": "03_scorch_fruit",
        "title": "scorch-fruit",
        "rect": [100, 22, 12, 12],
        "sign_at": [106, 35],
        "look": "16 pods standing in bare ash, set by hand; real ones come up in the burned ground of stations 1 and 6 and stay after the fire",
        "do": "",
        "decide": "",
        "inputs": [PY + "Defs/ThingDefs_ScorchFruit/ScorchFruit.xml", PY + "Source/FireEcologyHook.cs",
                   IG + "Source/Game/Fire.cs"],
    },
    {
        "key": "4",
        "name": "04_roofed_grass_START",
        "title": "roofed grass START",
        "rect": [129, 23, 16, 9],
        "sign_at": [135, 33],
        "look": "fresh ember grass inside a roofed granite shelter built just now (left); an open patch (right)",
        "do": "run one day: the roofed patch wilts, then dies plant by plant",
        "decide": "does it read as grass wilting, then dead grass?",
        "inputs": [PY + "Source/Kernel/RM_RoofWitherKernel.cs", PY + "Defs/ThingDefs_Plants/DeadGrass.xml"],
    },
    {
        "key": "4a",
        "sign_key": "4",
        "name": "04a_roofed_grass_AFTER",
        "title": "roofed grass AFTER",
        "rect": [146, 23, 9, 9],
        "sign_at": [150, 21],
        "look": "the same roofed granite shelter a day later: dead grass, which colonists can cut and which crumbles in about two days",
        "do": "",
        "decide": "does dead grass read as dead grass, not bare ground?",
        "inputs": [PY + "Source/Kernel/RM_RoofWitherKernel.cs", PY + "Defs/ThingDefs_Plants/DeadGrass.xml"],
    },
    {
        "key": "5",
        "name": "05_charred_ruin",
        "title": "charred ruin",
        "rect": [20, 58, 16, 12],
        "sign_at": [28, 71],
        "look": "blackened stone ruin walls on deep ash",
        "do": "",
        "decide": "do the charred walls and deep ash read clearly?",
        "inputs": [PY + "Source/FireEcologyHook.cs", PY + "Defs/ThingDefs_Ash/RM_FE_Charred.xml"],
    },
    {
        "key": "6",
        "name": "06_one_spark",
        "title": "one spark",
        "rect": [60, 56, 20, 16],
        "sign_at": [70, 73],
        "look": "one small fire (as a lightning strike or a fire-hawk's twig starts) at the left edge of standing grass, 30 ticks old",
        "do": "unpause at speed 3 for a day",
        "decide": "does the spark catch and run as a front you must answer the same day?",
        "inputs": [IG + "Source/Game/Fire.cs", IG + "Source/Kernel/RM_FireEdgeKernel.cs",
                   IG + "Source/Kernel/RM_EmberKernel.cs"],
    },
    {
        "key": "7",
        "name": "07_grass_under_ash",
        "title": "grass under ash",
        "rect": [100, 59, 21, 9],
        "sign_at": [110, 69],
        "look": "four patches on Pyrelands dark ash terrain (no fallen ash outside), left to right: grass with no fallen ash, grass under light fallen ash (0.05), grass under deep fallen ash (0.75), bare ground under deep fallen ash (0.75)",
        "do": "",
        "decide": "can you see the grass under the deep ash, and tell it from the bare patch?",
        "inputs": [PY + "Source/PyrelandsIgnitionBridge.cs", IG + "Source/Game/HeatAshSky.cs",
                   PY + "Defs/ThingDefs_Plants/EmberGrass.xml"],
    },
]

# Clear rectangles (4-cell bare deep-ash margin around every station so fires cannot cross and rock/ruins stay clear).
CLEAR_RECTS = (
    (16, 16, 28, 24),   # 01_burn_front
    (56, 16, 28, 24),   # 02_creatures
    (96, 18, 20, 20),   # 03_scorch_fruit
    (125, 19, 34, 17),  # 04_roofed_grass_START + 04a_roofed_grass_AFTER
    (16, 54, 24, 20),   # 05_charred_ruin
    (56, 52, 28, 24),   # 06_one_spark
    (96, 55, 29, 17),   # 07_grass_under_ash
)

# Intended planted rectangles preserved when post-advance bare margins/gaps are swept for wild sprouts.
PLANTED_RECTS = (
    (20, 20, 20, 16),   # 01_burn_front ember grass
    (104, 26, 4, 4),    # 03_scorch_fruit pods
    (131, 25, 5, 5),    # 04_roofed_grass_START roofed patch (inside 7x7 shelter 130,24,7,7)
    (139, 25, 5, 5),    # 04_roofed_grass_START open patch
    (148, 25, 5, 5),    # 04a_roofed_grass_AFTER dead grass (inside 7x7 shelter 147,24,7,7)
    (60, 56, 20, 16),   # 06_one_spark ember grass
    (101, 61, 4, 6),    # 07_grass_under_ash no-ash grass
    (106, 61, 4, 6),    # 07_grass_under_ash light-ash grass
    (111, 61, 4, 6),    # 07_grass_under_ash deep-ash grass
)


def _subtract_rects(clear_rects, keep_rects):
    """Return disjoint rects covering clear_rects minus keep_rects (used to sweep stray wild sprouts after warm-up)."""
    pieces = list(clear_rects)
    for kx, kz, kw, kh in keep_rects:
        kx1, kz1 = kx + kw, kz + kh
        nxt = []
        for rx, rz, rw, rh in pieces:
            rx1, rz1 = rx + rw, rz + rh
            ix0, iz0 = max(rx, kx), max(rz, kz)
            ix1, iz1 = min(rx1, kx1), min(rz1, kz1)
            if ix0 >= ix1 or iz0 >= iz1:
                nxt.append((rx, rz, rw, rh))
                continue
            if rx < ix0:
                nxt.append((rx, rz, ix0 - rx, rh))
            if ix1 < rx1:
                nxt.append((ix1, rz, rx1 - ix1, rh))
            if rz < iz0:
                nxt.append((ix0, rz, ix1 - ix0, iz0 - rz))
            if iz1 < rz1:
                nxt.append((ix0, iz1, ix1 - ix0, rz1 - iz1))
        pieces = nxt
    return pieces


class Refused(Exception):
    pass


def _rect_str(r):
    return "%d,%d,%d,%d" % (r[0], r[1], r[2], r[3])


def _shelter_ops(x0, z0, w=7, h=7):
    """Granite wall perimeter with south-centre Door enclosing a (w-2)x(h-2) roofed grass patch."""
    door_x = x0 + w // 2
    ops = []
    for dx in range(w):
        cx = x0 + dx
        ops.append(("Door" if cx == door_x else "Wall") + ":%d,%d" % (cx, z0))
        ops.append("Wall:%d,%d" % (cx, z0 + h - 1))
    for dz in range(1, h - 1):
        ops.append("Wall:%d,%d" % (x0, z0 + dz))
        ops.append("Wall:%d,%d" % (x0 + w - 1, z0 + dz))
    return ";".join(ops)


def _ruin_wall_cells(rect):
    """Broken 8x6 ruined perimeter centred inside Station 5's 16x12 rect -> [(x, z), ...]."""
    x0, z0 = rect[0] + 4, rect[1] + 3
    w, h = 8, 6
    cells = []
    for dx in range(w):
        if dx not in (3, 4):                       # broken south doorway
            cells.append((x0 + dx, z0))
        if dx not in (5,):                         # broken north gap
            cells.append((x0 + dx, z0 + h - 1))
    for dz in range(1, h - 1):
        if dz != 2:                                # broken west wall gap
            cells.append((x0, z0 + dz))
        if dz != 3:                                # broken east wall gap
            cells.append((x0 + w - 1, z0 + dz))
    return cells


def _call(session, tool, **kw):
    r = session.call(tool, **kw) or {}
    if isinstance(r, dict) and r.get("content"):
        try:
            r = json.loads(r["content"][0]["text"])
        except Exception:
            pass
    return r if isinstance(r, dict) else {"value": r}


def prepare_untuned_pyrelands_map(session, export_dir):
    """Build a fresh 250x250 RM_Pyrelands map via northstar_site with ZERO mod-settings writes (untuned)."""
    import northstar_site as NS
    rec = {}
    rec["world"] = NS.fresh_quicktest_world(session)
    rec["colonyTile"] = NS._call(session, "jawa/map_info").get("tile")
    rec["pick"] = NS.choose_tile(session, export_dir, rec["colonyTile"])
    centre = rec["pick"]["centre"]
    rec["retiled"] = NS.retile(session, rec["pick"]["patch"], NS.TARGET_TEMP)
    NS.strip_mutators(session, centre)
    rec["ticksGameNoon"] = NS.set_midsummer_noon(session, rec["pick"]["lat"], rec["pick"]["long"])
    g = NS.generate(session, centre)
    rec["mapId"] = g["mapId"]
    h = NS.home(session, g["mapId"])
    rec["colonists"] = h["colonists"]
    rec["retired"] = NS.retire_offsite_colonies(session, centre)
    rec["quietMap"] = NS._QS().site_profile_receipt(session, "pyrelands_walk_build", controls=NS._QS().MAP_ONLY)
    rec["food"] = NS.stock_food(session, NS.P.MAP_SIZE // 2, NS.P.MAP_SIZE // 2)
    rec["named"] = NS.name_colony(session, centre)
    NS.fog_off(session, (NS.P.MAP_SIZE, NS.P.MAP_SIZE))
    NS._call(session, "jawa/set_current_map", mapId=g["mapId"])
    mi = NS._call(session, "jawa/map_info")
    rec["mapInfo"] = {k: mi.get(k) for k in ("mapId", "tile", "mapBiome", "sizeX", "sizeZ", "outdoorTempNow", "season")}
    if mi.get("mapBiome") != BIOME:
        raise Refused("current map biome %s, want %s" % (mi.get("mapBiome"), BIOME))
    if int(mi.get("sizeX") or 0) < 250 or int(mi.get("sizeZ") or 0) < 250:
        raise Refused("map size %sx%s is smaller than 250x250" % (mi.get("sizeX"), mi.get("sizeZ")))
    return rec


def _clear_pad(session, rect):
    rs = _rect_str(rect)
    _call(session, "jawa/clear_area", rect=rs, dryRun=False)
    _call(session, "jawa/set_roof_batch", ops="None:" + rs)
    _call(session, "jawa/set_terrain", x=rect[0], z=rect[1], terrainDef=DEEP_ASH,
          width=rect[2], height=rect[3], layer="top")
    _call(session, "jawa/set_plants", ops="CLEAR:" + rs)


def _lay_ash(session, rect_str, depth):
    return (_call(session, "jawa/static_call", type="RimMandrake.Pyrelands.PyrelandsIgnitionBridge",
                  method="LayAsh", args="%s|%s" % (rect_str, depth)) or {}).get("result")


def build(session, out, *, save=SAVE, record_as=None, prepare_map=None, record_look=True):
    """Build all 8 Pyrelands walk stations on an untuned fresh Pyrelands map and save as `save`."""
    import reviewmap as RM
    import look_changed_labels as LC

    os.makedirs(out, exist_ok=True)
    record_as = record_as or save
    rec = {"mod": MOD, "save": save, "record_as": record_as, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}

    rec["map"] = (prepare_map or prepare_untuned_pyrelands_map)(session, os.path.join(out, "site_walk"))
    _call(session, "rimworld/set_time_speed", speed=0)

    # Verify mapgen naturally charred ruins on this Pyrelands map before clearing station pads.
    ex = _call(session, "jawa/export_things", rect="0,0,250,250", includePawns=False, includeItems=False, limit=100000)
    natural_walls = [w for w in (ex.get("things") or [])
                     if "Wall" in str(w.get("def")) and w.get("paint") == CHARRED_COLOR]
    rec["natural_charred_walls"] = len(natural_walls)
    if len(natural_walls) < MIN_NATURAL_CHARRED_WALLS:
        raise Refused("generated %s map held only %d natural %s ruin walls (need >= %d)"
                      % (BIOME, len(natural_walls), CHARRED_COLOR, MIN_NATURAL_CHARRED_WALLS))

    # Quiet the map and clear Ignition's ash layer so Station 7's bare-grass patch truly has 0 ash.
    _call(session, "jawa/map_fire", action="extinguish", rect="0,0,250,250")
    _call(session, "jawa/weather_set", weather="Clear")
    _call(session, "jawa/weather_set", unlock=True)
    rec["clear_ash"] = (_call(session, "jawa/static_call", type="RimMandrake.Pyrelands.PyrelandsIgnitionBridge",
                              method="ClearAsh", args="") or {}).get("result")
    st = _call(session, "jawa/storyteller_swap", storytellerDef="Cassandra", difficultyDef="Peaceful")
    rec["storyteller"] = st.get("after")
    _call(session, "jawa/incident_queue_clear")
    _call(session, "jawa/kill_hostiles", destroyCorpses=True)

    # Clear all 7 station pads (with 4-cell deep-ash firebreak margins).
    for pad in CLEAR_RECTS:
        _clear_pad(session, pad)

    def plants(ops):
        _call(session, "jawa/set_plants", ops=ops, growth=1.0)

    # Station 1: standing grass field (20, 20, 20, 16); its organic west-edge fire line is lit AFTER ASH_FLUSH_TICKS
    # alongside Station 6's single spark so the 30-tick warm-up stays a clean west-edge line (no 8-col grid or smoke wall).
    plants("RM_FE_Plant_EmberGrass:20,20,20,16")

    # Station 3: scorch-fruit (100, 22, 12, 12) -> 4x4 pods centred at (104, 26)
    plants("RM_FE_Plant_ScorchFruit:104,26,4,4")

    # Station 4 & 4a: roofed grass START (129, 23, 16, 9) and AFTER (146, 23, 9, 9).
    # Each 5x5 roofed grass patch sits inside a real 7x7 granite shelter (with south Door and 7x7 RoofConstructed)
    # so the roof cannot collapse on unpause, roof darkening stops cleanly at the walls instead of floating over bare
    # ground, and zero overhanging grass blades stick out past the roof edge.
    _call(session, "jawa/spawn_batch", ops=_shelter_ops(130, 24, 7, 7) + ";" + _shelter_ops(147, 24, 7, 7),
          stuff="BlocksGranite")
    plants("RM_FE_Plant_EmberGrass:131,25,5,5;RM_FE_Plant_EmberGrass:139,25,5,5;RM_FE_DeadGrass:148,25,5,5")
    _call(session, "jawa/set_roof_batch", ops="RoofConstructed:130,24,7,7;RoofConstructed:147,24,7,7")

    # Station 5: charred ruin (20, 58, 16, 12) -> broken granite ruin walls painted RM_FE_Charred + feathered Ignition ash drifts
    ruin_cells = _ruin_wall_cells([20, 58, 16, 12])
    _call(session, "jawa/spawn_batch", ops=";".join("Wall:%d,%d" % c for c in ruin_cells), stuff="BlocksGranite")
    painted = _call(session, "jawa/paint_building",
                    cells=";".join("%d,%d" % c for c in ruin_cells), colorDef=CHARRED_COLOR, defName="Wall")
    rec["ruin_paint"] = {k: painted.get(k) for k in ("success", "painted", "verified", "alreadyThatColor")}
    if painted.get("success") is False or int(painted.get("verified") or 0) < len(ruin_cells):
        raise Refused("station 05_charred_ruin paint %s failed: %s" % (CHARRED_COLOR, painted))
    # Feathered multi-tier ash drift hugging the ruin walls (avoids a sharp rectangular stamped pad).
    rec["ruin_ash"] = [
        _lay_ash(session, "21,60,13,8", 0.06),
        _lay_ash(session, "23,59,10,10", 0.06),
        _lay_ash(session, "22,60,11,8", 0.18),
        _lay_ash(session, "23,59,9,9", 0.18),
        _lay_ash(session, "24,61,8,6", 0.45),
        _lay_ash(session, "27,60,4,2", 0.45),
        _lay_ash(session, "31,62,2,3", 0.45),
        _lay_ash(session, "23,63,2,3", 0.45),
    ]

    # Station 6: standing grass field (60, 56, 20, 16); the single spark is lit AFTER Station 1's warm-up below.
    plants("RM_FE_Plant_EmberGrass:60,56,20,16")

    # Station 7: grass under ash (100, 59, 21, 9) -> four 4x6 patches (0, 0.05, 0.75 with grass; 0.75 bare).
    # Bare deep-ash patch uses feathered multi-tier drifts on its open east/north/south edges (never entering the 1-cell
    # bare gap x=115) so it reads as fallen ash drifted on the ground rather than a flat straight-edged box.
    plants("RM_FE_Plant_EmberGrass:101,61,4,6;RM_FE_Plant_EmberGrass:106,61,4,6;RM_FE_Plant_EmberGrass:111,61,4,6")
    plants("CLEAR:116,61,4,6")
    rec["ash"] = [
        _lay_ash(session, "106,61,4,6", LIGHT_ASH_DEPTH),
        _lay_ash(session, "111,61,4,6", 0.75),
        _lay_ash(session, "117,60,3,8", 0.14),
        _lay_ash(session, "116,61,5,6", 0.14),
        _lay_ash(session, "116,61,4,6", 0.35),
        _lay_ash(session, "117,61,3,5", 0.75),
        _lay_ash(session, "116,62,4,4", 0.75),
    ]

    # Split warm-up: first run ASH_FLUSH_TICKS (1 air step) so Ignition flushes SectionLayer_RMAshCover meshes, then
    # light BOTH Station 1's organic west-edge fire line AND Station 6's single spark and warm for FIRE_WARM_TICKS (30)
    # so both render cleanly with no 8-column stamped grid, no airborne ember spam, and no north-south smoke wall.
    rec["advance_ash"] = (_call(session, "jawa/safe_advance", ticks=ASH_FLUSH_TICKS) or {}).get("message")
    _call(session, "rimworld/set_time_speed", speed=0)
    front_started = 0
    for fx, fz, fsize in BURN_FRONT_IGNITIONS:
        front_started += int(_call(session, "jawa/map_fire", action="start",
                                   rect="%d,%d,1,1" % (fx, fz), fireSize=fsize).get("firesStarted") or 0)
    rec["front"] = front_started
    rec["spark"] = _call(session, "jawa/map_fire", action="start", rect="61,64,1,1", fireSize=0.25).get("firesStarted")
    rec["advance"] = (_call(session, "jawa/safe_advance", ticks=FIRE_WARM_TICKS) or {}).get("message")
    _call(session, "rimworld/set_time_speed", speed=0)
    _call(session, "rimworld/pause_game", pause=True)

    # Remove any RM_FireStartMark (Ethereal) spawned by warm-up fires and sweep wild sprouts from bare margins/gaps.
    _call(session, "jawa/destroy_batch", rects="16,16,28,24;56,52,28,24", categories="Ethereal")
    bare_rects = _subtract_rects(CLEAR_RECTS, PLANTED_RECTS)
    _call(session, "jawa/set_plants", ops=";".join("CLEAR:" + _rect_str(r) for r in bare_rects))

    # Verify fires survived the warm-up in both fire stations.
    for st_name, rect in (("01_burn_front", (20, 20, 20, 16)), ("06_one_spark", (60, 56, 20, 16))):
        got = _call(session, "jawa/list_things", rect=_rect_str(rect), defName="Fire", limit=1)
        if int(got.get("countMatched") or 0) <= 0:
            raise Refused("station %s holds no Fire after %d-tick warm-up: %s" % (st_name, ADVANCE_TICKS, got))

    # Station 2: creatures spawned AFTER the advance while paused so they stay inside [60, 20, 20, 16], turned to
    # readable side/front profiles (unlocked so they wander freely once unpaused; default North showed only rear views).
    def spawn_faced(kind_def, px, pz, facing):
        sp = _call(session, "jawa/spawn_pawn", kindDef=kind_def, x=px, z=pz, faction="none", count=1)
        pid = ((sp.get("pawns") or [{}])[0] or {}).get("id")
        if pid:
            _call(session, "jawa/set_pawn_rotation", pawnId=pid, dir=facing, lockRotation=False)

    ullai_facings = ("east", "south", "east", "west", "south", "west")
    for i, facing in enumerate(ullai_facings):
        spawn_faced("RM_Ullai", 62 + i * 2, 24, facing)
    spawn_faced("RM_FurnaceBeast", 68, 30, "east")
    for i, facing in enumerate(("east", "south")):
        spawn_faced("RM_Ashwallow", 75 + i * 2, 30, facing)

    # Sign books (vanilla Books in the save for plain loads; walk_stage.py adds its walk_station overlay labels on load).
    cells = [{"key": s["key"], "name": s["title"], "inputs": list(s["inputs"]) + [PY + "walk_build.py"],
              "params": list(s["rect"])} for s in STATIONS]
    lab = LC.label_cells(MOD, cells, root=REPO)
    rec["labels"], rec["label_why"], rec["notes"] = lab.get("labels"), lab.get("why"), lab.get("notes")
    signs = []
    for s, cell in zip(STATIONS, cells):
        sx, sz = s["sign_at"]
        name = LC.sign_name(s["title"], (lab.get("labels") or {}).get(cell["key"]))
        signs.append(RM.sign_book(sx, sz, s.get("sign_key") or s["key"], name,
                                  look=s["look"], do=s["do"], decide=s["decide"]))
    if lab.get("notes"):
        signs.append(RM.sign_book(16, 16, "0", "notes", look="; ".join(lab["notes"])))
    pr = RM.place_signs(session, signs)
    rec["signs_placed"] = len(pr.get("placed") or [])
    rec["signs_refused"] = pr.get("refused") or []
    if rec["signs_refused"] or rec["signs_placed"] < len(signs):
        raise Refused("placed %d of %d walk signs: %s"
                      % (rec["signs_placed"], len(signs), rec["signs_refused"]))

    # Clean hostiles, unfog every station, pause, and save.
    _call(session, "jawa/incident_queue_clear")
    _call(session, "jawa/kill_hostiles", destroyCorpses=True)
    for s in STATIONS:
        _call(session, "jawa/set_fog", action="unfog", rect=_rect_str(s["rect"]))
    _call(session, "rimworld/set_time_speed", speed=0)
    _call(session, "rimworld/pause_game", pause=True)

    sv = _call(session, "rimworld/save_game", saveName=save)
    rec["save_reply"] = sv
    if sv.get("success") is False:
        raise Refused("save %s failed: %s" % (save, sv))

    if record_look:
        try:
            rec["look_record"] = LC.record(MOD, record_as, cells, root=REPO)
        except OSError as e:
            rec["look_record_error"] = str(e)

    rec["stations"] = {s["name"]: list(s["rect"]) for s in STATIONS}
    with open(os.path.join(out, "walk_build.json"), "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1, default=str)
    return rec


def main(argv):
    out = argv[0] if argv and not argv[0].startswith("--") else os.path.join(REPO, "Transient", "pyrelands_walk")
    save = argv[argv.index("--save") + 1] if "--save" in argv else SAVE
    record_as = argv[argv.index("--record-as") + 1] if "--record-as" in argv else save
    from northstar_driver.session import FastSession
    try:
        session = FastSession(strict=False)
        with session:
            rec = build(session, out, save=save, record_as=record_as)
    except Refused as e:
        print("REFUSED %s" % e, flush=True)
        return 1
    except Exception as e:  # noqa: BLE001
        print("COULD NOT LOOK: %s: %s" % (type(e).__name__, e), flush=True)
        return 2
    print("BUILT %s: %d stations (natural charred walls: %d)" % (
        save, len(rec["stations"]), rec["natural_charred_walls"]), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
