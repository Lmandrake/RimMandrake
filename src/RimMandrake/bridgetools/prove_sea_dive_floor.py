"""SEA_DIVE_FLOOR_TERRAIN_1 live proof: generate each sea's DIVE floor the way the game does
and census its terrain + plants. Windows python.exe, repo root, on a throwaway debug map
(quicktest; this script re-biomes the current tile and leaves pocket maps behind):

    python.exe src/RimMandrake/bridgetools/prove_sea_dive_floor.py [TheScald GreySea TwilightSea TheChill]

The real route, not a shortcut: RM_SeaDiveHatch.GeneratePocketMapInt picks the generator from
the PARENT map's biome and runs PocketMapUtility.GeneratePocketMap; it fires when a pawn
completes the vanilla EnterPortal job (JobDriver_EnterPortal -> MapPortal.OnEntered ->
GetOtherMap -> GeneratePocketMap). Per sea:
  1. set the current map's world tile to the sea biome (Map.Biome reads TileInfo live),
  2. RM_DivingSettings.requireGravEngine=false for the run (no gravship on a quicktest),
  3. spawn a fresh RM_SeaDiveHatch beside a colonist (a hatch caches its pocket map, so one
     hatch per sea), order EnterPortal, tick until a new map appears,
  4. census every cell's terrain (jawa/get_terrain_batch, mapId) + every plant (list_things
     group=Plant on that map) and check the expected habitat terrains exist and carry plants.
Settings are restored at the end. Nothing here is a success claim until it prints PASS.
"""
import sys, json, time, collections
import os  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils"))
import rimbridge_client as rb  # noqa: E402
import proof_exit  # noqa: E402

SEAS = {
    # biome: (expected band terrains, tag-gated plants that should appear on them)
    "TheScald":    ("RM_TheScald",    ["RM_SeaFloorGround", "RM_ScaldMargin", "RM_ScaldWaterOceanShallow"], ["RM_Crowncarpet"]),
    "GreySea":     ("RM_GreySea",     ["RM_SeaFloorGround"], []),
    "TwilightSea": ("RM_TwilightSea", ["RM_SeaFloorGround"], []),
    "TheChill":    ("RM_TheChill",    ["RM_ChillIceBedrock", "RM_SolidPropane", "RM_TheChillDeep"],
                    ["RM_Slackwax", "RM_Ghostpane", "RM_Skyharp", "RM_Pitchpearl",
                     "RM_Eldspar", "RM_Tarspool", "RM_Stonewater", "RM_Fuselight", "RM_ChillStillbloom"]),
}
SETTINGS = "RimMandrake.DivingInteraction.RM_DivingSettings"

S = proof_exit.connect(timeout=300.0)
def call(n, **a):
    r = S.call(n, a) or {}
    if isinstance(r, dict) and r.get("content"):
        try: r = json.loads(r["content"][0]["text"])
        except Exception: pass
    return r if isinstance(r, dict) else {"raw": r}

def xz(pos):
    if isinstance(pos, dict):
        if pos.get("x") is not None: return int(pos["x"]), int(pos["z"])
        pos = pos.get("position")
    # list_pawns/list_things report {x, z}; some tools report IntVec3.ToString() "(x, y, z)".
    if isinstance(pos, dict): return int(pos.get("x", 0)), int(pos.get("z", 0))
    q = [int(v) for v in str(pos).strip("() ").split(",")]
    return q[0], q[-1]

def loaded_maps():
    # set_current_map refuses an unknown id and lists every loaded map - UNDER "details"
    # (JawaBenchTerrainTools.Fail(message, extra) -> {success, message, details}). Reading a
    # top-level "loadedMaps" returned {} every time, so the 2026-09-30 run reported "no pocket
    # map generated" x4 while Player.log showed maps 2-5 generated pocket=True
    # (SEA_DIVE_LIVE_ERRORS_1). An empty listing is a broken instrument, never "no maps".
    r = call("jawa/set_current_map", mapId=-987654)
    maps = (r.get("details") or {}).get("loadedMaps") or r.get("loadedMaps") or []
    if not maps:
        raise RuntimeError("loaded_maps(): no map listing in %r - instrument broken" % (r,))
    return {m["mapId"]: m for m in maps}

def terrain_census(map_id, sx, sz):
    c = collections.Counter(); read = 0
    for z0 in range(0, sz, 25):
        hh = min(25, sz - z0)
        r = call("jawa/get_terrain_batch", rects="0,%d,%d,%d" % (z0, sx, hh), mapId=map_id)
        read += r.get("cellsRead", 0) or 0
        for op in (r.get("ops") or "").split(";"):
            if ":" not in op: continue
            d, rect = op.rsplit(":", 1); q = rect.split(",")
            c[d] += int(q[2]) * int(q[3]) if len(q) == 4 else 1
    return c, read

home = call("jawa/map_info")
home_id, home_tile, home_biome = home.get("mapId") or home.get("uniqueID"), home.get("tile"), home.get("mapBiome")
print("home map", home_id, "tile", home_tile, "biome", home_biome)
old_req = call("jawa/mod_settings_field", typeName=SETTINGS, action="get", field="requireGravEngine").get("value")
old_bands = call("jawa/mod_settings_field", typeName=SETTINGS, action="get", field="seaFloorBandsEnabled").get("value")
print("settings before: requireGravEngine=%s seaFloorBandsEnabled=%s" % (old_req, old_bands))
if old_bands is None:
    sys.exit("FAIL: seaFloorBandsEnabled not readable - is the SEA_DIVE_FLOOR_TERRAIN_1 DLL deployed?")
# BRIDGE_PROOFS_W50_BLIND_LOG_AND_WRONG_MAP: an unchecked set left the hatch gated / bands off and read as a mod FAIL
for _f, _v in (("requireGravEngine", "false"), ("seaFloorBandsEnabled", "true")):
    _r = call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=_f, value=_v)
    if not _r.get("success"):
        proof_exit.could_not_look("could not set %s=%s: %s" % (_f, _v, json.dumps(_r)[:300]))

colonists = [p for p in ((lambda r: r.get("pawns") or r.get("results") or [])(call("jawa/list_pawns", faction="player"))) if not p.get("dead") and not p.get("downed")
             and p.get("intelligence") == "Humanlike"]   # a player-faction pet cannot take EnterPortal
wanted = sys.argv[1:] or list(SEAS)
verdicts = {}
try:
    for i, sea in enumerate(wanted):
        biome, expect_terr, expect_plants = SEAS[sea]
        print("\n=== %s (%s)" % (sea, biome))
        if i >= len(colonists):
            verdicts[sea] = "UNMEASURED (no free colonist)"; continue
        call("jawa/set_current_map", mapId=home_id)
        call("jawa/world_tile_set", tiles=str(home_tile), biome=biome); call("jawa/world_commit")
        hm = call("jawa/map_info")
        if hm.get("mapId") != home_id:   # a failed switch back would spawn the hatch on the last pocket map
            verdicts[sea] = "UNMEASURED (current map %s is not home %s)" % (hm.get("mapId"), home_id); continue
        if hm.get("mapBiome") != biome:
            verdicts[sea] = "UNMEASURED (parent map biome did not change)"; continue
        pawn = colonists[i]
        px, pz = (int(pawn["x"]), int(pawn["z"])) if pawn.get("x") is not None else xz(pawn)
        sp = call("jawa/spawn_batch", ops="RM_SeaDiveHatch:%d,%d" % (px + 2, pz))
        print("hatch spawn:", {k: sp.get(k) for k in ("success", "thingsPlaced", "failed")})
        hatches = [th for th in (call("jawa/list_things", defName="RM_SeaDiveHatch").get("things") or [])]
        # the hatch spawned on THAT cell this pass: an older hatch elsewhere caches its pocket map, so a failed
        # spawn must not fall back to the nearest one
        hatch = next((th for th in hatches if xz(th) == (px + 2, pz)), None)
        if not hatch:
            verdicts[sea] = "UNMEASURED (hatch did not spawn)"; continue
        before = loaded_maps()
        oj = call("jawa/ordered_job", pawnId=pawn.get("id"), jobDef="EnterPortal", targetAId=hatch.get("id"))
        print("EnterPortal:", {k: oj.get(k) for k in ("success", "accepted", "reason", "error")})
        new = {}
        for _ in range(20):
            call("rimworld/step_game_ticks", ticks=250, timeoutMs=120000)
            new = {k: v for k, v in loaded_maps().items() if k not in before}
            if new: break
        if not new:
            verdicts[sea] = "FAIL (no pocket map generated)"; continue
        mid, m = next(iter(new.items()))
        print("pocket map", mid, m)
        call("jawa/set_current_map", mapId=mid)
        mi = call("jawa/map_info"); sx, sz = mi.get("sizeX"), mi.get("sizeZ")
        if mi.get("mapId") != mid:   # list_things below reads the CURRENT map: on the home map it would census home plants
            verdicts[sea] = "UNMEASURED (set_current_map to pocket %s left map %s current)" % (mid, mi.get("mapId")); continue
        terr, read = terrain_census(mid, sx, sz)
        # SEADIVEPROOF_FIX_EXIT0_AND_BLIND_CENSUS: perDef counts every plant whatever the row cap, and a census
        # that did not read every cell is not evidence of an absent band.
        pl = call("jawa/list_things", group="Plant", limit=1)
        plants = collections.Counter(pl.get("perDef") or {})
        if not isinstance(pl.get("perDef"), dict) or read != (sx or 0) * (sz or 0):
            verdicts[sea] = "UNMEASURED (census read %s of %s cells; plant perDef %s)" % (
                read, (sx or 0) * (sz or 0), "present" if isinstance(pl.get("perDef"), dict) else "missing")
            continue
        # SEA_DIVE_LIVE_ERRORS_1: exactly one exit, and not standing in water (the Grey Sea
        # basin used to carve over it).
        exits = call("jawa/list_things", defName="RM_SeaDiveExit").get("things") or []
        exit_terr = []
        for ex in exits:
            ex_x, ex_z = xz(ex)
            tr = call("jawa/get_terrain_batch", rects="%d,%d,1,1" % (ex_x, ex_z), mapId=mid)
            exit_terr.append((tr.get("ops") or "").split(":")[0])
        print("exits", len(exits), "exit terrain", exit_terr)
        if not all(exit_terr):   # an unread exit cell cannot show it is NOT in brine
            verdicts[sea] = "UNMEASURED (exit cell terrain unread: %s)" % exit_terr; continue
        print("map biome", mi.get("mapBiome"), "size", sx, sz, "cellsRead", read)
        print("terrain:", json.dumps(dict(terr.most_common(20))))
        print("plants:", json.dumps(dict(plants.most_common(30))))
        missing_t = [x for x in expect_terr if terr.get(x, 0) == 0]
        missing_p = [x for x in expect_plants if plants.get(x, 0) == 0]
        # Sanity: the census must see the base floor, or it cannot see anything.
        if terr.get(expect_terr[0], 0) == 0:
            verdicts[sea] = "UNMEASURED (base floor %s not seen - census broken?)" % expect_terr[0]
        elif len(exits) != 1 or any("BrinePool" in t for t in exit_terr):
            verdicts[sea] = "FAIL (dive exit: %d found, terrain %s)" % (len(exits), exit_terr)
        elif missing_t:
            verdicts[sea] = "FAIL (band terrains absent: %s)" % missing_t
        elif expect_plants and sum(plants.get(x, 0) for x in expect_plants) == 0:
            verdicts[sea] = "FAIL (habitat present, no tag-gated plant grew)"
        else:
            verdicts[sea] = "PASS" + (" (not seen this roll: %s)" % missing_p if missing_p else "")
finally:
    call("jawa/set_current_map", mapId=home_id)
    if home_biome: call("jawa/world_tile_set", tiles=str(home_tile), biome=home_biome); call("jawa/world_commit")
    if old_req is not None:
        call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field="requireGravEngine", value=str(old_req).lower())
    call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field="seaFloorBandsEnabled", value=str(old_bands).lower())

print("\nVERDICTS:")
for k, v in verdicts.items():
    print("  %-12s %s" % (k, v))
# SEADIVEPROOF_FIX_EXIT0_AND_BLIND_CENSUS: the old script always exited 0 whatever the verdicts said.
# 0 = every sea asked for PASSed, 1 = any FAIL, 2 = no FAIL but something UNMEASURED.
vals = [verdicts.get(sea, "UNMEASURED (not run)") for sea in wanted]
sys.exit(0 if vals and all(v.startswith("PASS") for v in vals) else 1 if any(v.startswith("FAIL") for v in vals) else 2)
