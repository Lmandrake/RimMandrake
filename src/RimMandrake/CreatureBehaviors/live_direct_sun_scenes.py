#!/usr/bin/env python3
"""The in-game scenes of Direct Sun 0.1.0 (design/concepts/DirectSun/scenes.json; item
RIMMANDRAKE_SCRIPT_DIRECT_SUN_SCENES_EACH_WITH_ITS_FOIL). One modcheck chain per scene, named by the scene's entry point;
each chain asserts its start state, acts, reads its expectation and runs its control (the foil) in the same pass.

Written in the first offline-build batch (RIMMANDRAKE_AUTOBUILD_DIRECTSUN_THIRTYONE_BARS_LEFT, 2026-12-05) and NOT RUN in
a game yet: the scenes run in the one live pass of the landed live plan (design/concepts/DirectSun/version/live_plan.md),
after the build and every offline test. Later batches add the other scenes of scenes.json to this module.

Scenes here (each scene's row in scenes.json is its contract; the bar it decides is in tree.json):
  scene_cover_at_two_heights  cover_takes_sun, inv_cover     a roof, a shade tent and a worn parasol on two tiles of E
                                                             high and low; the tent colonist walks out; foil: the open
                                                             colonist and the parasol row off.
  scene_settings_each_off     switches_off_cleanly, inv_settings, inv_decoy_tarp, inv_mirage, inv_shade_haze
                                                             each row off in turn: its own part goes at the next rebuild,
                                                             the parts it does not own stay; every row off for a day with
                                                             no error; decoy and smoke haze off as shipped, the tarp out of
                                                             the build menu; foil: each part read before its row moves.
  scene_forest_floor          crowns_shade_ground, inv_tree_crowns
                                                             a generated dense forest under a high sun: most of a stand's
                                                             floor is crown shade, a clearing's centre is sun, a colonist's
                                                             walk; foil: treeCanopyShadeEnabled off.
  scene_animals_dash          animals_dash_shade, inv_shade_hop
                                                             a wild herd between two shade patches under a hot high sun,
                                                             a forest herd, and the same herd under a gentle sun; foil:
                                                             shadeHopEnabled off, and the gentle sun.
  scene_colonist_shade_path   colonists_keep_to_shade, inv_sun_pathing
                                                             an undrafted colonist walks beside a roofed strip, a drafted
                                                             one walks straight; foil: sunPathingEnabled off.

Outcomes. A component reads PASS, FAIL (the mod did something else than its bar says) or UNMEASURED (the start state
did not hold, a read came back empty, or the opportunity never came: COULD NOT LOOK, never a pass). On an empty game
(scene_empty_game.py: every bridge call a bare success) every component reads UNMEASURED.

Numbers. Each number that decides says where it comes from beside it: a bar's words, a scene's row, or the shipped code.

Run on the machine that hosts the game, with that game's environment, on the Direct Sun small list
(design/concepts/DirectSun/version/small_list.json) and a fixed-sun world (tier direct_sun_fixed), a quicktest game loaded:
    eval "$(python3 src/RimMandrake/Utils/game_instance.py env ArchSmall)"
    python3 src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py <scene_name> [...]
Exit 0 every component PASS, 1 any FAIL, 2 otherwise (UNMEASURED: the cause is printed). Each chain writes its components
to design/concepts/DirectSun/version/in_game/<scene_name>.json; record the run with `maturation.py live-row`.
"""
import csv
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
UTILS = os.path.join(ROOT, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import live_direct_sun_angle as A   # noqa: E402  the shared staging tools (shadegrid_read, adult colonists, the sky lock)

try:
    from modcheck import Suite, ExpectationFailed
except ImportError:     # a reader with no modcheck on its path still imports the helpers
    Suite = None

    class ExpectationFailed(Exception):
        pass

SETTINGS = "RimMandrake.CreatureBehaviors.RM_CreatureBehaviorsSettings"
SMALL_LIST = os.path.join(ROOT, "design", "concepts", "DirectSun", "version", "small_list.json")
OUT_DIR = os.path.join(ROOT, "design", "concepts", "DirectSun", "version", "in_game")
RECOMPUTE = A.RECOMPUTE      # the shade grid rebuilds every 2000 ticks (RM_MapComponent_ShadeGrid); a row of the Direct Sun
                             # group acts at that rebuild (its scope tag reads [next pulse])
MAP_SIZE = 120               # a generated test map: big enough for a 21-cell site and a forest stand, quick to generate
FORBIDDEN = A.FORBIDDEN + ("RM_ShadeHop", "RM_TreeCrown", "RM_FalseShade", "RM_ShadeGear", "RM_ShadeOverlay",
                           "RimMandrake.CreatureBehaviors")
# The sun bands of the scenes (scenes.json and tree.json): "E high (above 60 degrees)" and "E low (below 20 degrees)"
# (sc_crown_disc_and_felling); a low tile above 8 degrees keeps a sun of 55 x sin 8 = 7.7 C to compare covers against.
# A gentle sun (animals_dash_shade, "under a gentle sun near the terminator"): below 10 degrees, 55 x sin 10 = 9.6 C.
E_HIGH = (60.0, 89.0)
E_LOW = (8.0, 20.0)
E_GENTLE = (2.0, 10.0)
E_MID = (25.0, 45.0)         # the settings camp: lees two to four cells long behind a wall (cot 25 = 2.1, cot 45 = 1)


# The class a component's judge knows: `modcheck.suite` and the bare `suite` that `modcheck` imports are two module
# objects with two ExpectationFailed classes, and the judge tells UNMEASURED from FAIL by the class. bind(t) takes the one
# of the module that made `t`.
_EF = [ExpectationFailed]


def bind(t):
    """-> t.session, after taking the ExpectationFailed of the module that judges t's components."""
    mod = sys.modules.get(type(t).__module__)
    _EF[0] = getattr(mod, "ExpectationFailed", None) or ExpectationFailed
    return t.session


def _is_expectation(e):
    return any(k.__name__ == "ExpectationFailed" for k in type(e).__mro__)


def unmeasured(why):
    raise _EF[0]("UNMEASURED: " + why)


def need(cond, why):
    if not cond:
        unmeasured(why)


def fail(why):
    raise _EF[0](why)


def call(s, tool, **kw):
    r = s.call(tool, **kw)
    return r if isinstance(r, dict) else {}


def looked(fn, *a, **kw):
    """Runs a live_direct_sun_angle tool; its CouldNotLook is this scene's UNMEASURED."""
    try:
        return fn(*a, **kw)
    except A.CouldNotLook as e:
        unmeasured(str(e))


def num(x):
    try:
        v = A.fnum(x)
    except (TypeError, ValueError):
        return None
    return v if not math.isnan(v) else None


# ---- the start state ----

def assert_small_list(s):
    """Every package of the Direct Sun small list is running (all five expansions among them)."""
    with open(SMALL_LIST, encoding="utf-8") as f:
        want = [p.lower() for p in json.load(f)["packages"]]
    r = call(s, "jawa/running_mods", details=False, assembly="")
    body = r.get("result") if isinstance(r.get("result"), dict) else r
    ids = body.get("packageIds")
    need(isinstance(ids, list) and ids, "jawa/running_mods gave no package list: %s" % json.dumps(r)[:200])
    have = {str(x).lower() for x in ids}
    missing = [p for p in want if p not in have]
    need(not missing, "the Direct Sun small list is not loaded: missing %s" % missing)
    return len(have)


def sun(s, cells=()):
    """-> (the shadegrid_read reply, {(x, z): cell row})."""
    return A.shade(s, list(cells))


def assert_fixed_sun(s, band=None):
    """A fixed-sun world: directional true and E above 0 (and inside `band` when given). -> (E, (dx, dz))."""
    g, _ = sun(s)
    sg = g.get("shadeGrid") or {}
    e = num(sg.get("sunElevationDegrees"))
    need(g.get("sunHeatActive") and sg.get("isDirectional") and e is not None and e > 0,
         "no fixed sun on this map: sunHeatActive %s, directional %s, E %s" % (
             g.get("sunHeatActive"), sg.get("isDirectional"), sg.get("sunElevationDegrees")))
    if band:
        need(band[0] <= e <= band[1], "the map's E %.1f is outside %s" % (e, band))
    return e, (num(sg.get("shadowDirX")) or 0.0, num(sg.get("shadowDirZ")) or 0.0)


def assert_defaults(s, fields):
    """Every named Direct Sun row reads its shipped default. -> the values read."""
    r = call(s, "jawa/mod_settings_fields", typeName=SETTINGS, fields=",".join(fields))
    vals = r.get("values") or {}
    need(all(f in vals for f in fields), "cannot read the Direct Sun rows: %s" % json.dumps(r)[:240])
    return vals


def set_rows(t, **values):
    """Writes rows for this chain (Suite.chain writes each back at its end); a write that does not take is UNMEASURED."""
    try:
        t.set_setting(SETTINGS, {k: ("true" if v is True else "false" if v is False else v) for k, v in values.items()})
    except Exception as e:  # noqa: BLE001  the judge's own ExpectationFailed, whichever module made it
        if not _is_expectation(e):
            raise
        unmeasured("a settings write did not take: %s" % e)


# ---- the map: a tile whose sun stands in a band ----

def _win(path):
    """A Windows path the game wrote, read from here: as is, or through /mnt/<drive> under WSL."""
    if os.path.isfile(path):
        return path
    if len(path) > 2 and path[1] == ":":
        p = "/mnt/%s/%s" % (path[0].lower(), path[3:].replace("\\", "/"))
        if os.path.isfile(p):
            return p
    return None


def tile_in_band(s, band, avoid=()):
    """-> a land tile whose sun elevation lies in band, nearest the band's middle. E = 90 - the arc from the tile to the
    planet's substellar point (RM_PlanetSunGeometry.TrySunAt); used only to choose the tile: the map's own E is read
    after it is generated (assert_fixed_sun)."""
    looked(A.static, s, "RimMandrake.CreatureBehaviors.RM_PlanetSunGeometry", "get_Loaded")   # resolves the lazy fields
    r = call(s, "jawa/read_paths", reads=json.dumps([
        {"of": "static:RimMandrake.CreatureBehaviors.RM_PlanetSunGeometry", "path": "substellarLat"},
        {"of": "static:RimMandrake.CreatureBehaviors.RM_PlanetSunGeometry", "path": "substellarLon"}]))
    v = r.get("values") or []
    need(len(v) == 2 and all(x.get("state") == "ok" for x in v), "cannot read the substellar point: %s" % json.dumps(r)[:200])
    slat, slon = (math.radians(num(x.get("v"))) for x in v)
    ex = call(s, "jawa/world_tile_export")
    path = _win(str(ex.get("path") or ""))
    need(path, "jawa/world_tile_export wrote no file this script can read: %s" % json.dumps(ex)[:200])
    mid, best = (band[0] + band[1]) / 2.0, None
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            try:
                tid, lat, lon = int(row["index"]), math.radians(float(row["latitude"])), math.radians(float(row["longitude"]))
            except (KeyError, ValueError):
                continue
            if tid in avoid or "ocean" in str(row.get("biome", "")).lower() or "lake" in str(row.get("biome", "")).lower():
                continue
            c = math.sin(lat) * math.sin(slat) + math.cos(lat) * math.cos(slat) * math.cos(lon - slon)
            e = 90.0 - math.degrees(math.acos(max(-1.0, min(1.0, c))))
            if band[0] + 1 <= e <= band[1] - 1 and (best is None or abs(e - mid) < best[0]):
                best = (abs(e - mid), tid, e)
    need(best, "no land tile with the sun between %s degrees" % (band,))
    return best[1], best[2]


def map_at(s, band, biome, hilliness="Flat", avoid=()):
    """Generates a test map of `biome` on a tile whose E lies in band and makes it current. -> map_info."""
    tile, _ = tile_in_band(s, band, avoid)
    w = call(s, "jawa/world_tile_set", tiles=str(tile), biome=biome, hilliness=hilliness)
    call(s, "jawa/world_commit")
    g = call(s, "jawa/world_tile_map_generate", tile=tile, sizeX=MAP_SIZE, sizeZ=MAP_SIZE, biome=biome)
    need(w.get("success") and g.get("success") and g.get("mapId") is not None,
         "a %s map on tile %s: tile_set %s, generate %s" % (biome, tile, w.get("success"), json.dumps(g)[:200]))
    call(s, "jawa/set_current_map", mapId=g["mapId"])
    mi = call(s, "jawa/map_info")
    need(mi.get("tile") == tile, "the current map is not the generated one (tile %s, want %s)" % (mi.get("tile"), tile))
    return mi


def adult(s, c, apparel_off=True):
    pid = looked(A.adult_colonist, s, c)
    if apparel_off:     # a random colonist's hat or cloak would change its own sun load
        call(s, "jawa/pawn_gear", pawn=pid, action="clear", clearWhat="apparel")
    return pid


def offset(s, pid):
    return num(looked(A.static, s, "RimMandrake.CreatureBehaviors.RM_SunHeatPatches", "SunOffsetFor", "%s|current" % pid))


def open_cells(s, cells):
    """-> the cells that read no shade and no cause (open sun)."""
    _, rows = sun(s, cells)
    return [c for c in cells if c in rows and not (rows[c].get("shade") or rows[c].get("cause"))]


def where(s, pid):
    r = call(s, "jawa/pawn_census", ids=pid, limit=5)
    for p in r.get("pawns") or []:
        if p.get("x") is not None:
            return (int(p["x"]), int(p["z"]))
    return None


def walk_trace(s, pid, dest, drafted, ticks=1500, step=6):
    """Orders pid to walk to dest (drafted or not) and samples its cell every `step` ticks (a colonist crosses a cell in
    about 13 ticks at walking speed, so no cell is missed). -> the list of distinct cells walked, in order."""
    call(s, "jawa/set_draft", pawnId=pid, drafted=bool(drafted))
    o = call(s, "jawa/order_pawn", pawnId=pid, x=dest[0], z=dest[1], draft=bool(drafted), waitTicks=1)
    need(o.get("success") is not None or o.get("pawns"), "order_pawn gave no answer: %s" % json.dumps(o)[:200])
    cells, left = [], ticks
    while left > 0:
        looked(A.advance, s, step)
        left -= step
        c = where(s, pid)
        if c and (not cells or cells[-1] != c):
            cells.append(c)
        if c == tuple(dest):
            break
    return cells


def log_base(s):
    return looked(A.log_seq, s)


def log_errors(s, base):
    lg = call(s, "rimbridge/list_logs", afterSequence=base, limit=1000, minimumLevel="error")
    logs = lg.get("logs")
    need(isinstance(logs, list), "rimbridge/list_logs gave no journal: %s" % json.dumps(lg)[:200])
    return [str(x.get("Message", ""))[:300] for x in logs if any(f in str(x.get("Message", "")) for f in FORBIDDEN)]


def write_result(name, t):
    rows = [dict(name=c.name, verdict=c.verdict, detail=str(c.detail)[:600],
                 evidence=[e for e in c.evidence][-12:]) for c in t.components]
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, name + ".json"), "w", encoding="utf-8") as f:
        json.dump({"scene": name, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "components": rows}, f,
                  indent=1, default=str)


# ---- scene_cover_at_two_heights ----

FAR_LESS = 0.5   # cover_takes_sun "far less than the colonist beside it": at most half the open colonist's sun
SAME = 0.05      # "reads the open offset": within 5 % of it (two stripped adults of body size 1 feel the same sun)


def stage_cover(s, e_band):
    """On a fresh Desert map at a tile in e_band: a roofed cell (a wall holds the roof), a shade tent and four stripped
    adult colonists (open, roof, tent, parasol worn). -> dict of cells, pawn ids and E."""
    map_at(s, e_band, "Desert")
    looked(A.hold_sky_clear, s, "cover")
    e, sdir = assert_fixed_sun(s, e_band)
    mi = call(s, "jawa/map_info")
    cx, cz = looked(A.find_site, s, (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE))   # lays Soil: no glare
    cells = {"open": (cx - 8, cz - 2), "parasol": (cx - 8, cz + 3), "roof": (cx + 7, cz - 6), "tent": (cx - 1, cz + 7),
             "out": (cx - 3, cz - 6)}
    b = call(s, "jawa/build_batch", ops="Wall:%d,%d" % (cx + 7, cz - 7), stuff="Steel", faction="player")
    t = call(s, "jawa/build_batch", ops="RM_ShadeTent:%d,%d" % cells["tent"], stuff="Cloth", faction="player")
    r = call(s, "jawa/set_roof_batch", ops="RoofConstructed:%d,%d,1,1" % cells["roof"])
    need(b.get("success") and t.get("success") and r.get("success"),
         "staging refused: wall %s, tent %s, roof %s" % (b.get("success"), t.get("success"), r.get("success")))
    looked(A.advance, s, RECOMPUTE)
    free = open_cells(s, [cells["open"], cells["parasol"], cells["out"]])
    need(len(free) == 3, "the open, parasol and walk-out cells are not all open sun after staging: %s open" % free)
    pids = {k: adult(s, cells[k]) for k in ("open", "roof", "tent", "parasol")}
    w = call(s, "jawa/pawn_gear", **{"pawn": pids["parasol"], "action": "wear", "def": "RM_Parasol", "stuff": "Cloth"})
    need(w.get("success"), "the parasol could not be worn: %s" % w.get("message"))
    return {"cells": cells, "pids": pids, "E": e, "dir": sdir}


def read_cover(s, st):
    _, rows = sun(s, [st["cells"][k] for k in ("open", "roof", "tent")])
    offs = {k: offset(s, pid) for k, pid in st["pids"].items()}
    need(all(v is not None for v in offs.values()), "a SunOffsetFor read came back empty: %s" % offs)
    return offs, {k: (rows.get(st["cells"][k]) or {}).get("cause") for k in ("open", "roof", "tent")}


def judge_cover(offs, label):
    o = offs["open"]
    need(o > 0.5, "%s: the open colonist feels no sun (%.2f C): no opportunity" % (label, o))
    bad = []
    if offs["roof"] > 0.01:
        bad.append("the roofed colonist feels %.2f C (a roof takes all of it)" % offs["roof"])
    for k in ("tent", "parasol"):
        if offs[k] > FAR_LESS * o:
            bad.append("the %s colonist feels %.2f C of the open %.2f C (far less is at most %.0f %%)" % (
                k, offs[k], o, FAR_LESS * 100))
    if bad:
        fail("%s: %s" % (label, "; ".join(bad)))


def cover_one_tile(t, s, band, label):
    st = stage_cover(s, band)
    offs, causes = read_cover(s, st)
    t._record("%s E %.1f offsets %s causes %s" % (label, st["E"], offs, causes), offs)
    judge_cover(offs, "%s (E %.1f)" % (label, st["E"]))
    out = walk_trace(s, st["pids"]["tent"], st["cells"]["out"], drafted=True, ticks=900)
    need(out and out[-1] == st["cells"]["out"], "%s: the tent colonist did not reach %s: %s" % (label, st["cells"]["out"], out))
    looked(A.advance, s, 60)
    after = offset(s, st["pids"]["tent"])
    ref = offset(s, st["pids"]["open"])
    need(after is not None and ref is not None, "%s: the walked-out read came back empty" % label)
    t._record("%s walked out: tent colonist %.2f C, open colonist %.2f C" % (label, after, ref), [after, ref])
    if abs(after - ref) > SAME * ref + 0.01:
        fail("%s: the colonist who walked out of the tent feels %.2f C, the open colonist %.2f C" % (label, after, ref))
    return st


if Suite is not None:
    suite = Suite("DirectSun")
    suite.preconditions = False

    @suite.chain("scene_cover_at_two_heights", tick_cap=60000)
    def scene_cover_at_two_heights(t):
        s = bind(t)
        with t.component("start_small_list_and_fixed_sun"):
            t._record("running packages", assert_small_list(s))
        st = None
        with t.component("cover_high_sun"):
            st = cover_one_tile(t, s, E_HIGH, "high sun")
        with t.component("foil_parasol_row_off"):
            need(st is not None, "the high-sun cover fixture was not available")
            # the control (scenes.json): the parasol carrier with parasolShadeEnabled off reads as the open colonist
            set_rows(t, parasolShadeEnabled=False)
            looked(A.advance, s, RECOMPUTE)
            p, o = offset(s, st["pids"]["parasol"]), offset(s, st["pids"]["open"])
            need(p is not None and o is not None and o > 0.5, "the foil's reads came back empty or the sun is gone")
            t._record("parasol row off: parasol %.2f C, open %.2f C" % (p, o), [p, o])
            if abs(p - o) > SAME * o + 0.01:
                fail("with the parasol row off the carrier feels %.2f C, the open colonist %.2f C: the parasol shades by "
                     "something other than the row" % (p, o))
            set_rows(t, parasolShadeEnabled=True)
            looked(A.advance, s, RECOMPUTE)
        with t.component("cover_low_sun"):
            cover_one_tile(t, s, E_LOW, "low sun")

    # ---- scene_settings_each_off ----

    # The rows of the Direct Sun screen that switches_off_cleanly names, with the part each one owns on the camp map and
    # the parts it must leave as they were. A part is read on the loaded map one rebuild after the row moves (the group's
    # scope is [next pulse]; the mountain row's label says "next rebuild"). Parts:
    #   heat  the open colonist's SunOffsetFor is above 0.5 C       lee    the wall's lee cell reads shade
    #   oneway the cell up-sun of the wall reads no shade (the cast falls along the sun, not in a ring)
    #   crown the tree's disc cell reads canopy                       band   the cell beside the massif reads 'mountain'
    #   light the crop in the lee grows slower than the open crop     glare  the sand cell in the lee keeps exposure
    ROWS = [
        ("sunHeatEnabled", {"heat"}, {"lee", "oneway", "crown", "band"}),
        ("shadeGridEnabled", {"heat", "lee", "crown", "band", "light"}, set()),
        ("directionalShadeEnabled", {"oneway"}, {"heat", "lee"}),
        ("treeCanopyShadeEnabled", {"crown"}, {"heat", "lee", "oneway", "band"}),
        ("mountainShadeEnabled", {"band"}, {"heat", "lee", "oneway", "crown"}),
        ("shadeTakesLightEnabled", {"light"}, {"heat", "lee", "oneway", "crown", "band"}),
        ("sandGlareEnabled", {"glare"}, {"heat", "lee", "oneway", "crown"}),
    ]
    # Rows whose part does not arise on the camp map, or is a drawing or a behaviour another scene of this pass reads
    # (the parasol and tent: scene_cover_at_two_heights; the dash: scene_animals_dash; the paths:
    # scene_colonist_shade_path; the drawn crowns and the overlay: the art judge's capture): the field moves, and every
    # part reads as before.
    QUIET_ROWS = ["renderedCrownShadows", "canopyGroundTint", "shadeOverlayButton", "sunLoadBarEnabled", "shadeHopEnabled",
                  "sunPathingEnabled", "dashRingEnabled", "glareBlindEnabled", "mirageEnabled", "parasolShadeEnabled",
                  "shadeTentEnabled", "sunShieldEnabled", "movingShadeEnabled"]
    OFF_AS_SHIPPED = ["decoyShadeEnabled", "smokeHazeEffectsEnabled"]

    def growth_rate(s, thing_id):
        r = call(s, "jawa/inspect_string", thingIds=thing_id, limit=1)
        for th in r.get("things") or []:
            for line in th.get("inspect") or []:
                low = str(line).lower()
                if "growth rate" in low and "%" in low:
                    try:
                        return float(low.split(":")[-1].strip().rstrip("%").strip())
                    except ValueError:
                        return None
        return None

    def band_probe(s, sdir, size):
        """-> (a cell two cells down-sun of a natural-roof edge that has natural roof three cells deep up-sun of it, and
        open ground under it), or None."""
        dx, dz = sdir
        roofed = set()
        for z0 in range(0, size[1], 40):
            r = call(s, "jawa/get_roof_batch", rects="0,%d,%d,%d" % (z0, size[0], min(40, size[1] - z0)))
            for op in str(r.get("ops") or "").split(";"):
                if ":" not in op:
                    continue
                name, rect = op.split(":", 1)
                if name not in ("RoofRockThick", "RoofRockThin"):
                    continue
                x, z, w, h = (int(v) for v in rect.split(","))
                roofed.update((x + i, z + j) for i in range(w) for j in range(h))
        for (x, z) in sorted(roofed):
            deep = all((int(round(x - k * dx)), int(round(z - k * dz))) in roofed for k in range(1, 4))
            edge = (int(round(x + dx)), int(round(z + dz))) not in roofed
            probe = (int(round(x + 2 * dx)), int(round(z + 2 * dz)))
            if deep and edge and probe not in roofed and 5 < probe[0] < size[0] - 5 and 5 < probe[1] < size[1] - 5:
                return probe
        return None

    def stage_camp(s):
        """A mountainous Desert map at a middling sun: the open colonist, a wall with its lee, a grown pine with its crown
        disc, a crop in the lee and one in the open, a sand cell in the lee, and a cell beside a massif."""
        mi = map_at(s, E_MID, "Desert", hilliness="Mountainous")
        looked(A.hold_sky_clear, s, "camp")
        e, sdir = assert_fixed_sun(s, E_MID)
        size = (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE)
        cx, cz = looked(A.find_site, s, size)
        dx, dz = sdir
        wall = (int(round(cx - 4 * dx)), int(round(cz - 4 * dz)))
        lee = (int(round(wall[0] + dx)), int(round(wall[1] + dz)))
        upsun = (int(round(wall[0] - dx)), int(round(wall[1] - dz)))
        side = (1, 0) if abs(dz) >= abs(dx) else (0, 1)
        sand = (lee[0] + side[0], lee[1] + side[1])          # the wall spans two cells each side, so its lee row does too
        crop_lee = (lee[0] - side[0], lee[1] - side[1])
        call(s, "jawa/build_batch", ops=";".join("Wall:%d,%d" % (wall[0] + k * side[0], wall[1] + k * side[1])
                                                 for k in range(-2, 3)), stuff="Steel", faction="player")
        call(s, "jawa/set_terrain_batch", ops="Sand:%d,%d,1,1" % sand)
        tree = (cx + 7, cz + 7)
        crop_open = (cx - 8, cz + 8)
        call(s, "jawa/set_plants", ops="Plant_TreePine:%d,%d,1,1" % tree, growth=1.0)
        call(s, "jawa/set_plants", ops="Plant_Rice:%d,%d,1,1;Plant_Rice:%d,%d,1,1" % (crop_lee + crop_open), growth=0.3,
             clearFirst=False)
        looked(A.advance, s, RECOMPUTE)
        hc, cot = 0.5 * 3.0, 1.0 / math.tan(math.radians(e))     # pine drawn 3 cells, crown height 0.5 x drawn (T1)
        disc = (int(round(tree[0] + dx * min(16.0, hc * cot))), int(round(tree[1] + dz * min(16.0, hc * cot))))
        pid = adult(s, (cx - 8, cz - 8))
        crops = call(s, "jawa/list_things", defName="Plant_Rice", rect="%d,%d,%d,%d" % (cx - 10, cz - 10, 21, 21), limit=10)
        ids = {}
        for th in crops.get("things") or []:
            c = (th.get("x"), th.get("z"))
            ids["lee" if c == crop_lee else "open" if c == crop_open else "?"] = th.get("id")
        need("lee" in ids and "open" in ids, "the two crops did not take: %s" % json.dumps(crops)[:200])
        return {"pid": pid, "lee": lee, "upsun": upsun, "sand": sand, "disc": disc, "band": band_probe(s, sdir, size), "crops": ids,
                "E": e, "dir": sdir}

    def parts(s, camp):
        cells = [camp["lee"], camp["upsun"], camp["sand"], camp["disc"]] + ([camp["band"]] if camp["band"] else [])
        _, rows = sun(s, cells)
        o = offset(s, camp["pid"])
        gl, go = growth_rate(s, camp["crops"]["lee"]), growth_rate(s, camp["crops"]["open"])
        r = lambda c: rows.get(c) or {}     # noqa: E731
        out = {
            "heat": None if o is None else o > 0.5,
            "lee": (r(camp["lee"]).get("shade") or 0) > 0 and r(camp["lee"]).get("cause") not in ("roof", "indoors"),
            # the cast falls one way: the cell up-sun of the wall is open (directionalShadeEnabled off: a ring round it)
            "oneway": not (r(camp["upsun"]).get("shade") or 0) > 0,
            "crown": (r(camp["disc"]).get("canopy") or 0) > 0,
            "band": None if not camp["band"] else "mountain" in str(r(camp["band"]).get("cause") or "").lower(),
            "light": None if gl is None or go is None else gl < go,
            # sand glare: the sand cell in the lee keeps more sun than the soil cell beside it in the same lee
            "glare": None if r(camp["sand"]).get("exposure") is None or r(camp["lee"]).get("exposure") is None
            else r(camp["sand"]).get("exposure") > r(camp["lee"]).get("exposure") + 0.01,
        }
        return out, {"offsetC": o, "growth": [gl, go], "cells": {str(k): v for k, v in rows.items()}}

    @suite.chain("scene_settings_each_off", tick_cap=200000)
    def scene_settings_each_off(t):
        s = bind(t)
        with t.component("start_defaults"):
            assert_small_list(s)
            names = [r[0] for r in ROWS] + QUIET_ROWS + OFF_AS_SHIPPED
            vals = assert_defaults(s, names)
            wrong = [n for n in names if str(vals.get(n)).lower() != ("false" if n in OFF_AS_SHIPPED else "true")]
            t._record("rows at start", vals)
            need(not wrong, "rows not at their shipped default at the start: %s" % wrong)
        with t.component("off_as_shipped_decoy_and_haze"):
            # the decoy and the smoke haze read off as shipped (start_defaults) and the tarp is not in the build menu;
            # god mode shows every designator whatever the research, so only the row hides it (Designator_Build.Visible)
            call(s, "rimworld/set_god_mode", enabled=True)
            off = call(s, "jawa/architect_designator_visible", defName="RM_DecoyShadeTarp")
            set_rows(t, decoyShadeEnabled=True)
            on = call(s, "jawa/architect_designator_visible", defName="RM_DecoyShadeTarp")
            set_rows(t, decoyShadeEnabled=False)
            call(s, "rimworld/set_god_mode", enabled=False)
            row_off, row_on = (off.get("rows") or [{}])[0], (on.get("rows") or [{}])[0]
            need("drawn" in row_off and "drawn" in row_on, "no build-menu row for RM_DecoyShadeTarp: %s" % json.dumps(off)[:200])
            t._record("decoy tarp drawn: row off %s, row on %s" % (row_off.get("drawn"), row_on.get("drawn")), [row_off, row_on])
            if row_off.get("drawn"):
                fail("with the decoy row off (as shipped) the tarp is in the build menu")
            need(row_on.get("drawn"), "the foil: with the decoy row on the tarp is not in the build menu either (god mode %s)"
                 % on.get("godMode"))
        camp = None
        with t.component("stage_camp"):
            camp = stage_camp(s)
            before, ev = parts(s, camp)
            t._record("camp E %.1f band probe %s parts %s" % (camp["E"], camp["band"], before), ev)
            need(camp["band"] is not None, "no massif edge with open ground down-sun of it on this map")
            absent = [k for k in ("heat", "lee", "oneway", "crown", "glare") if before[k] is not True]
            need(not absent, "a staged part is not present with every row on (the staging, or another bar's fault): %s"
                 % absent)
        for name, owns, keeps in ROWS:
            with t.component("row_off_%s" % name):
                need(camp is not None, "the camp was not staged")
                pre, _ = parts(s, camp)
                set_rows(t, **{name: False})
                looked(A.advance, s, RECOMPUTE)
                post, ev = parts(s, camp)
                set_rows(t, **{name: True})
                looked(A.advance, s, RECOMPUTE)
                t._record("%s off: before %s after %s" % (name, pre, post), ev)
                unread = [k for k in owns if pre[k] is None or post[k] is None]
                need(not unread, "%s: its part(s) %s could not be read" % (name, unread))
                never = [k for k in owns if pre[k] is not True]
                stayed = [k for k in owns if post[k] is not False]
                took = [k for k in keeps if pre[k] is True and post[k] is not True]   # judged where present before
                if never or stayed or took:
                    fail("%s: own part(s) %s absent with the row on; own part(s) %s still present with it off; other "
                         "rows' part(s) %s gone" % (name, never, stayed, took))
        with t.component("quiet_rows_change_no_part"):
            need(camp is not None, "the camp was not staged")
            pre, _ = parts(s, camp)
            moved = []
            for name in QUIET_ROWS + OFF_AS_SHIPPED:
                on_now = name not in OFF_AS_SHIPPED
                set_rows(t, **{name: not on_now})
                looked(A.advance, s, RECOMPUTE)
                post, _ = parts(s, camp)
                set_rows(t, **{name: on_now})
                if post != pre:
                    moved.append("%s: %s -> %s" % (name, pre, post))
            looked(A.advance, s, RECOMPUTE)
            t._record("quiet rows", moved)
            if moved:
                fail("a row whose part is not on this map changed the shade grid's parts: %s" % moved[:4])
        with t.component("every_row_off_a_day"):
            need(camp is not None, "the camp was not staged")
            base = log_base(s)
            set_rows(t, **{n: False for n in [r[0] for r in ROWS] + QUIET_ROWS})
            looked(A.advance, s, 60000)     # "plays a day" (switches_off_cleanly): one game day is 60,000 ticks
            post, ev = parts(s, camp)
            errs = log_errors(s, base)
            t._record("every row off: parts %s, errors %d" % (post, len(errs)), ev)
            need(post["heat"] is not None, "the open colonist's sun could not be read")
            bad = [k for k in ("heat", "lee", "crown", "band", "light") if post[k] is True]
            if bad or errs:
                fail("with every row off a day later: parts still present %s; errors of this mod %s" % (bad, errs[:2]))

    # ---- scene_forest_floor ----

    MOSTLY = 0.5     # crowns_shade_ground "mostly shade": more of the open floor in crown shade than in sun
    CLEAR_HALF = 10  # the clearing is 21 x 21; its inner 5 x 5 lies 8 cells from any edge, past the reach of a crown
                     # under a high sun (r 0.8 x drawn / 2 plus hc x cot E: under 5 cells for a tree drawn under 8 cells)

    def stand_window(s, size, half=7):
        """-> (cx, cz, tree cells) of the 15 x 15 window with the most trees (defs Plant_Tree*), or None."""
        r = call(s, "jawa/list_things", group="Plant", limit=20000)
        trees = set()
        for th in r.get("things") or []:
            if str(th.get("def") or "").startswith("Plant_Tree") and th.get("x") is not None:
                trees.add((th["x"], th["z"]))
        best = None
        for cx in range(half + 2, size[0] - half - 2, 5):
            for cz in range(half + 2, size[1] - half - 2, 5):
                n = sum(1 for (x, z) in trees if abs(x - cx) <= half and abs(z - cz) <= half)
                if best is None or n > best[0]:
                    best = (n, cx, cz)
        if not best:
            return None
        n, cx, cz = best
        return cx, cz, {c for c in trees if abs(c[0] - cx) <= half and abs(c[1] - cz) <= half}

    def floor_share(s, cx, cz, trunks, half=7):
        cells = [(x, z) for x in range(cx - half, cx + half + 1) for z in range(cz - half, cz + half + 1) if (x, z) not in trunks]
        rows = {}
        for i in range(0, len(cells), 200):
            _, got = sun(s, cells[i:i + 200])
            rows.update(got)
        need(len(rows) == len(cells), "shadegrid_read returned %d of %d stand cells" % (len(rows), len(cells)))
        shaded = sum(1 for c in cells if (rows[c].get("canopy") or 0) > 0)
        return shaded / float(len(cells)), rows

    @suite.chain("scene_forest_floor", tick_cap=30000)
    def scene_forest_floor(t):
        s = bind(t)
        st = {}
        with t.component("start_dense_forest_high_sun"):
            assert_small_list(s)
            mi = map_at(s, E_HIGH, "TropicalRainforest")
            looked(A.hold_sky_clear, s, "forest")
            st["E"], st["dir"] = assert_fixed_sun(s, E_HIGH)
            size = (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE)
            win = stand_window(s, size)
            need(win and len(win[2]) >= 20, "no stand of 20 trees in a 15 x 15 window: %s" % (len(win[2]) if win else None))
            st["stand"] = win
            # the clearing: beside the stand, cleared of every plant (its trees' shade goes at their despawn)
            ccx = win[0] + 25 if win[0] + 25 + CLEAR_HALF < size[0] else win[0] - 25
            st["clear"] = (ccx, win[1])
            call(s, "jawa/set_plants", ops="CLEAR:%d,%d,%d,%d" % (ccx - CLEAR_HALF, win[1] - CLEAR_HALF,
                                                                  2 * CLEAR_HALF + 1, 2 * CLEAR_HALF + 1))
            looked(A.advance, s, RECOMPUTE)
            left = call(s, "jawa/list_things", group="Plant", rect="%d,%d,%d,%d" % (ccx - CLEAR_HALF, win[1] - CLEAR_HALF,
                                                                                   2 * CLEAR_HALF + 1, 2 * CLEAR_HALF + 1))
            need(not [x for x in left.get("things") or [] if str(x.get("def")).startswith("Plant_Tree")],
                 "the clearing still holds a tree")
            need(isinstance(left.get("things"), list), "list_things gave no plant list for the clearing")
        with t.component("stand_mostly_crown_shade"):
            cx, cz, trunks = st["stand"]
            share, _ = floor_share(s, cx, cz, trunks)
            t._record("stand (%d,%d) E %.1f: %.2f of the open floor in crown shade" % (cx, cz, st["E"], share), share)
            if share <= MOSTLY:
                fail("only %.0f %% of the stand's open floor reads crown shade (mostly is over %.0f %%)" % (share * 100, MOSTLY * 100))
        with t.component("clearing_centre_sunlit"):
            ccx, ccz = st["clear"]
            inner = [(x, z) for x in range(ccx - 2, ccx + 3) for z in range(ccz - 2, ccz + 3)]
            _, rows = sun(s, inner)
            need(len(rows) == len(inner), "the clearing read came back short")
            shaded = [c for c in inner if (rows[c].get("canopy") or 0) > 0]
            t._record("clearing centre canopy cells", shaded)
            if shaded:
                fail("the clearing's centre reads crown shade at %s" % shaded[:4])
        with t.component("walk_crosses_sun_only_in_gaps"):
            cx, cz, trunks = st["stand"]
            ccx, ccz = st["clear"]
            start = (cx - 7, cz) if ccx > cx else (cx + 7, cz)
            pid = adult(s, start)
            cells = walk_trace(s, pid, (ccx, ccz), drafted=True, ticks=2500)
            need(len(cells) > 10, "the colonist did not walk: %s" % cells)
            _, rows = sun(s, cells[:200])
            in_stand = [c for c in cells if abs(c[0] - cx) <= 7 and abs(c[1] - cz) <= 7]
            sunlit = [c for c in in_stand if not (rows.get(c) or {}).get("canopy")]
            t._record("walk: %d cells, %d in the stand, %d of them sunlit" % (len(cells), len(in_stand), len(sunlit)),
                      {"cells": cells, "sunlitInStand": sunlit})
            need(in_stand, "the walk never entered the stand")
            if len(sunlit) > MOSTLY * len(in_stand):
                fail("the walk through the stand is in sun on %d of %d cells (a forest floor is mostly shade)" % (
                    len(sunlit), len(in_stand)))
        with t.component("foil_canopy_row_off"):
            set_rows(t, treeCanopyShadeEnabled=False)
            looked(A.advance, s, RECOMPUTE)
            cx, cz, trunks = st["stand"]
            share, rows = floor_share(s, cx, cz, trunks)
            t._record("canopy row off: %.2f of the stand in crown shade" % share, share)
            if share > 0:
                fail("with treeCanopyShadeEnabled off %.0f %% of the stand still reads crown shade" % (share * 100))

    # ---- scene_animals_dash ----

    HERD = 5           # a herd: five of one kind, spawned at one patch
    WATCH_TICKS = 5000 # about 83 s of play: long enough for a heat-driven dash (live_shade_spread.py saw dashes in 2,500)
    SAMPLE = 30        # the census interval of live_shade_spread.py

    def stage_patches(s, band, biome):
        """Two shade patches 14 cells apart on open ground (two shade tents, shade at any E), hot open sand between."""
        map_at(s, band, biome)
        looked(A.hold_sky_clear, s, "dash")
        e, _ = assert_fixed_sun(s, band)
        mi = call(s, "jawa/map_info")
        cx, cz = looked(A.find_site, s, (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE))
        a, b = (cx - 7, cz), (cx + 7, cz)
        r = call(s, "jawa/build_batch", ops="RM_ShadeTent:%d,%d;RM_ShadeTent:%d,%d" % (a + b), stuff="Cloth", faction="player")
        need(r.get("success"), "the shade tents were not built: %s" % json.dumps(r)[:200])
        looked(A.advance, s, RECOMPUTE)
        between = [(cx + k, cz) for k in range(-4, 5)]
        _, rows = sun(s, [a, b] + between)
        need((rows.get(a) or {}).get("shade") and (rows.get(b) or {}).get("shade"), "the patches read no shade")
        need(all(not (rows.get(c) or {}).get("shade") for c in between), "the ground between the patches is not open sun")
        return {"a": a, "b": b, "E": e}

    def watch_herd(s, kind, at, ticks=WATCH_TICKS):
        sp = call(s, "jawa/spawn_pawn", kindDef=kind, x=at[0], z=at[1], faction="none", count=HERD)
        ids = [p.get("id") or p.get("thingId") for p in sp.get("pawns") or [] if isinstance(p, dict)]
        need(len(ids) == HERD, "the herd of %s did not spawn: %s" % (kind, json.dumps(sp)[:200]))
        jobs, cells, left = {i: [] for i in ids}, {i: [] for i in ids}, ticks
        while left > 0:
            looked(A.advance, s, SAMPLE)
            left -= SAMPLE
            r = call(s, "jawa/pawn_census", ids=",".join(ids), limit=HERD + 5)
            for p in r.get("pawns") or []:
                pid = p.get("id") or p.get("thingId")
                if pid in jobs:
                    jobs[pid].append(str(p.get("job") or p.get("curJob") or p.get("jobDef")))
                    cells[pid].append((p.get("x"), p.get("z")))
        dashed = sorted(i for i in ids if any("RM_ShadeDash" in j for j in jobs[i]))
        for i in ids:   # the herd leaves with the fixture: a vanished pawn is no corpse in the next read
            call(s, "jawa/pawn_force_incapacitate", pawn=i, action="vanish")
        return {"dashed": dashed, "samples": sum(len(v) for v in jobs.values()), "jobs": {i: sorted(set(v)) for i, v in jobs.items()}}

    @suite.chain("scene_animals_dash", tick_cap=120000)
    def scene_animals_dash(t):
        s = bind(t)
        with t.component("start_small_list"):
            assert_small_list(s)
        # The hot-sun fixture: a desert herd (Dromedary, a vanilla desert animal; the ullai of the Pyrelands fixture needs
        # the Pyrelands mod, which is not on the Direct Sun small list) under a high sun.
        hot = {}
        with t.component("hot_sun_herd_dashes"):
            st = stage_patches(s, E_HIGH, "Desert")
            got = watch_herd(s, "Dromedary", st["a"])
            hot.update(st)
            t._record("hot sun E %.1f: %s" % (st["E"], got), got)
            need(got["samples"] > 0, "no census sample of the herd")
            # scenes.json: "a run with no dash on a hot-sun map is COULD NOT LOOK, never PASS"
            need(got["dashed"], "no dash in %d ticks under a hot sun (COULD NOT LOOK: a cool map or a herd that never "
                 "left its patch)" % WATCH_TICKS)
        with t.component("forest_herd_dashes"):
            map_at(s, E_HIGH, "TemperateForest")
            looked(A.hold_sky_clear, s, "forest herd")
            assert_fixed_sun(s, E_HIGH)
            mi = call(s, "jawa/map_info")
            got = watch_herd(s, "Deer", (int((mi.get("sizeX") or MAP_SIZE) / 2), int((mi.get("sizeZ") or MAP_SIZE) / 2)))
            t._record("forest herd: %s" % got, got)
            need(got["samples"] > 0, "no census sample of the forest herd")
            need(got["dashed"], "no dash in the forest under a high sun in %d ticks (COULD NOT LOOK)" % WATCH_TICKS)
        with t.component("foil_shadehop_off"):
            need(hot, "the hot fixture was not staged")
            set_rows(t, shadeHopEnabled=False)
            st = stage_patches(s, E_HIGH, "Desert")
            got = watch_herd(s, "Dromedary", st["a"])
            set_rows(t, shadeHopEnabled=True)
            t._record("shadeHopEnabled off: %s" % got, got)
            need(got["samples"] > 0, "no census sample of the herd")
            if got["dashed"]:
                fail("with shadeHopEnabled off %d animals still dashed" % len(got["dashed"]))
        with t.component("gentle_sun_no_dash"):
            st = stage_patches(s, E_GENTLE, "Desert")
            got = watch_herd(s, "Dromedary", st["a"])
            t._record("gentle sun E %.1f: %s" % (st["E"], got), got)
            need(got["samples"] > 0, "no census sample of the herd")
            if got["dashed"]:
                fail("under a gentle sun (E %.1f) %d animals dashed (they should graze as vanilla animals do)" % (
                    st["E"], len(got["dashed"])))

    # ---- scene_colonist_shade_path ----

    SPAN = 20          # the walk: 20 cells along the open route
    SHADED_ROUTE = 0.5 # "walks the shaded route": more than half of the walk's middle cells read shade
    STRAIGHT = 0.8     # "walks straight": at least 80 % of the walk on the straight line (a pawn may step aside at a door)

    def stage_routes(s):
        """A straight open route from p0 to p1 and, two cells beside it, a roofed strip held by a wall row."""
        map_at(s, E_HIGH, "Desert")
        looked(A.hold_sky_clear, s, "paths")
        e, _ = assert_fixed_sun(s, E_HIGH)
        mi = call(s, "jawa/map_info")
        cx, cz = looked(A.find_site, s, (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE))
        x0, z0 = cx - SPAN // 2, cz - 4
        p0, p1 = (x0, z0), (x0 + SPAN, z0)
        b = call(s, "jawa/build_batch", ops=";".join("Wall:%d,%d" % (x, z0 + 3) for x in range(x0 + 2, x0 + SPAN - 1)),
                 stuff="Steel", faction="player")
        r = call(s, "jawa/set_roof_batch", ops="RoofConstructed:%d,%d,%d,1" % (x0 + 2, z0 + 2, SPAN - 3))
        need(b.get("success") and r.get("success"), "the strip was not built: wall %s roof %s" % (b.get("success"), r.get("success")))
        looked(A.advance, s, RECOMPUTE)
        straight = [(x, z0) for x in range(x0, x0 + SPAN + 1)]
        strip = [(x, z0 + 2) for x in range(x0 + 2, x0 + SPAN - 1)]
        _, rows = sun(s, straight + strip)
        need(all(not (rows.get(c) or {}).get("shade") for c in straight), "the straight route is not all open sun")
        need(all((rows.get(c) or {}).get("shade") for c in strip), "the strip beside it is not all shade")
        return {"p0": p0, "p1": p1, "straight": set(straight), "strip": set(strip), "E": e}

    def shaded_share(s, cells):
        mid = cells[2:-2] if len(cells) > 6 else cells
        _, rows = sun(s, mid[:200])
        return sum(1 for c in mid if (rows.get(c) or {}).get("shade")) / float(len(mid) or 1)

    @suite.chain("scene_colonist_shade_path", tick_cap=40000)
    def scene_colonist_shade_path(t):
        s = bind(t)
        st = {}
        with t.component("start_routes"):
            assert_small_list(s)
            st.update(stage_routes(s))
            st["walker"] = adult(s, st["p0"])
            st["drafted"] = adult(s, (st["p0"][0], st["p0"][1] - 2))
        with t.component("undrafted_takes_the_shade"):
            need(st.get("walker"), "the routes were not staged")
            cells = walk_trace(s, st["walker"], st["p1"], drafted=False)
            need(cells and cells[-1] == st["p1"], "the undrafted colonist did not reach the far end: %s" % cells[-3:])
            share = shaded_share(s, cells)
            t._record("undrafted walk: %d cells, %.2f in shade" % (len(cells), share), cells)
            if share <= SHADED_ROUTE:
                fail("the undrafted colonist walked %.0f %% of the way in shade beside a shaded strip two cells off the "
                     "straight way" % (share * 100))
        with t.component("drafted_goes_straight"):
            need(st.get("drafted"), "the routes were not staged")
            dest = (st["p1"][0], st["p1"][1] - 2)
            cells = walk_trace(s, st["drafted"], dest, drafted=True)
            need(cells and cells[-1] == dest, "the drafted colonist did not arrive: %s" % cells[-3:])
            on_line = sum(1 for c in cells if c[1] == dest[1]) / float(len(cells))
            t._record("drafted walk: %d cells, %.2f on the straight line" % (len(cells), on_line), cells)
            if on_line < STRAIGHT:
                fail("the drafted colonist left the straight line for %.0f %% of the way" % ((1 - on_line) * 100))
        with t.component("foil_pathing_row_off"):
            need(st.get("walker"), "the routes were not staged")
            set_rows(t, sunPathingEnabled=False)
            looked(A.advance, s, RECOMPUTE)
            call(s, "jawa/set_draft", pawnId=st["walker"], drafted=True)
            back = walk_trace(s, st["walker"], st["p0"], drafted=True)
            need(back and back[-1] == st["p0"], "the colonist could not be brought back to the start: %s" % back[-3:])
            cells = walk_trace(s, st["walker"], st["p1"], drafted=False)
            need(cells and cells[-1] == st["p1"], "with the row off the colonist did not reach the far end")
            share = shaded_share(s, cells)
            t._record("pathing off: %d cells, %.2f in shade" % (len(cells), share), cells)
            if share > SHADED_ROUTE:
                fail("with sunPathingEnabled off the colonist still walked %.0f %% in shade: the route is chosen by "
                     "something else" % (share * 100))
else:
    suite = None


def main(argv=None):
    names = list(sys.argv[1:] if argv is None else argv)
    if suite is None:
        print("COULD NOT LOOK: modcheck is not importable from %s" % UTILS)
        return 2
    chains = dict(suite.chains)
    bad = [n for n in names if n not in chains]
    if not names or bad:
        print("usage: live_direct_sun_scenes.py <scene> [...]; scenes: %s%s" % (
            ", ".join(chains), "; unknown: %s" % bad if bad else ""))
        return 2
    from modcheck import TestContext      # the bare `suite` module: the same one this file's ExpectationFailed is from
    from suite import PASS, FAIL
    from northstar_driver.session import FastSession
    rc, failed = 0, False
    with FastSession(strict=False, focus=False) as s:
        for n in names:
            t = TestContext(s)
            base = log_base(s) if hasattr(A, "log_seq") else None
            chains[n](t)
            for c in t.components:
                print("%s %s %s" % (c.verdict, n + "/" + c.name, str(c.detail or "")[:300]), flush=True)
            if base is not None:
                try:
                    errs = log_errors(s, base)
                except Exception as e:  # noqa: BLE001
                    if not _is_expectation(e):
                        raise
                    errs = ["the log could not be read: %s" % e]
                if errs:
                    print("FORBIDDEN %s: %s" % (n, errs[:3]), flush=True)
                    failed = True
            write_result(n, t)
            vs = [c.verdict for c in t.components]
            if FAIL in vs:
                failed = True
            elif not (vs and all(v == PASS for v in vs)):
                rc = 2
    return 1 if failed else rc


if __name__ == "__main__":
    sys.exit(main())
