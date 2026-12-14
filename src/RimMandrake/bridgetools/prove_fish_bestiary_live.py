"""FISH_BESTIARY_BUILD_1 -- live fishing-pass re-verification.

Waves 1-5 of this item deferred a live bridge quicktest five times; the
2026-09-18 live-verification pass finally ran one and found:
  - Scald: FAIL, root-caused to SCALD_MECHANICS_1's own owed cove-painting
    (RM_ScaldMargin never placed on the live planet). Not this item's own
    defect.
  - Wasteland/Cracked Lands/Weeping Stones/Greentide: UNABLE TO VERIFY --
    every generated map anywhere came back with ZERO water terrain, root
    caused separately to QUICKTEST_RIVER_WATER_MISSING_1 (FlowWorks'
    generated compat patch wrote a lowercase `<viscosityClass>water</...>`
    that a case-sensitive Enum.Parse threw on, discarding 9 vanilla water
    TerrainDefs and nulling every land BiomeDef's water fields).

That bug is now CLOSED (`fe3b2be2c`), live-reverified on the campaign world
(RM_Greentide tile 8501: check A+B both pass, 9629 water-family cells).
This script re-runs the SAME live fishing/mining pass across the waters that
were UNABLE TO VERIFY, now that the blocker is gone, plus a Twilight spot
check (TWILIGHT_DEEP_WATER_LAYER_1 closed 2026-09-20, hold lifted, deployed,
owed one restart + live check per this item's own 2026-09-20 correction).
Scald is intentionally NOT re-tested here -- its blocker (the cove) is
unchanged and belongs to SCALD_MECHANICS_1, not this item.

SEA_FLOOR_AND_CATCH_PASS_1 A2 (2026-11-26): the four seas are "shore" rows
(Twilight Scald Grey Chill). Each reads the sea's own shore water (its
RM_SeaShoreExtension terrains, or vanilla ocean) and its own fishTypes.
Exit 0 every label PASS, 1 a label measured FAIL, 2 a label could not be
measured (a sea with no land tile beside it on this planet: expected before
the planet paint). Offline half: selftest_prove_fish_bestiary_shore.py.

Run against a live bridge (python.exe, not python3 -- WSL cannot reach the
bridge's Windows-loopback socket). Creates a Settlement + map per water
tested and removes both afterward -- nothing kept.
"""
_RM_ROOT = __import__("pathlib").Path(__file__).resolve().parents[3]  # repo root, derived (not hardcoded)
import json
import os
import sys

sys.path.insert(0, str(_RM_ROOT / 'src' / 'RimMandrake' / 'Utils'))
import rimbridge_client as rb  # noqa: E402

FISHING_DESIGNATOR = "architect-designator:zone:highlight-designator-zoneadd-fishing"

# (label, biome defName, candidate tiles, mode)
#   mode "fish"  -> look for water, try a Fishing-zone placement
#   mode "brine" -> look for RM_WastesBrine* terrain + list_things for deposits
WATERS = [
    ("Greentide",     "RM_Greentide",     [256, 635, 776, 781, 1174], "fish"),
    ("Cracked Lands", "RM_FloodedCanyon",  [9225, 14, 20, 107, 110],   "fish"),
    ("Weeping Stones","RM_WeepingStones", [7344, 10, 83, 142, 144],   "fish"),
    ("Wasteland",     "RM_Wastes",     [224, 0, 23, 36, 47],       "brine"),
    # The sea tile itself is impassable and canBuildBase false (its generated map is 100% deep brine, where vanilla
    # refuses a fishing zone: Designator_ZoneAdd_Fishing needs a passable cell). Its catch is fished FROM THE SHORE: a land
    # tile beside the sea, whose salt water SeaShores' SetFishTypes postfix stocks from the sea's own table. So Twilight
    # is a "shore" row: tiles are found from the live grid, not listed.
    # SEA_FLOOR_AND_CATCH_PASS_1 A2: every sea's shore, the same way.
    ("Twilight",      "RM_TwilightSea",   [],                          "shore"),
    ("Scald",         "RM_TheScald",      [],                          "shore"),
    ("Grey",          "RM_GreySea",       [],                          "shore"),
    ("Chill",         "RM_TheChill",      [],                          "shore"),
]
SHORE_SEAS = {label: (biome,) for label, biome, _, mode in WATERS if mode == "shore"}
SEA_DEFS = _RM_ROOT / "src" / "RimMandrake" / "TerminalBiomes" / "Defs" / "BiomeDefs"
VANILLA_SEA_WATER = ("WaterOceanShallow", "WaterOceanDeep")


def connect():
    host, port, token = rb.resolve_endpoint()
    s = rb.RimBridge(host=host, port=port, token=token, timeout=900.0)
    s.connect()
    return s


def make_caller(s):
    def call(tool, **params):
        r = s.call(tool, params) or {}
        if isinstance(r, dict) and r.get("content"):
            try:
                r = json.loads(r["content"][0]["text"])
            except Exception:
                pass
        if isinstance(r, dict):
            r.pop("operation", None)
        return r
    return call


def scan_map(call, map_id, size_x, size_z):
    """Full-coverage terrain census -> {terrain: [(x,z,w,h), ...]}."""
    runs, read = {}, 0
    for z0 in range(0, size_z, 25):
        h = min(25, size_z - z0)
        r = call("jawa/get_terrain_batch", rects=f"0,{z0},{size_x},{h}", mapId=map_id)
        read += r.get("cellsRead", 0)
        for run in (r.get("ops") or "").split(";"):
            if ":" not in run:
                continue
            name, spec = run.rsplit(":", 1)
            try:
                x, z, w, hh = [int(v) for v in spec.split(",")]
            except ValueError:
                continue
            runs.setdefault(name, []).append((x, z, w, hh))
    expected = size_x * size_z
    if read != expected:
        print(f"    COVERAGE GAP: read {read} of {expected} cells -- result void.")
        return None
    return runs


def fresh_current(call, gen):
    """BRIDGE_PROOFS_W50_BLIND_LOG_AND_WRONG_MAP: map_zones, list_things and jawa/fishing read the CURRENT map. A
    failed switch left the home map current (its own Fishing zone read as 'placed'), and a tile that already had a
    map brought its zones along. Returns the map id once it is a NEW map and the current one, else None."""
    if gen.get("wasAlreadyGenerated"):
        print("    tile already had a map (not a fresh generation) -- result void, nothing removed")
        return None
    map_id = gen.get("mapId")
    call("jawa/set_current_map", mapId=map_id)
    cur = call("jawa/map_info").get("mapId")
    if map_id is None or cur != map_id:
        print(f"    current map is {cur}, not the generated {map_id} -- result void")
        return None
    return map_id


def cleanup(call, tile):
    objs = call("jawa/world_objects_get", tiles=str(tile))
    for o in objs.get("objects", []):
        if o.get("isSettlement"):
            call("jawa/settlement_remove", mode="settlement",
                 settlementId=o["id"], force=True)
    left = call("jawa/world_objects_get", tiles=str(tile))
    ids = [str(o["id"]) for o in left.get("objects", [])]
    if ids:
        call("jawa/world_objects_remove", ids=",".join(ids))


def try_tile(call, label, biome, tile, mode):
    mut = call("jawa/world_mutators_get", tiles=str(tile))
    rows = mut.get("tiles") or []
    if not rows:
        print(f"  tile {tile}: no such tile, skip")
        return None
    actual_biome = rows[0].get("biome")
    names = [m.get("def") for m in (rows[0].get("mutators") or [])]
    print(f"  tile {tile}: biome={actual_biome} mutators={names}")
    if actual_biome != biome:
        print(f"    biome mismatch (expected {biome}), skip")
        return None

    gen = call("jawa/world_tile_map_generate", tile=tile, suggestedMapParent="Settlement")
    if not gen.get("success"):
        print("    generate FAILED:", json.dumps(gen)[:300])
        return None
    map_id = fresh_current(call, gen)
    if map_id is None:
        if not gen.get("wasAlreadyGenerated"):
            cleanup(call, tile)   # ours, but unusable: still removed
        return None
    try:
        runs = scan_map(call, map_id, gen["mapSize"]["x"], gen["mapSize"]["z"])
        if runs is None:
            return None
        water = {k: v for k, v in runs.items()
                 if any(t in k.lower() for t in ("water", "brine", "ocean"))}
        total_water_cells = sum(w * h for spans in water.values() for (_, _, w, h) in spans)
        print(f"    {len(runs)} distinct terrains; water-family: "
              f"{ {k: len(v) for k, v in water.items()} }, total water cells={total_water_cells}")
        if not water:
            print("    VERDICT: ZERO WATER on this tile")
            return {"tile": tile, "water": False}

        if mode == "brine":
            # FISHBESTIARY_FIX_BRINE_DEPOSITS_UNSEEN: list_things rows carry "def", never "defName", so the old
            # row filter counted 0 deposits on every map. perDef counts EVERY match whatever the row cap.
            things = call("jawa/list_things", limit=1)  # current map: set_current_map above
            per_def = things.get("perDef")
            if not isinstance(per_def, dict) or not things.get("scanned"):
                print("    list_things gave no perDef/scanned -- result void:", json.dumps(things)[:300])
                return None
            deposits = {k: v for k, v in per_def.items() if str(k).startswith("RUT_BrineDeposit_")}
            print(f"    scanned {things.get('scanned')} things; RUT_BrineDeposit_* found: {deposits}")
            return {"tile": tile, "water": True, "deposits": sum(deposits.values())}

        # mode == "fish": find a shallow water run and try a Fishing zone there
        shallow_runs = []
        for name, spans in water.items():
            if "shallow" in name.lower():
                shallow_runs.extend((name, s) for s in spans)
        target_pool = shallow_runs or [(n, s) for n, spans in water.items() for s in spans]
        placed = False
        attempt_note = ""
        for name, (x, z, w, h) in target_pool[:5]:
            rw, rh = min(w, 3), min(h, 3)
            r = call("rimworld/apply_architect_designator",
                     designatorId=FISHING_DESIGNATOR,
                     x=x, z=z, width=rw, height=rh, keepSelected=False)
            ok = bool(r.get("success"))
            if ok:   # the designator's success is the call's, not the zone's: read the zone back before believing it
                zs = call("jawa/map_zones", action="listZones")
                ok = any("fish" in str(zz.get("type", "")).lower() and (zz.get("cells") or 0) > 0
                         for zz in (zs.get("zones") or []) if isinstance(zz, dict))
                if not ok:
                    r = {"success": False, "message": "designator said success but no Fishing zone with cells exists: "
                         + json.dumps(zs)[:200]}
            print(f"    Fishing-zone attempt on {name} @({x},{z},{rw}x{rh}): "
                  f"{'OK' if ok else 'REJECTED'} {'' if ok else (r.get('message') or r.get('error') or json.dumps(r)[-300:])}")
            if ok:
                placed = True
                break
            attempt_note = json.dumps(r)[:200]
        print("    VERDICT:", "FISHING ZONE PLACED" if placed else "REJECTED on every water run tried")
        return {"tile": tile, "water": True, "fishing_zone": placed, "note": attempt_note}
    finally:
        cleanup(call, tile)


def sea_def(biome, defs_dir=None):
    """The shipped BiomeDef element of `biome` (parsed, not grepped), or None."""
    import xml.etree.ElementTree as ET
    for f in sorted((defs_dir or SEA_DEFS).glob("*.xml")):
        for d in ET.parse(str(f)).getroot().findall("BiomeDef"):
            if d.findtext("defName") == biome:
                return d
    return None


def sea_catches(label, defs_dir=None):
    """The sea's catch defNames, read from the shipped RM_ BiomeDef."""
    d = sea_def(SHORE_SEAS[label][0], defs_dir)
    ft = d.find("fishTypes") if d is not None else None
    names = set()
    for band in (ft if ft is not None else []):
        names.update(c.tag for c in band)
    names.discard("rareCatchesSetMaker")
    return names


def sea_shore_water(label, defs_dir=None):
    """The water terrains SeaShores lays on a shore map beside this sea, shallow first: the sea's RM_SeaShoreExtension
    shallowTerrain/deepTerrain, or vanilla ocean water when the extension sets none (RM_TwilightSea)."""
    d = sea_def(SHORE_SEAS[label][0], defs_dir)
    ext = None
    for li in (d.find("modExtensions") if d is not None and d.find("modExtensions") is not None else []):
        if li.get("Class", "").endswith("RM_SeaShoreExtension"):
            ext = li
    named = [ext.findtext(k).strip() for k in ("shallowTerrain", "deepTerrain") if ext is not None and ext.findtext(k)]
    return tuple(named) or VANILLA_SEA_WATER


def shore_tiles(call, seas, limit=5):
    """Land tiles with a sea neighbour, from the live grid (world_tile_export + world_neighbors, written under the
    agent data root -- this runs under python.exe, so one path serves the bridge and this reader)."""
    import csv
    from rmpaths import rm_path
    d = rm_path("scratch", "fish_shore")
    os.makedirs(str(d), exist_ok=True)
    tcsv, ncsv = str(d / "tiles.csv"), str(d / "neighbors.csv")
    e = call("jawa/world_tile_export", path=tcsv, format="csv", extended=True)
    n = call("jawa/world_neighbors", path=ncsv)
    if not (e.get("success") and n.get("success")):
        print("    world export FAILED:", json.dumps(e)[:200], json.dumps(n)[:200])
        return []
    biome, water = {}, {}
    with open(e.get("path") or tcsv, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            biome[int(r["tile"])] = r["biome"]
            # WriteTileCsv writes 0/1, never True/False: comparing to "true" marked every ocean tile as land, so
            # "shore" tiles were open water beside the sea (BRIDGE_PROOFS_W50_BLIND_LOG_AND_WRONG_MAP)
            wc = str(r.get("waterCovered")).strip().lower()
            if wc not in ("0", "1", "true", "false"):
                raise SystemExit("UNMEASURED: world_tile_export waterCovered=%r is not 0/1" % wc)
            water[int(r["tile"])] = wc in ("1", "true")
    out = []
    with open(n.get("path") or ncsv, newline="", encoding="utf-8") as f:
        rd = csv.reader(f)
        next(rd)
        for r in rd:
            if not r or not r[0].strip().isdigit():
                continue
            t = int(r[0])
            if biome.get(t) in seas or water.get(t, True):
                continue
            nb = [int(v) for c in r[1:] for v in c.replace(";", " ").split() if v.lstrip("-").isdigit() and int(v) >= 0]
            if any(biome.get(x) in seas for x in nb):
                out.append(t)
                if len(out) >= limit:
                    break
    print(f"  shore tiles beside {sorted(seas)}: {out}")
    return out


def try_shore(call, label, tile):
    """Generate the shore tile's map, read the salt-water body's fish, and judge it against the sea's own table."""
    want = sea_catches(label)
    water = sea_shore_water(label)
    gen = call("jawa/world_tile_map_generate", tile=tile, suggestedMapParent="Settlement")
    if not gen.get("success"):
        print("    generate FAILED:", json.dumps(gen)[:300])
        return None
    map_id = fresh_current(call, gen)
    if map_id is None:
        if not gen.get("wasAlreadyGenerated"):
            cleanup(call, tile)   # ours, but unusable: still removed
        return None
    try:
        runs = scan_map(call, map_id, gen["mapSize"]["x"], gen["mapSize"]["z"])
        if runs is None:
            return None
        sea = [(k, sp) for t in water for k, v in runs.items() if k == t for sp in v]   # shallow first
        if not sea:
            print("    VERDICT: no sea water (%s) on this shore map (SITE)" % "/".join(water))
            return {"tile": tile, "water": False}
        name, (x, z, w, h) = sea[0]
        fr = call("jawa/fishing", action="read", x=x, z=z)
        body = fr.get("body") if isinstance(fr.get("body"), dict) else {}
        return shore_reading(tile, name, x, z, body, want)
    finally:
        cleanup(call, tile)


def shore_reading(tile, name, x, z, body, want):
    """One shore water's verdict. No body, or a body whose fish roll came up empty, is no reading: UNMEASURED with its
    reason, which exits 2 and lets the next shore tile be tried (bridge code review 2026-12-13,
    exit-one-fish-bestiary-unmeasured-shore: it exited 1, a FAIL of the sea's catch)."""
    got = set(str(f) for f in (body.get("commonFish") or []) + (body.get("uncommonFish") or []))
    hit = sorted(got & want)
    verdict = "PASS" if hit else ("UNMEASURED" if not body.get("hasBody") or not body.get("hasFish") else "FAIL")
    print(f"    {name} @({x},{z}) body={json.dumps(body)[:300]}")
    print(f"    VERDICT: {verdict} (sea catches on the shore: {hit or 'none'}; want any of {sorted(want)})")
    r = {"tile": tile, "water": True, "verdict": verdict, "catches": hit, "body": body}
    if verdict == "UNMEASURED":
        r["unmeasured"] = "the water at (%d,%d) has %s" % (x, z, "no fish body" if not body.get("hasBody") else "no fish")
    return r


def keep_reading(kept, r):
    """-> (the reading to keep, whether to try the next tile). A measured water ends the search; a water that could not
    be read is kept over a dry tile, and the next tile is tried."""
    if r and r.get("water") and "unmeasured" not in r:
        return r, False
    if r and r.get("water") or not (kept and kept.get("water")):
        return r, True
    return kept, True


def check_biome_defs(call):
    """Cheap live-def check: does each BiomeDef actually carry maxFishPopulation
    and fishTypes right now, independent of any map generation?"""
    print("=== live BiomeDef fishTypes check ===")
    names = [b for _, b, _, _ in WATERS]
    r = call("jawa/get_defs", defs=";".join("BiomeDef/" + n for n in names),
              fields="defName,maxFishPopulation,fishTypes", limit=len(names) + 5)
    for d in r.get("defs", []):
        f = d.get("fields") or {}
        print(f"  {d.get('defName')}: maxFishPopulation={f.get('maxFishPopulation')} "
              f"fishTypes={'set' if f.get('fishTypes') else 'EMPTY/unset'}")
    return r


def main():
    call = make_caller(connect())
    check_biome_defs(call)
    results = {}
    only = set(sys.argv[1:])  # optional: run just these labels
    for label, biome, tiles, mode in WATERS:
        if only and label not in only:
            continue
        print(f"\n=== {label} ({biome}, mode={mode}) ===")
        result = None
        if mode == "shore":
            tiles = shore_tiles(call, set(SHORE_SEAS[label]))
            if not tiles:   # a sea with 0 tiles before the planet paint is expected, not a defect: no reading
                results[label] = {"unmeasured": "no land tile beside %s on this planet" % biome}
                continue
        for tile in tiles:
            result, more = keep_reading(result, try_shore(call, label, tile) if mode == "shore"
                                        else try_tile(call, label, biome, tile, mode))
            if not more:
                break
        results[label] = result
    print("\n=== SUMMARY ===")
    for label, r in results.items():
        print(f"  {label}: {r} -> {'UNMEASURED' if r is None or 'unmeasured' in r else 'PASS' if passed(r) else 'FAIL'}")
    return results


def exit_code(res):
    """0 every label PASS; 1 a label measured and failed; 2 nothing failed but a label could not be measured."""
    if not res:
        return 2
    if any(r is not None and "unmeasured" not in r and not passed(r) for r in res.values()):
        return 1
    return 0 if all(passed(r) for r in res.values()) else 2


def passed(r):
    """FISHBESTIARY_FIX_BRINE_DEPOSITS_UNSEEN: one label's verdict. The old exit was 0 whenever any label ran,
    even with every water rejected or void."""
    if not r or not r.get("water"):
        return False
    if "verdict" in r:
        return r["verdict"] == "PASS"
    if "deposits" in r:
        return r["deposits"] > 0
    return bool(r.get("fishing_zone"))


if __name__ == "__main__":
    res = main()
    sys.exit(exit_code(res))
