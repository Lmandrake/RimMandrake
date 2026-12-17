#!/usr/bin/env python3
"""The in-game scenes of Direct Sun 0.1.0 (design/concepts/DirectSun/scenes.json; item
RIMMANDRAKE_SCRIPT_DIRECT_SUN_SCENES_EACH_WITH_ITS_FOIL). One modcheck chain per scene, named by the scene's entry point;
each chain asserts its start state, acts, reads its expectation and runs its control (the foil) in the same pass.

Written across the offline-build batches (RIMMANDRAKE_AUTOBUILD_DIRECTSUN_THIRTYONE_BARS_LEFT,
RIMMANDRAKE_AUTOBUILD_DIRECTSUN_SEVENTEEN_BARS_LEFT, 2026-12-05/06) and NOT RUN in a game yet: the scenes run in the
one live pass of the landed live plan (design/concepts/DirectSun/version/live_plan.md), after the build and every
offline test.

Scenes here (each scene's row in scenes.json is its contract; the bar it decides is in tree.json):
  scene_sun_by_height             sun_felt_by_height, inv_direct_sun_heat
  scene_cover_at_two_heights      cover_takes_sun, inv_cover
  scene_lee_of_solids             solid_things_cast_lee, inv_wall_lee, inv_standing_lee_casters
  scene_creature_lee_moves        solid_things_cast_lee, inv_moving_shade
  scene_drawn_shade               drawn_shade_is_real_shade (his card 2026-12-15): the game's shadows obey the fixed sun
  scene_forest_floor              crowns_shade_ground, inv_tree_crowns
  scene_mountain_bulk_and_height  mountain_long_shadow, inv_mountain_shade
  scene_mountain_mined_and_unroofed mountain_long_shadow, inv_mountain_shade
  scene_mountain_band_drawn       mountain_band_drawn, inv_drawn_crown_shadow
  scene_crops_in_shade            shade_takes_light, inv_shade_takes_light
  scene_panels_in_shade           shade_takes_light, inv_shade_takes_light
  scene_readouts_name_cause       shade_readable, inv_shade_readable
  scene_animals_dash              animals_dash_shade, inv_shade_hop
  scene_colonist_shade_path       colonists_keep_to_shade, inv_sun_pathing
  scene_sand_glare                sand_glare, inv_sand_glare
  scene_settings_each_off         switches_off_cleanly, inv_settings, inv_decoy_tarp, inv_mirage, inv_shade_haze
  scene_whole_mountain_camp       whole_camp_under_the_mountain
  scene_band_takes_heat_and_light mountain_long_shadow, shade_takes_light, mountain_band_drawn (interaction)
  check_tick_cost                 C_tick_cost: out of the test table since visit 1 (no bar needs it); kept for floor.json
                                  tick_cost and the shade grid's freeze bar (maxMs < 50)
  scene_low_sun_flood             exploration (terminator mountain-band share; decides no bar)

Outcomes. A component reads PASS, FAIL (the mod did something else than its bar says) or UNMEASURED (the start state
did not hold, a read came back empty, or the opportunity never came: COULD NOT LOOK, never a pass). On an empty game
(scene_empty_game.py: every bridge call a bare success) every component reads UNMEASURED.

Numbers. Each number that decides says where it comes from beside it: a bar's words, a scene's row, or the shipped code.

## anti-guessing notes

Theories that the live game refuted (Test Pilot sitting on ArchSmall, 2026-12-12). Each true cause is a case of
selftest_live_direct_sun_scenes.py, or of LeaningScrub/selftest_route_permission_runtime.py, that reads red on the parent.
- RULED OUT: 'low: band colonist offsets unreadable (0.0, 0.0)' is not a dark map nor a read made too early: a colonist
  up-sun of the massif felt 13.3 C at once and after 300 ticks. The cell past the band was the ridge's rock.
- RULED OUT: 'no hot-tile herd dash observed' is not a missed sample, a herd that is not hot, or chance: every deer was
  sampled each 30 ticks, read hot and thought 2 to 6 times; no shade stood within the 24-cell dash cap of the band.
- RULED OUT: 'glow grid differs in wall lee (0.500 vs open 0.303)' is not the mod writing the glow grid: read before
  any sun lamp stands, the lee and the open cell read the same glow.
- RULED OUT: the undrafted colonist's straight walk (0 % in shade) is not the range's session, not a stale sun cost layer
  (path costs read 20 on open ground and 0 under the strip; two more rebuilds changed nothing), not the ordered Goto, and
  not FlowWorks on that map (its route read 'Vanilla'). EnvironmentalHazards' routine route had filled the path
  request's one customizer slot: with that row off the same order walked the strip.
- RULED OUT: the tree row does not take the heat part, and the weather does not either: the clear-sky lock is a permanent
  WeatherController and Clear held across a jump of a day and of a year. The game had undrafted the held colonist.
- RULED OUT: 'the strip beside it is not all shade' after a restart is not a missing wall nor a fallen roof: both stood;
  the grid was read 13 ticks into a rebuild that swaps on its 64th tick.
- RULED OUT: a low-sun tile's resting crop is not only its dark season: in its lit season the tile nearest the band's
  middle stood at 2.4 C (growth 40 %, then 0 %). On this world the air follows the sun.
- RULED OUT (2026-12-13): the ash on an empty range map ('new thing: Filth_Ash' in the null run) is not a fire left on
  the map (no Fire at four reads), not a weather (Clear before and after) and not residue of the emptying: a new 3x3
  block came about every 300 ticks. Every tile 63 to 117 degrees of arc from the substellar point carries the Weather
  Suite's standing lightning front (class GameCondition_Flashstorm, permanent), and every low-sun tile is one: the
  stage takes a tile without it (selftest_stage_map_terrain.py), and the sky lock ends it on a scene's own map
  (a_standing_lightning_front_is_ended_before_a_scene_reads).
- RULED OUT (2026-12-13): 'no dash in 5000 ticks under a hot sun' is not a herd asleep at local night (no dash at local
  hour 1 nor at 12 on the same map) and not a mod change: the mod's own OpenSunIsHot read False for a Dromedary on
  that high tile (air 27.5 C, felt 64.0 C) and True for Deer, Alpaca and Muffalo. The dash scene takes a kind the sun
  heats on its own map (the_dash_herd_is_a_kind_the_sun_heats).
- RULED OUT (2026-12-13): 'mid_hot: no kind finds the open sun hot' is not the tile's cold season: this world's air has
  no seasons (tile 14437: 8.8 C in all four quarters). A third of the mid-sun tiles with 8 C or more are hot for a
  herd, and which tile a camp took followed the clock: a hot camp takes its band's hottest tile
  (a_hot_camp_takes_the_bands_hottest_tile).
- RULED OUT (2026-12-13): 'SITE: quiet profile expired during the scene' in the camp is not a lost driver, a companion
  change, nor a re-arm that was dropped or refused: the range driver's 300 s renewal fell due between the camp's own
  save and the end of its reload, where the adapter holds the profile down (Player.log: fourth save 10:37:47, the fault
  4 s later). The adapter marks that stretch and the driver renews after it
  (selftest_scene_range.py test_a_scenes_own_save_and_reload_is_not_an_expired_quiet_profile).
- RULED OUT (2026-12-13): sc_sand_glare's 'desert: (38, 42) is not in a wall's full lee' in a planted visit is not the
  mod losing a wall's lee after sunShieldEnabled or sunPathingEnabled goes off and on: three direct runs (no toggle, each
  row toggled alone) read 4 of 4. Seen in 2 of 2 visits that planted other runs before the glare run, in 0 of 5 without.
  Not explained (untested: the tile the glare run meets after earlier runs ended early). Plant the glare run in a visit of
  its own.
- CAUSE (2026-12-13, HARNESS): sc_readouts_name_cause "readout mismatches: moving->''" once on the real build (a
  rehearsal; the visit after it read 3 of 3) is a read made between two refreshes of the mod's moving shade. The mod
  writes that layer once in 60 ticks, in the tick that ends on TicksGame % 60 == 30 (RM_MapComponent_ShadeGrid.
  MapComponentTick; the game runs a map's components after its pawns inside one tick: Verse.TickManager.DoSingleTick,
  Map.MapPostTick), and the scene read the wandering harrok's cell at any tick: after a step the lee still lay by the
  cell before. Both scenes that read a harrok's lee now read in the refresh tick (at_moving_refresh), with no advance
  between the cell and the shade read. Check: selftest_live_direct_sun_scenes.py
  the_moving_shade_is_read_in_the_tick_of_its_refresh (a harrok that steps between refreshes; red on the old read with
  the rehearsal's own text, and on a read one tick early or late).
- CAUSE (2026-12-13, SITE): the same check can read "moving->'shade tent'" (or another cause's word) with no mod
  fault: the mod names the strongest cause at a cell and 'moving shade' last on a tie, and a harrok that wandered
  beside the tent has its down-sun cell in the tent's shade (read on ArchBig with the moving row off, where '' was
  expected). The readouts scene reads which cells round the harrok's place no other cause shades before it spawns the
  harrok, sends a strayed one back, and reads UNMEASURED when it will not stay clear
  (the_harrok_stands_clear_of_other_shade_when_its_lee_is_read).
- RULED OUT (2026-12-13): the same reading is not the mod missing a caster at times: sc_creature_lee_moves read PASS in
  the rehearsal that read the readout empty, and the moving row off reads FAIL as planted.
- RULED OUT (2026-12-13): 'jawa/safe_advance: OSError: [Errno 12] Cannot allocate memory' (a check lost in a rehearsal
  and in a visit) is not a fork in the advance path nor the game: it is a read or a write of the Windows drive (9p) that
  the kernel refused for want of a 64 kB buffer while the scene library polled the game's records ('page allocation
  failure: order:4' in p9_fcall_init, 35 in 2.7 h under a host load of 20 to 31). The scene library waits it out
  (scene_world.wait_out_enomem; selftest_scene_library.py t_a_drive_refusal_is_waited_out).
- RULED OUT (2026-12-13): 'Error drawing planet layer WorldLayer WorldDrawLayer_Clouds: NullReferenceException' in the
  game's log while a scene makes its map (31 to 40 a scene run, 60 a second while the world shows) is not Direct Sun and
  not a mod of its list: a fresh quicktest game on the same list with no jawa/world_commit before the look logs none.
  It was the bridge's commit, which left the cloud layer unbuilt in a world never drawn; fixed in the companion
  (JawaBenchWorldTools.WorldCommit; check src/RimMandrake/Utils/live_world_commit_layers.py, FAIL on the old companion,
  PASS on the new). A first reading 'a mod of the list' came from a comparison that changed the list and the commit at
  once. These scenes' own log reads name the mod's classes only, so they never saw it.
- SEEN ONCE, NOT EXPLAINED (2026-12-13; no hunt is open): 'cold: shade cover failed (open 31.5 band 0.0 tent 31.5)', once in seven runs of
  the camp (a full rehearsal; six direct runs PASS, one of them forced onto tile 101479, the band's middle tile).
  Ruled out by the code: a tent site off the arena's soil (camp_shade_sites keeps it on the arena). Untested: the tent
  was never built; the tent's colonist spawned off its cell. The camp now reads both before it judges the cover, each
  UNMEASURED with its evidence, and a FAIL carries the three cells' shade rows
  (a_camp_with_no_tent_or_a_strayed_colonist_is_a_site_fault).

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
import re
import shutil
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
# sand glare's lee readings: a 1.0-high wall's first down-sun cell lies in its full shade only when cot E >= 1.33 (the
# cast is full to 0.75 of its length, RM_SunHeatMath.CastInto); at E_HIGH a wall throws no lee at all (DirectSun visit 1,
# Steve2 2026-12-11: lee exposure read 1.00 on sand and on paving at E 74.5)
E_LEE = (25.0, 35.0)
# the bulk scene's low tile: the massif's band is 14 x cot E - 5 cells past its edge (RM_MountainShadeMath: the peak, 14,
# stands five cells in), 56 cells at E 13 and 83 at E 9, and the scene reads it on a 60-cell ray inside a 120-cell map
E_BAND_LOW = (12.0, 20.0)
E_UPPER = (32.0, 42.0)       # the camp's second hot tile, not the mid one's: hot open sun (55 x sin 32 = 29 C) and a
                             # massif band of 4+ cells (at E 45-60 the band read 3: DirectSun rehearsal on Steve1 2026-12-12)
# The tiles of maps a scene never takes, generates on or drops: on the quiet range, the range's map and the green room
# (direct_sun_range_scenes.read sets it to every map loaded before the run). A scene picks its own tile by its sun, and
# without this it could pick the range's tile and drop or regenerate the saved range under the other scenes.
KEEP_TILES = set()
CROWNS_KEEP_TREE = False     # the planted fault of scene_crown_disc_and_felling: the tree is not felled (--keep-tree)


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


class TentLost(Exception):
    """A camp's shade tent was built and is gone at the read: the site's, so the camp is staged again on another tile."""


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


# How long a closed run's trace may take to show its close record on disk. Danger guarded: a trace whose close record
# never comes would hold the scene and its game for ever. The same writer's close is waited for as long by scene.py
# (CLOSE_RECORD_S); a 600-tick direct run's close was on disk at the first read (Steve1 2026-12-14).
TRACE_CLOSE_S = 20.0


def recorded_run(s, ticks, probes):
    """Plays `ticks` ticks in one run of the clock and records each probe ({name: conds probe dict}) on every tick it
    changed: -> [{name, tick, v}] of the ok readings, in tick order; UNMEASURED when the run stopped short or its trace
    could not be read. On the quiet range it is one s.run (scene_modcheck.RangeBridge.advance_recorded); on a direct
    session one jawa/safe_advance with `until` and `record`, whose rows the game writes to its record folder. The game
    is never stopped to read: the herd watch it replaces stopped the clock each 30 ticks, 167 runs of about 18 calls each
    a herd, the game paused 81% of the wall time (DirectSun herd rehearse, Steve1 2026-12-14)."""
    home = call(s, "jawa/map_info").get("mapId")
    rec = getattr(s, "advance_recorded", None)
    stop_by = None
    if callable(rec):
        out = rec(ticks, probes)
        need(out.get("success"), "the recorded run stopped after %s of %d ticks: %s" % (out.get("executed"), ticks,
                                                                                       out.get("why")))
        rows = out.get("track") or []
    else:
        import scene_world
        t0 = call(s, "jawa/time_clock").get("ticksGame")
        need(isinstance(t0, (int, float)), "the game's tick could not be read before the recorded run")
        r = call(s, "jawa/safe_advance", action="start", ticks=int(ticks), stopOn=A.STOP_ON,
                 budgetTicks=max(int(ticks), 30000), until=json.dumps({"cmp": [{"p": "game.tick"}, ">=", int(t0) + int(ticks)]}),
                 record=json.dumps(probes, sort_keys=True))
        stop_by, sc = r.get("stopBy"), r.get("scene") or {}
        need(r.get("state") == "hit" and int(r.get("executed") or 0) == int(ticks) and sc.get("run"),
             "the recorded run ended %s after %s of %d ticks: stopBy %s, refused %s" % (
                 r.get("state"), r.get("executed"), ticks, stop_by, r.get("refused") or r.get("message")))
        cache, end = {}, time.time() + TRACE_CLOSE_S
        while True:
            try:
                trace = scene_world.read_trace(sc.get("recordDir"), sc.get("session"), sc["run"], cache)
            except Exception as e:  # noqa: BLE001  scene_core.Fault: the record folder could not be read
                unmeasured("the recorded run's trace could not be read: %s" % e)
            close = [x for x in trace if x.get("rec") == "close"]
            if close or time.time() > end:
                break
            time.sleep(0.2)  # wait-for: the game's close record of the recorded run (a poll, ended by the close row)
        need(close, "the recorded run's trace has no close record after %.0f s (run %s)" % (TRACE_CLOSE_S, sc["run"]))
        need(not close[0].get("dropped"), "the recorded run's trace dropped %s rows" % close[0].get("dropped"))
        rows = [x for x in trace if x.get("rec") == "track"]
    looked(A.put_back_map, s, home, stop_by)
    rows = [{"name": x.get("name"), "tick": x.get("tick"), "v": x.get("v")} for x in rows
            if x.get("st") == "ok" and x.get("name") in probes]
    return sorted(rows, key=lambda x: (x["tick"], x["name"]))


HERD_FIELDS = {"x": ("pawn.pos", "x"), "z": ("pawn.pos", "z"), "job": ("pawn.job", "def"), "jobid": ("pawn.job", "id")}


def herd_probes(ids):
    """-> the probes of a herd's recorded run: each animal's cell (x, z) and its job (def and load id)."""
    return {"%s/%s" % (i, f): {"p": p, "pawn": i, "f": a} for i in ids for f, (p, a) in HERD_FIELDS.items()}


def herd_tracks(rows, ids):
    """-> (jobs, cells): each animal's job ("<def>#<load id>") at each reading of its job and its cell at each reading
    of its place, in tick order, a field carried forward from its last reading."""
    jobs, cells = {i: [] for i in ids}, {i: [] for i in ids}
    by = {}
    for r in rows:
        pid, _, f = r["name"].rpartition("/")
        by.setdefault(pid, {}).setdefault(r["tick"], {})[f] = r["v"]
    for i in ids:
        now = {}
        for tick in sorted(by.get(i, {})):
            got = by[i][tick]
            now.update(got)
            if ("job" in got or "jobid" in got) and "job" in now:
                jobs[i].append("%s#%s" % (now["job"] or "None", int(now["jobid"]) if now.get("jobid") is not None else "?"))
            if ("x" in got or "z" in got) and "x" in now and "z" in now:
                cells[i].append((int(now["x"]), int(now["z"])))
    return jobs, cells


def START_MARK(t, sid):
    """The point where a chain's staging ends (scene_modcheck splits a chain there). No DirectSun chain marks: every
    run makes its own map on a tile chosen by its sun, so the quiet range starts each run in its read
    (direct_sun_range_scenes.py); scene_modcheck.run_chain swaps this name while a chain runs."""
    return None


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
        need(band[0] <= e <= band[1], "the map's E %.1f is outside %s (shade grid of map tile %s; current map %s)" % (
            e, band, g.get("mapTile"), json.dumps(call(s, "jawa/map_info"))[:160]))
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


ZENITH_C = 55.0     # RM_DirectSun.ZenithDefaultC (shipped default): the open sun's offset is 55 x sin E


def tile_in_band(s, band, avoid=(), max_air=None, min_air=None, hottest=False):
    """-> a land tile whose sun elevation lies in band, nearest the band's middle. E = 90 - the arc from the tile to the
    planet's substellar point (RM_PlanetSunGeometry.TrySunAt); used only to choose the tile: the map's own E is read
    after it is generated (assert_fixed_sun).
    hottest: the band's tile with the hottest open sun instead (its yearly air plus 55 x sin E), the same tile at every
    hour, for a scene that needs a herd to find the open sun hot. On this world a tile's air does not change with the
    season, and of the mid-sun tiles with 8 C or more about a third are hot for any herd (a_hot_camp_takes_the_bands_
    hottest_tile; tile 14437, E 35.0, air 8.8 C: none of four herd kinds hot, DirectSun on ArchSmall 2026-12-13)."""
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
    mid, best, best_day, best_hot, warmest = (band[0] + band[1]) / 2.0, None, None, None, None
    # Daylight: the fixed sun stands still, but vanilla's sky glow follows each tile's local clock, so a tile at local
    # night is dark (skyGlow 0, crops resting, panels dim; DirectSun visit 1, Steve2 2026-12-11). Prefer a tile whose
    # local hour is now 9-13: hour = the current map's hour + (time zone - its time zone), time zone = round(long / 15).
    g = call(s, "jawa/glow_at", cells="0,0")
    here = call(s, "jawa/map_info").get("tile")
    h0, lon0 = num(g.get("hour")), None
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if str(row.get("tile")) == str(here):
                lon0 = num(row.get("long"))
                break
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            try:
                # jawa/world_tile_export's columns: tile, lat, long (read live on Steve2, DirectSun visit 1, 2026-12-11)
                tid, lat, lon = int(row["tile"]), math.radians(float(row["lat"])), math.radians(float(row["long"]))
            except (KeyError, ValueError):
                continue
            if tid in avoid or tid in KEEP_TILES or "ocean" in str(row.get("biome", "")).lower() or "lake" in str(row.get("biome", "")).lower():
                continue
            if max_air is not None and not (num(row.get("temperature")) is not None and num(row["temperature"]) <= max_air):
                continue
            c = math.sin(lat) * math.sin(slat) + math.cos(lat) * math.cos(slat) * math.cos(lon - slon)
            e = 90.0 - math.degrees(math.acos(max(-1.0, min(1.0, c))))
            if min_air is not None and not (num(row.get("temperature")) is not None and num(row["temperature"]) >= min_air):
                # Each game's world is its own: ArchBig's and Steve1's have no 8 C tile under a low sun (warmest 1.8 C
                # and 0.2 C, DirectSun rehearsal 9). Keep the band's warmest tile for the scene that finds none.
                air = num(row.get("temperature"))
                if air is not None and band[0] + 1 <= e <= band[1] - 1 and (warmest is None or air > warmest[0]):
                    warmest = (air, tid, e)
                continue
            if band[0] + 1 <= e <= band[1] - 1 and (best is None or abs(e - mid) < best[0]):
                best = (abs(e - mid), tid, e)
            air = num(row.get("temperature"))
            if hottest and band[0] + 1 <= e <= band[1] - 1 and air is not None:
                felt = air + ZENITH_C * math.sin(math.radians(e))
                if best_hot is None or felt > best_hot[0]:
                    best_hot = (felt, tid, e)
            if band[0] + 1 <= e <= band[1] - 1 and h0 is not None and lon0 is not None:
                hour = (h0 + round(math.degrees(lon) / 15.0) - round(lon0 / 15.0)) % 24
                if 9.0 <= hour <= 13.0 and (best_day is None or abs(e - mid) < best_day[0]):
                    best_day = (abs(e - mid), tid, e)
    if best is None and warmest is not None and not hottest:
        print("NOTE tile_in_band %s: no tile reaches a yearly air of %s C; the band's warmest is tile %d at %.1f C" % (
            band, min_air, warmest[1], warmest[0]), flush=True)
        return warmest[1], warmest[2]
    need(best, "no land tile with the sun between %s degrees%s" % (band, "" if min_air is None and max_air is None else
                                                                    " and a yearly air of %s to %s C" % (min_air, max_air)))
    if hottest:
        need(best_hot, "no land tile with the sun between %s degrees carries a yearly air in the world tile export" % (band,))
        return best_hot[1], best_hot[2]
    if best_day is None:
        print("NOTE tile_in_band %s: no tile at local day (hour %s at long %s); the map may be dark" % (band, h0, lon0),
              flush=True)
    return (best_day or best)[1], (best_day or best)[2]


def map_tiles(s):
    """-> [(index, tile)] of every map of the game, in index order (Map.Index is the place in Find.Maps)."""
    r = call(s, "jawa/read_paths", reads=json.dumps([{"of": "game", "path": "maps.Count"}]))
    v = (r.get("values") or [{}])[0]
    need(v.get("state") == "ok", "cannot count the maps: %s" % json.dumps(r)[:200])
    n = int(num(v.get("v")))
    if n <= 0:
        return []
    r = call(s, "jawa/read_paths", reads=json.dumps(
        [{"of": "game", "path": "maps[%d].info.parent.tile.tileId" % i} for i in range(n)]))
    vs = r.get("values") or []
    need(len(vs) == n and all(x.get("state") == "ok" for x in vs), "cannot read the maps' tiles: %s" % json.dumps(r)[:200])
    return [(i, int(num(x.get("v")))) for i, x in enumerate(vs)]


def drop_maps(s, keep_first=True, tile=None):
    """Drops the test maps an earlier scene or step left (jawa/map_drop): every map but the first (the quicktest home),
    or only the maps on `tile`. A map left on a tile is handed back by the next generate on that tile with its staging
    still standing (DirectSun visit 1, Steve2 2026-12-11: four sites read a shade tent and a roof of an earlier scene)."""
    for i, t in reversed(map_tiles(s)):
        if (tile is None and keep_first and i == 0) or (tile is not None and t != tile) or t in KEEP_TILES:
            continue
        r = call(s, "jawa/map_drop", mapIndex=i, notifyPlayer=False)
        need(r.get("success") and r.get("mapCountAfter") == r.get("mapCountBefore", 0) - 1,
             "jawa/map_drop of map %d (tile %d) did not take: %s" % (i, t, json.dumps(r)[:200]))


def name_settlements(s):
    """Names every player settlement and closes any naming dialog: an unnamed test settlement raises
    Dialog_NamePlayerFactionAndSettlement, which pauses the clock (safe_advance stops on modal_stuck) and was open on
    Steve2 when an advance read the earlier map (DirectSun visit 1, 2026-12-11)."""
    r = call(s, "jawa/name_colony")
    need(r.get("success"), "the test settlements could not be named: %s" % json.dumps(r)[:200])
    w = call(s, "jawa/window_list_close", action="close", typeName="Dialog_NamePlayer", closeAll=True)
    need(w.get("success") is not False or "no open window" in str(w.get("message") or "").lower(),
         "a naming dialog stays open: %s" % json.dumps(w)[:200])


# The standing map of each scene (his order of 2026-12-14, 11:14 PM PST: "move to saved maps that are tightly controlled
# for testing purposes"). Run by its own entry point (main), a scene's map_at loads the save that holds the map it asked
# for, generated once, its sky settled Clear, before anything of the scene stood on it; the first run makes that save.
# A fresh random map each run made the verdict partly the map's luck (scene_sun_by_height FAIL 1 run in 9 on ArchBig,
# the crown scene FAIL in the afternoon and PASS in the evening, 2026-12-14). The save's name carries the scene, the
# map's place in the scene, a hash of the asking arguments (a changed ask is a new map, never a stale one: the closed
# list's `placement`) and the tile. The cast is built on the standing map in each run: every DirectSun claim reads how
# the grid or a pawn answers a placement in the run (a lee after a wall goes up, Heatstroke over the advance, a crown
# gone after felling), which a save of the staged cast would skip. Inside the quiet range (KEEP_TILES set) the range's
# world stands and map_at generates as before.
STANDING = {"on": False, "scene": None, "n": 0}
STANDING_PREFIX = "DS_MAP_"


def _scene_of_stack():
    f = sys._getframe(1)
    while f is not None:
        if f.f_code.co_name.startswith(("scene_", "check_")):
            return f.f_code.co_name
        f = f.f_back
    return None


def standing_stem(scene, n, ask):
    import hashlib
    h = hashlib.sha1(json.dumps(ask, sort_keys=True, default=list).encode()).hexdigest()[:6]
    return "%s%s_%d_%s_t" % (STANDING_PREFIX, scene[len("scene_"):] if scene.startswith("scene_") else scene, n, h)


SAVES_SEEN = {"names": None}    # the game's save names, listed once per run (Steve2 held 14 pages: 56 calls, 5-8 s a run)


def saves_named(s, stem):
    """-> the save names of the game that start with stem (rimworld/list_saves, every page, once per run; a standing
    save this run makes is added to the list by map_at)."""
    if SAVES_SEEN["names"] is None:
        at, out = 0, []
        while True:
            r = call(s, "rimworld/list_saves", offset=at)
            need(r.get("success") is not False and isinstance(r.get("saves"), list), "the saves could not be listed: %s" % (
                json.dumps(r)[:200]))
            out += [str(x.get("name")) for x in r["saves"]]
            nxt = (r.get("page") or {}).get("nextOffset")
            if not nxt or nxt <= at:
                break
            at = nxt
        SAVES_SEEN["names"] = out
    return [n for n in SAVES_SEEN["names"] if n.startswith(stem)]


# The quiet of a standing map (version 1): made once, before its save. A loaded standing map replays its save's random
# state, so a storyteller Infestation under the staged massif's thick roof came again on every load and its insects
# destroyed the panels of scene_panels_in_shade (Steve2 2026-12-15: three ChunkSlagSteel where the panels stood,
# Megaspider and Spelopede under LordJob_DefendAndExpandHive on the scene's map and on the quicktest home map).
STANDING_QUIET = 2
# The calm of a run by the entry point: storyteller, random mental states and diseases and every incident off, wild
# arrivals stopped (jawa/quiet_site action=calm). The scenes set their own weather (Overcast, Clear) and conditions
# (the Cold Snap), so those two controls are the scenes' own.
CALM_EXCEPT = "weather,game_conditions"
CALM_MINUTES = 240      # the bridge's longest lease; danger: a calm that outlives its run is released by main's end


def map_ids(s):
    """-> [(tile, uniqueID)] of every map of the game, in index order."""
    tiles = map_tiles(s)
    r = call(s, "jawa/read_paths", reads=json.dumps([{"of": "game", "path": "maps[%d].uniqueID" % i} for i, _ in tiles]))
    vs = r.get("values") or []
    need(len(vs) == len(tiles) and all(x.get("state") == "ok" for x in vs), "cannot read the maps' ids: %s" % json.dumps(r)[:200])
    return [(t, int(num(x.get("v")))) for (_, t), x in zip(tiles, vs)]


def hold_calm(s, action="calm", clear=False, map_id=-1):
    """jawa/quiet_site calm (or reassert after a load) with the scenes' own weather and conditions excepted; the reply's
    storyteller and incident gate must read HELD or CALM, else UNMEASURED (the run would not be quiet). The other controls
    are printed, not required: a hostile already on the map reads NOT_CALM here, and make_quiet's census decides a save."""
    kw = dict(action=action, clear=clear, mapId=map_id)
    if action == "calm":
        kw.update(weather="Clear", minutes=CALM_MINUTES, **{"except": CALM_EXCEPT})
    r = call(s, "jawa/quiet_site", **kw)
    ctl = {c.get("name"): c.get("status") for c in r.get("controls") or []}
    held = ("HELD", "CALM")
    need(ctl.get("storyteller") in held and ctl.get("incident_gate") in held,
         "the game could not be held calm (%s): storyteller %s, incident gate %s: %s" % (
             action, ctl.get("storyteller"), ctl.get("incident_gate"), json.dumps(r)[:200]))
    loud = sorted(n for n, v in ctl.items() if v not in held + ("EXCEPTED",))
    if loud:
        print("NOTE calm %s: %s" % (action, ", ".join("%s %s" % (n, ctl[n]) for n in loud)), flush=True)
    return r


def make_quiet(s, tile):
    """Before a standing map is saved: every map cleared of hostiles, predators, arrivals and threat structures in place
    (quiet_site calm clear on each map, the scene's map last, so the calm stands on it), and a census of every map that
    reads no hostile (jawa/site_census walks each lord's pawns too). No map is dropped: the quicktest home holds the
    colony's colonists, and a save with no colonist left ends its game about 400 ticks after the load (vanilla GameEnder;
    'Game Over' stopped scene_creature_lee_moves on Steve2 2026-12-15 when the home map had been dropped)."""
    ids = map_ids(s)
    for t, uid in ids:
        if t != tile:
            hold_calm(s, "calm", clear=True, map_id=uid)
    hold_calm(s, "calm", clear=True)
    # What map generation sealed away (ancient soldiers asleep in caskets, dormant and fogged) is not cleared by the
    # calm; it vanishes here, with no death and no corpse, its casket left (ArchSmall 2026-12-15: six AncientSoldier
    # on the quicktest home map held every scene_drawn_shade run UNMEASURED). Awake hostiles stay for the census.
    for _, uid in ids:
        k = call(s, "jawa/kill_hostiles", mapId=uid, hiddenOnly=True)
        need(k.get("success") is not False, "the sealed hostiles of map %s could not be cleared: %s" % (
            uid, json.dumps(k)[:200]))
        if k.get("killed"):
            print("QUIET map %s: %s sealed hostile(s) vanished %s" % (uid, k.get("killed"), [
                p.get("kind") or p.get("id") for p in (k.get("killedPawns") or [])][:6]), flush=True)
    c = call(s, "jawa/site_census")
    hostile = [h.get("id") for m in c.get("maps") or [] for h in m.get("hostiles") or []]
    need(c.get("success") is not False and isinstance(c.get("maps"), list) and not hostile,
         "the standing map is not quiet before its save: hostiles %s" % hostile[:6])


def map_at(s, band, biome, hilliness="Flat", avoid=(), max_air=None, min_air=None, hottest=False, prep=None):
    """The scene's test map of `biome` on a tile whose E lies in band (and whose yearly air temperature is at most
    max_air, when given), made current: its standing map when the scene runs by its own entry point (STANDING above),
    else a fresh generated one. prep(s): the map's own preparation (a condition and its lerp), run once on a fresh map
    after its sky is held Clear; the standing map holds it done. -> map_info."""
    scene = _scene_of_stack() if STANDING["on"] and not KEEP_TILES else None
    if scene is None:
        mi = fresh_map_at(s, band, biome, hilliness, avoid, max_air, min_air, hottest)
        if prep is not None:
            looked(A.hold_sky_clear, s, biome)
            prep(s)
        return mi
    if STANDING["scene"] != scene:
        STANDING.update(scene=scene, n=0)
    STANDING["n"] += 1
    stem = standing_stem(scene, STANDING["n"], [band, biome, hilliness, sorted(avoid), max_air, min_air, hottest,
                                                getattr(prep, "__name__", None), STANDING_QUIET])
    have = sorted(saves_named(s, stem))
    if have:
        name = have[-1]
        r = call(s, "rimworld/load_game_ready", saveName=name, timeoutMs=280000, readiness="mapData", pauseIfNeeded=True)
        need(r.get("success"), "the standing map %s did not load: %s" % (name, json.dumps(r)[:200]))
        # load_game_ready(mapData) answers while the game is still MapInitializing, its saved map not yet current
        # (map_info read tile -1, and a clock advance was refused: Steve2 2026-12-14)
        want, mi, state = name[len(stem):], {}, None
        for _ in range(240):
            state = (call(s, "rimworld/get_game_info").get("state") or {}).get("programState")
            mi = call(s, "jawa/map_info") if state == "Playing" else {}
            if str(mi.get("tile")) == want:
                break
            time.sleep(0.25)    # wait-for: the loaded game to play with its saved map current (a poll, ended by both)
        need(str(mi.get("tile")) == want, "the standing map %s loaded with tile %s current (program %s)" % (
            name, mi.get("tile"), state))
        name_settlements(s)
        hold_calm(s, "reassert")    # a load makes a new Game: the calm's switches are set on it again
        print("STANDING MAP loaded %s" % name, flush=True)
        return mi
    mi = fresh_map_at(s, band, biome, hilliness, avoid, max_air, min_air, hottest)
    looked(A.hold_sky_clear, s, scene)
    if prep is not None:
        prep(s)
    make_quiet(s, mi.get("tile"))
    name = "%s%s" % (stem, mi.get("tile"))
    r = call(s, "rimworld/save_game", saveName=name)
    need(r.get("success"), "the standing map %s could not be saved: %s" % (name, json.dumps(r)[:200]))
    if SAVES_SEEN["names"] is not None:
        SAVES_SEEN["names"].append(name)
    print("STANDING MAP made %s" % name, flush=True)
    return mi


def fresh_map_at(s, band, biome, hilliness="Flat", avoid=(), max_air=None, min_air=None, hottest=False):
    """Generates a fresh test map of `biome` on a tile whose E lies in band (and whose yearly air temperature is at most
    max_air, when given) and makes it current. -> map_info."""
    tile, _ = tile_in_band(s, band, avoid, max_air=max_air, min_air=min_air, hottest=hottest)
    drop_maps(s, tile=tile)
    w = call(s, "jawa/world_tile_set", tiles=str(tile), biome=biome, hilliness=hilliness)
    call(s, "jawa/world_commit")
    g = call(s, "jawa/world_tile_map_generate", tile=tile, sizeX=MAP_SIZE, sizeZ=MAP_SIZE, biome=biome)
    need(w.get("success") and g.get("success") and g.get("mapId") is not None,
         "a %s map on tile %s: tile_set %s, generate %s" % (biome, tile, w.get("success"), json.dumps(g)[:200]))
    call(s, "jawa/set_current_map", mapId=g["mapId"])
    name_settlements(s)
    mi = call(s, "jawa/map_info")
    need(mi.get("tile") == tile, "the current map is not the generated one (tile %s, want %s)" % (mi.get("tile"), tile))
    if KEEP_TILES:
        # inside the range nothing calms a fresh map; a standing map's quiet and census decide its save (make_quiet)
        vanish_hostiles(s, "the generated map")
    return mi


def vanish_hostiles(s, where):
    """Every hostile pawn of the current map vanishes, awake or sealed, with no corpse. Inside the range nothing calms a
    scene's fresh map: a Mountainous map's hive woke with it and its insects took sc_band_takes_heat_and_light's open
    panel during the foil (DirectSun rehearsals on ArchSmall 2026-12-16; selftest a_fresh_range_map_keeps_no_hostile)."""
    k = call(s, "jawa/kill_hostiles", hiddenOnly=False, destroyCorpses=True)
    need(k.get("success") is not False, "the hostiles of %s could not be cleared: %s" % (where, json.dumps(k)[:200]))
    if k.get("killed"):
        print("QUIET %s: %s hostile(s) vanished %s" % (where, k.get("killed"), [
            p.get("kind") or p.get("def") or p.get("id") for p in (k.get("killedPawns") or [])][:6]), flush=True)


def clear_map_rock(s, size):
    """The whole map loses its roof and its buildings (rock, a hive), items and filth, then every hostile left by them
    (a hive's insects outlive the hive)."""
    whole = "0,0,%d,%d" % (size[0], size[1])
    call(s, "jawa/set_roof_batch", ops="None:" + whole, roofDef="None")
    d = call(s, "jawa/destroy_batch", rects=whole, categories="Building,Item,Filth")
    need(d.get("success") is not False, "the map's rock could not be cleared: %s" % json.dumps(d)[:200])
    vanish_hostiles(s, "the cleared map")


def adult(s, c, apparel_off=True):
    pid = looked(A.adult_colonist, s, c)
    if apparel_off:     # a random colonist's hat or cloak would change its own sun load
        call(s, "jawa/pawn_gear", pawn=pid, action="clear", clearWhat="apparel")
    return pid


def hold(s, *pids):
    """Drafts each staged colonist so it stands on its cell: an undrafted colonist wanders off its roof, sand or paving
    in a long wait (DirectSun visit 1, Steve2 2026-12-11: the roofed colonist read the open one's Heatstroke)."""
    for pid in pids:
        r = call(s, "jawa/set_draft", pawnId=pid, drafted=True)
        need(r.get("success") is not False, "%s could not be drafted: %s" % (pid, json.dumps(r)[:160]))


def keep_held(s, pid, cell):
    """Before a read of a colonist that a long scene holds on `cell`: drafts it anew and, when it has left the cell, walks
    it back drafted. The game undrafts a drafted colonist that has only waited for 10,000 ticks (AutoUndrafter: TicksGame
    less its last tick of doing anything), and a declared clock jump passes that at once; freed, the settings camp's
    open colonist took an idle job and left for shade, and the heat part read gone under the row then being read
    (offset 31.5 -> 0.0, job Meditate from JobGiver_IdleJoy at another cell: DirectSun rehearsal on ArchSmall
    2026-12-12). Undrafting and drafting restarts that wait."""
    for drafted in (False, True):
        r = call(s, "jawa/set_draft", pawnId=pid, drafted=drafted)
        need(r.get("success") is not False, "%s could not be %s: %s" % (pid, "drafted" if drafted else "undrafted", json.dumps(r)[:600]))
    at = where(s, pid)
    need(at is not None, "the held colonist %s is not on the map" % pid)
    if at != tuple(cell):
        # advance-for: a cap, not a wait: the walk ends on the tick the colonist stands on its cell (walk_trace)
        back = walk_trace(s, pid, cell, drafted=True, ticks=3000)
        need(back and back[-1] == tuple(cell), "the held colonist %s did not come back to %s from %s: %s" % (pid, cell, at, back[-3:]))


def site(s, size):
    """A.find_site after clearing rock, chunks and roof from each square it tries: on a mountainous map every square
    held natural rock or roof (DirectSun visit 1, Steve2 2026-12-11). -> (cx, cz)."""
    # the whole map, not each square: rock left outside a square cast its mountain band into it (the cold IceSheet map
    # and the settings camp read no open square, visit 1, Steve2 2026-12-11)
    clear_map_rock(s, size)
    return looked(A.find_site, s, size)


# a map's local hours when vanilla's sky glow is full: crops grow, panels run. Noon, not the morning: at local hour 10
# the camp's open rice read 'Growth rate: 0% (needs light level 51%)' (DirectSun rehearsal on Steve1 2026-12-12)
DAY = (11.0, 13.0)
DAY_TICKS, YEAR_TICKS = 60000, 60 * 60000      # GenDate.TicksPerDay, TicksPerYear
QUARTER_TICKS = 15 * DAY_TICKS                 # a quadrum, the game's season step
LIT_SKY = 0.6                                  # above rice's need of light (minGlow 0.51: 'needs light level 51%')
# A tile's yearly air, at least, for a scene that reads crops. On this world the air follows the sun: of 3231 land tiles
# under a low sun the median stands at -22 C and 96 reach 8 C (world tile export of ArchSmall, 2026-12-12); a crop grows
# at temperature / 6 of its rate below 6 C and not at all at 0 C ('temperature growth multiplier 40%' at 2.4 C)
GROW_AIR = 8.0


GROW_TEMP = 6.0                                # a crop grows at temperature / 6 of its rate below 6 C


def outdoor_temp(s, settle=False):
    """The map's outdoor air now (settle: a few ticks on, after a clock jump), or None when unreadable."""
    if settle:
        looked(A.advance, s, 60)
    return num(call(s, "jawa/cell_temperature", cell="0,0").get("outdoorTemp"))


LEAF_TEMP = 10.0                               # a tree keeps its leaves above this air (vanilla leaflessTemperatureThresh is 8 C)


def season_grows(sky, temp, need=GROW_TEMP):
    return (sky is None or sky >= LIT_SKY) and (temp is None or temp >= need)


def season_score(sky, temp, need=GROW_TEMP):
    """How far a quarter is from letting a crop grow: 1.0 when its noon sky is lit and its air at least `need`."""
    return min((sky or 0.0) / LIT_SKY, 1.0) * min(max(temp if temp is not None else need, 0.0) / need, 1.0)


def _jump(s, ahead, why):
    t0 = num(call(s, "jawa/time_clock").get("ticksGame"))
    need(t0 is not None, "the game's tick count is unreadable")
    r = call(s, "jawa/time_set_ticks", ticks=int(t0) + int(ahead), timeException=True, why=why)
    need(r.get("success"), "the clock could not be moved: %s" % json.dumps(r)[:200])


def at_local_day(s, need_temp=GROW_TEMP):
    """Moves the clock forward to the current map's local hour 12 when the map stands outside DAY, then, when the noon
    sky is too dark for a crop, to the tile's lit season, and reads the hour back. The fixed sun does not move with the
    clock, but vanilla's sky glow follows each tile's local clock, so a map at local night is dark: rice rests and
    panels give nothing (DirectSun visit 1, Steve2 2026-12-11: 'missing sown plants', 'camp rice missing', panel outputs
    all 0.0; no land tile was at local day). Declared clock jumps (jawa/time_set_ticks with timeException): nothing is
    simulated over the skipped time. -> the local hour."""
    g = call(s, "jawa/glow_at", cells="0,0")
    h = num(g.get("hour"))
    need(h is not None, "the map's local hour is unreadable: %s" % json.dumps(g)[:160])
    jumped = not DAY[0] <= h <= DAY[1]
    if jumped:
        ahead = int(round(((12.0 - h) % 24.0) * 2500))
        if h > DAY[1]:
            # past the day's window the next noon is tomorrow's, and a scene that reads at noon 31 times (the settings
            # camp) moved the calendar a month on: the season turned and the camp's tile froze (DirectSun on ArchSmall
            # 2026-12-12: Fall, -7.5 C, the rice at rest and then gone). The jump lands on today's date a year on (60
            # days of 60,000 ticks), so only the ticks a scene plays move the calendar.
            ahead += YEAR_TICKS - DAY_TICKS
        _jump(s, ahead, "DirectSun scene: the test map stands outside its local day (hour %.1f); the light scenes read "
                        "crops and panels at local day" % h)
        g = call(s, "jawa/glow_at", cells="0,0")
        h = num(g.get("hour"))
        need(h is not None and DAY[0] <= h <= DAY[1], "the map is not at local day after the clock moved: hour %s" % h)
    # A low-sun tile lies far from the substellar point, at a high latitude, and vanilla's sky glow follows latitude and
    # the day of the year: in its dark season the noon sky is dark and the open crop rests ('needs light level 51%', sky
    # glow 0.0 at hour 12.0: DirectSun rehearsal on ArchSmall 2026-12-12). The other three quarters of the year are
    # read at the same hour, and the clock stays in the brightest; the year-keeping jump above then holds that season.
    sky, temp = num(g.get("skyGlow")), outdoor_temp(s, settle=jumped)
    if not season_grows(sky, temp, need_temp):
        seen = [(sky, temp)]
        for _ in range(3):
            _jump(s, QUARTER_TICKS, "DirectSun scene: the test map's noon sky is dark or its air too cold for a crop in this "
                                    "season (sky glow %s, air %s C); the light scenes read crops in the tile's growing season"
                  % (sky, temp))
            seen.append((num(call(s, "jawa/glow_at", cells="0,0").get("skyGlow")) or 0.0, outdoor_temp(s, settle=True)))
        best = max(range(4), key=lambda k: season_score(*seen[k], need=need_temp))
        if best != 3:
            _jump(s, (best + 1) * QUARTER_TICKS, "DirectSun scene: back to the best quarter of the year (sky glow and air "
                                                 "by quarter %s)" % seen)
        h = num(call(s, "jawa/glow_at", cells="0,0").get("hour"))
        need(h is not None and DAY[0] <= h <= DAY[1], "the map left its local day while its growing season was sought: hour %s" % h)
    return h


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


MOVING_REFRESH = (60, 30)     # RM_MapComponent_ShadeGrid: MovingShadeRefreshTicks, and the tick of a period it refreshes in


def at_moving_refresh(s):
    """Runs the clock on to the tick in which the mod writes its moving shade (TicksGame % 60 == 30), so that a creature's
    cell read next, with no advance between, is the cell its lee was written from. The mod writes that layer once in 60
    ticks and a harrok wanders: a cell read at any other tick can be one it stepped onto since, with the lee still by the
    cell before ("readout mismatches: moving->''" on the real build, DirectSun rehearsal 8, ArchSmall 2026-12-13)."""
    period, at = MOVING_REFRESH
    for _ in range(3):
        now = A.tick(s)
        need(now is not None, "the game's tick count is unreadable")
        if now % period == at:
            return now
        looked(A.advance, s, (at - now) % period)
    unmeasured("the clock did not stop in the moving-shade refresh tick (tick %s, wanted %% %d == %d)" % (now, period, at))


def walk_trace(s, pid, dest, drafted, ticks=1500, step=6):
    """Orders pid to walk to dest (drafted or not) and samples its cell every `step` ticks (a colonist crosses a cell in
    about 13 ticks at walking speed, so no cell is missed). drafted None: an animal, which has no drafter, so its draft is
    left alone and order_pawn orders it undrafted (the harrok's set_draft was refused: DirectSun rehearsal on Steve1
    2026-12-12). -> the list of distinct cells walked, in order."""
    if drafted is not None:
        d = call(s, "jawa/set_draft", pawnId=pid, drafted=bool(drafted))
        need(d.get("success") is not False, "set_draft %s of %s failed: %s" % (bool(drafted), pid, json.dumps(d)[:160]))
    o = call(s, "jawa/order_pawn", pawnId=pid, x=dest[0], z=dest[1], draft=bool(drafted), waitTicks=1)
    need(o.get("success") is not None or o.get("pawns"), "order_pawn gave no answer: %s" % json.dumps(o)[:200])
    cells, left = [], ticks
    home = call(s, "jawa/map_info").get("mapId")    # read once: each advance below ends with the map read back as home
    while left > 0:
        looked(A.advance, s, step, home=home)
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


def _plain(v):
    """v with every dict key a string: a record keyed by cell tuples broke json.dump after every component had passed
    (scene_band_takes_heat_and_light, DirectSun visit 1, Steve2 2026-12-11)."""
    if isinstance(v, dict):
        return {(k if isinstance(k, (str, int, float, bool)) or k is None else str(k)): _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    return v


def write_result(name, t):
    rows = [dict(name=c.name, verdict=c.verdict, detail=str(c.detail)[:600],
                 evidence=_plain([e for e in c.evidence][-12:])) for c in t.components]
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
    cx, cz = site(s, (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE))   # lays Soil: no glare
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
    hold(s, *pids.values())     # the open colonist wandered into shade before the foil (visit 1: open 7.95 C)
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
        # independent: stage_cover stages its own fresh map; reads nothing the start row made
        with t.component("cover_high_sun", independent=True):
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

    def growth_line(s, thing_id):
        """-> the crop's inspect line that starts 'Growth rate' (the reasons it rests, whole), or None."""
        r = call(s, "jawa/inspect_string", thingIds=thing_id, limit=1)
        for th in r.get("things") or []:
            for line in th.get("inspect") or []:
                if re.search(r"growth rate:\s*([0-9.]+)\s*%", str(line).lower()):
                    return str(line)
        return None

    def growth_rate(s, thing_id):
        # vanilla: "Growth rate: 0% (resting, needs light level 51%, ...)"; the old split-and-strip read the
        # last field and returned None on every resting line (DirectSun visit 1, Steve2 2026-12-11)
        line = growth_line(s, thing_id)
        m = re.search(r"growth rate:\s*([0-9.]+)\s*%", str(line).lower()) if line else None
        return float(m.group(1)) if m else None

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
        mi = map_at(s, E_MID, "Desert", hilliness="Mountainous", min_air=GROW_AIR)
        looked(A.hold_sky_clear, s, "camp")
        at_local_day(s)
        e, sdir = assert_fixed_sun(s, E_MID)
        size = (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE)
        cx, cz = site(s, size)
        dx, dz = sdir
        # site() clears the map's own rock, so the camp's massif is built: 16x16 Sandstone under RoofRockThick in the
        # corner away from the square, its band read on the first cell past its edge down-sun from its centre, where the band is longest (visit 1: no
        # natural massif was left; a corner edge's band is a cell or none)
        mx = 8 if cx > size[0] // 2 else size[0] - 24
        mz = 8 if cz > size[1] // 2 else size[1] - 24
        b0 = call(s, "jawa/build_batch", ops=";".join("Sandstone:%d,%d" % (x, z) for x in range(mx, mx + 16)
                                                      for z in range(mz, mz + 16)))
        r0 = call(s, "jawa/set_roof_batch", ops="RoofRockThick:%d,%d,16,16" % (mx, mz))
        need(b0.get("success") is not False and r0.get("success") is not False,
             "the camp's massif did not build: %s %s" % (json.dumps(b0)[:120], json.dumps(r0)[:120]))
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
        call(s, "jawa/set_plants", ops="Plant_TreeSnagroot:%d,%d,1,1" % tree, growth=1.0)
        call(s, "jawa/set_plants", ops="Plant_Rice:%d,%d,1,1;Plant_Rice:%d,%d,1,1" % (crop_lee + crop_open), growth=0.3,
             clearFirst=False)
        looked(A.advance, s, RECOMPUTE)
        hc, cot = 0.5 * 3.0, 1.0 / math.tan(math.radians(e))     # pine drawn 3 cells, crown height 0.5 x drawn (T1)
        disc = (int(round(tree[0] + dx * min(16.0, hc * cot))), int(round(tree[1] + dz * min(16.0, hc * cot))))
        cell = (cx - 8, cz - 8)
        pid = adult(s, cell)
        # held: undrafted, it walked into the lee, the crown or the band between rows, so its heat part went (DirectSun
        # visit 1, Steve2 2026-12-11: 'heat' gone with mountainShadeEnabled off, and absent with shadeGridEnabled on)
        hold(s, pid)
        crops = call(s, "jawa/list_things", defName="Plant_Rice", rect="%d,%d,%d,%d" % (cx - 10, cz - 10, 21, 21), limit=10)
        ids = {}
        for th in crops.get("things") or []:
            c = (th.get("x"), th.get("z"))
            ids["lee" if c == crop_lee else "open" if c == crop_open else "?"] = th.get("id")
        need("lee" in ids and "open" in ids, "the two crops did not take: %s" % json.dumps(crops)[:200])
        return {"pid": pid, "cell": cell, "lee": lee, "upsun": upsun, "sand": sand, "disc": disc,
                "band": rect_exit((mx, mz, 16, 16), sdir)[1], "crops": ids,
                "E": e, "dir": sdir}

    def strip_heatstroke(s, pid):
        """Removes pid's Heatstroke. -> its severity before (0.0 when it had none). The settings camp reads the open
        colonist's sun offset, not its health; standing in a hot sun through every row's recomputes, unstripped, it died
        and the scene read 'No thing with ThingID ... on any map' (DirectSun rehearsal on Steve1 2026-12-12)."""
        g = call(s, "jawa/pawn_get", pawn=pid)
        hs = [h for p in (g.get("pawns") or []) for h in (p.get("hediffs") or []) if h.get("def") == "Heatstroke"]
        if not hs:
            return 0.0
        r = call(s, "jawa/pawn_health", pawn=pid, action="remove", hediff="Heatstroke")
        need(r.get("success") is not False, "%s: Heatstroke could not be removed: %s" % (pid, json.dumps(r)[:160]))
        return max(num(h.get("severity")) or 0.0 for h in hs)

    def parts(s, camp):
        # the rows' advances (about 2,000 ticks each, and a day) carry the camp past its local day: the crops are read
        # at day, or the light part reads the night, not the row
        at_local_day(s)
        keep_held(s, camp["pid"], camp["cell"])     # after the clock moved: the game frees a colonist that only waits
        stroke = strip_heatstroke(s, camp["pid"])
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
            # unread when the open crop rests (night, or a cold tile): the lee crop cannot then be seen to grow slower
            "light": None if gl is None or go is None or go <= 0.0 else gl < go,
            # sand glare: the sand cell in the lee keeps more sun than the soil cell beside it in the same lee
            "glare": None if r(camp["sand"]).get("exposure") is None or r(camp["lee"]).get("exposure") is None
            else r(camp["sand"]).get("exposure") > r(camp["lee"]).get("exposure") + 0.01,
        }
        return out, {"offsetC": o, "growth": [gl, go], "cells": {str(k): v for k, v in rows.items()},
                     "heatstrokeStripped": stroke,
                     # why a crop rests, whole: night ('needs light level'), cold ('temperature'), or the row
                     "openCrop": ((growth_line(s, camp["crops"]["open"]) or "no growth line") + "; outdoor %s C at %s on map tile %s" % (
                         call(s, "jawa/cell_temperature", cell="%d,%d" % tuple(camp["cell"])).get("outdoorTemp"), camp["cell"],
                         call(s, "jawa/map_info").get("tile"))) if go is not None and go <= 0.0 else None}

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
        # independent: restores the decoy row and god mode before it fails; reads no earlier row's state
        with t.component("off_as_shipped_decoy_and_haze", independent=True):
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
        # independent: stage_camp builds its own map from scratch
        with t.component("stage_camp", independent=True):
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
                pre, ev0 = parts(s, camp)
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
                lost = [k for k in keeps if pre[k] is True and post[k] is None]
                need(not lost, "%s: other rows' part(s) %s could not be read after the row moved (the site, not the row): "
                               "offset %s, crop rates %s" % (name, lost, ev.get("offsetC"), ev.get("growth")))
                took = [k for k in keeps if pre[k] is True and post[k] is False]      # judged where present before
                if never or stayed or took:
                    # the refusal carries what was read: the open colonist's sun offset and place, the crops' rates
                    seen = {"offsetC": [ev0.get("offsetC"), ev.get("offsetC")], "growth": [ev0.get("growth"), ev.get("growth")],
                            "colonist": [where(s, camp["pid"]), call(s, "jawa/pawn_census", ids=camp["pid"], limit=2).get("pawns")]}
                    fail("%s: own part(s) %s absent with the row on; own part(s) %s still present with it off; other "
                         "rows' part(s) %s gone; read before and after: %s" % (name, never, stayed, took, json.dumps(seen)[:700]))
        with t.component("quiet_rows_change_no_part"):
            need(camp is not None, "the camp was not staged")
            pre, _ = parts(s, camp)
            moved = []
            for name in QUIET_ROWS + OFF_AS_SHIPPED:
                on_now = name not in OFF_AS_SHIPPED
                set_rows(t, **{name: not on_now})
                looked(A.advance, s, RECOMPUTE)
                post, ev = parts(s, camp)
                set_rows(t, **{name: on_now})
                lost = [k for k in post if pre[k] is not None and post[k] is None]
                need(not lost, "%s: part(s) %s could not be read (the site, not the row): offset %s, crop rates %s, the open "
                               "crop reads %r" % (name, lost, ev.get("offsetC"), ev.get("growth"), ev.get("openCrop")))
                if post != pre:
                    at = where(s, camp["pid"])
                    moved.append("%s: %s -> %s; read: offset %s, crop rates %s, colonist at %s on %s, weather %s" % (
                        name, pre, post, ev.get("offsetC"), ev.get("growth"), at,
                        None if at is None else json.dumps(sun(s, [at])[1].get(at)),
                        json.dumps((call(s, "jawa/weather_get").get("weather") or {}).get("current"))))
            looked(A.advance, s, RECOMPUTE)
            t._record("quiet rows", moved)
            if moved:
                fail("a row whose part is not on this map changed the shade grid's parts: %s" % moved[:2])
        with t.component("every_row_off_a_day"):
            need(camp is not None, "the camp was not staged")
            base = log_base(s)
            set_rows(t, **{n: False for n in [r[0] for r in ROWS] + QUIET_ROWS})
            # advance-for: the bar's own words, "plays a day" (switches_off_cleanly): one game day is 60,000 ticks
            # in six steps, reading the held colonist at each: a colonist the day took (heat, hunger, an animal) is a site
            # that did not hold, said with its census row, not "could not be undrafted" ten minutes after (rehearsals 15
            # and 16, ArchSmall 2026-12-15: 'No pawn matching' after the day, the cause unread)
            for step in range(6):
                # advance-for: the bar's own words, 'plays a day' (switches_off_cleanly): six steps of the 60,000 ticks of one game day
                looked(A.advance, s, 10000)
                gone = call(s, "jawa/pawn_census", ids=camp["pid"], limit=2)
                rows = gone.get("pawns") or []
                # the census still lists a pawn that died: its row says dead true, spawned false
                if not rows or any(r.get("dead") or r.get("spawned") is False for r in rows):
                    try:
                        hurt = json.dumps(call(s, "jawa/pawn_get", pawn=camp["pid"]).get("pawns"))[:700]
                    except Exception as e:  # noqa: BLE001  the diagnostic must not hide the verdict
                        hurt = "unreadable: %s" % e
                    unmeasured("the held colonist %s was gone %d ticks into the day with every row off; census: %s; "
                               "hediffs: %s; last seen at %s" % (camp["pid"], 10000 * (step + 1), json.dumps(gone)[:500],
                                                                 hurt, camp.get("cell")))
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

    CASTER_DRAWN = 1.5   # RM_TreeCrown.CasterDrawnSize: a plant drawn this many cells at full growth casts a crown

    def caster_defs(s, things):
        """-> the plant defs among `things` that cast a crown, by the mod's own rule (IsShadeTree: drawSize.x x
        visualSizeRange.max >= 1.5), read from one thing of each def. Greentide's trees are RM_* defs, so a name test
        (Plant_Tree*) found none of them."""
        one = {}
        for th in things:
            if th.get("def") and th.get("id") and th["def"] not in one:
                one[th["def"]] = th["id"]
        names = sorted(one)
        reads = []
        for d in names:
            reads += [{"of": "thing:" + one[d], "path": "def.graphicData.drawSize.x"},
                      {"of": "thing:" + one[d], "path": "def.plant.visualSizeRange.max"}]
        if not reads:
            return set()
        r = call(s, "jawa/read_paths", reads=json.dumps(reads))
        vals = r.get("values") or []
        need(len(vals) == len(reads), "read_paths gave %d of %d plant size reads" % (len(vals), len(reads)))
        out = set()
        for k, d in enumerate(names):
            dx, vm = vals[2 * k], vals[2 * k + 1]
            a, b = num(dx.get("v")), num(vm.get("v"))
            need(dx.get("state") == "ok" and vm.get("state") == "ok" and a is not None and b is not None,
                 "the drawn size of %s is unreadable: %s %s" % (d, dx, vm))
            if a * b >= CASTER_DRAWN:
                out.add(d)
        return out

    def stand_window(s, size, half=7):
        """-> (cx, cz, tree cells) of the 15 x 15 window with the most crown casters (caster_defs), or None."""
        r = call(s, "jawa/list_things", group="Plant", limit=20000)
        things = [th for th in r.get("things") or [] if th.get("x") is not None]
        casters = caster_defs(s, things)
        trees = {(th["x"], th["z"]) for th in things if th.get("def") in casters}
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
            # the design's own dense forest (tree_shade_model_2026-10-19 T2: a generated Greentide map, census 0.974):
            # a vanilla rainforest's trees are drawn under 2 cells, so their crowns cover the trunk cell and at most two
            # more, and the stand read 18 % (DirectSun visit 1, Steve2 2026-12-11)
            mi = map_at(s, E_HIGH, "RM_Greentide")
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
            casters = caster_defs(s, left.get("things") or [])
            need(not [x for x in left.get("things") or [] if x.get("def") in casters], "the clearing still holds a tree")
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

    def stage_patches(s, band, biome):
        """Two shade patches 14 cells apart on open ground (two shade tents, shade at any E), hot open sand between."""
        map_at(s, band, biome)
        looked(A.hold_sky_clear, s, "dash")
        e, _ = assert_fixed_sun(s, band)
        mi = call(s, "jawa/map_info")
        cx, cz = site(s, (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE))
        a, b = (cx - 7, cz), (cx + 7, cz)
        r = call(s, "jawa/build_batch", ops="RM_ShadeTent:%d,%d;RM_ShadeTent:%d,%d" % (a + b), stuff="Cloth", faction="player")
        need(r.get("success"), "the shade tents were not built: %s" % json.dumps(r)[:200])
        looked(A.advance, s, RECOMPUTE)
        between = [(cx + k, cz) for k in range(-4, 5)]
        _, rows = sun(s, [a, b] + between)
        need((rows.get(a) or {}).get("shade") and (rows.get(b) or {}).get("shade"), "the patches read no shade")
        need(all(not (rows.get(c) or {}).get("shade") for c in between), "the ground between the patches is not open sun")
        return {"a": a, "b": b, "E": e}

    # advance-for: a heat-driven dash, one recorded run (the herd watch of caf1721784; dashes seen within 2,500 ticks)
    def watch_herd(s, kind, at, ticks=WATCH_TICKS):
        # stage-check-ok: a herd of the animal kinds of HOT_HERDS, never a humanlike pawn
        sp = call(s, "jawa/spawn_pawn", kindDef=kind, x=at[0], z=at[1], faction="none", count=HERD)
        ids = [p.get("id") or p.get("thingId") for p in sp.get("pawns") or [] if isinstance(p, dict)]
        need(len(ids) == HERD, "the herd of %s did not spawn: %s" % (kind, json.dumps(sp)[:200]))
        # one run of the clock, recorded: each animal's cell and job as it changes (recorded_run)
        jobs, cells = herd_tracks(recorded_run(s, ticks, herd_probes(ids)), ids)
        dashed = sorted(i for i in ids if any("RM_ShadeDash" in j for j in jobs[i]))
        # what a run with no dash saw, for its refusal: each animal's job defs in order of first sight, its distinct
        # jobs (its thinks) and its first and last cell
        seen = {}
        for i in ids:
            names = []
            for j in jobs[i]:
                nm = j.rsplit("#", 1)[0]
                if nm not in names:
                    names.append(nm)
            seen[i] = {"jobs": names, "thinks": len(set(jobs[i])), "from": cells[i][:1], "to": cells[i][-1:]}
        for i in ids:   # the herd leaves with the fixture: a vanished pawn is no corpse in the next read
            call(s, "jawa/pawn_force_incapacitate", pawn=i, action="vanish")
        return {"dashed": dashed, "samples": sum(len(v) for v in jobs.values()), "jobs": {i: sorted(set(v)) for i, v in jobs.items()},
                "seen": seen}

    # most heat-hardy first; Muffalo is the cold-adapted one. Deer left (2026-12-13): Cherry Picker cuts its race.
    HOT_HERDS = ("Dromedary", "Alpaca", "Muffalo")

    def open_sun_is_hot(s, pid):
        """The mod's own test of a dash's opportunity: RM_ShadeHop.OpenSunIsHot (felt open sun above the pawn's safe max)."""
        r = looked(A.static, s, "RimMandrake.CreatureBehaviors.RM_ShadeHop", "OpenSunIsHot", "%s|current" % pid)
        need(str(r).lower() in ("true", "false"), "OpenSunIsHot(%s) unread: %r" % (pid, r))
        return str(r).lower() == "true"

    def hot_herd_kind(s, at):
        """The first kind of HOT_HERDS for which the open sun of this map is hot (one probe each, vanished after). A
        Dromedary under a low sun (E 8-20) is not hot, so by the mod's design it never dashes (RM_ShadeHop.OpenSunIsHot;
        DirectSun rehearsal on ArchBig 2026-12-12: 'low_hot: no hot-tile herd dash observed'). None: no kind is hot."""
        for kind in HOT_HERDS:
            sp = call(s, "jawa/spawn_pawn", kindDef=kind, x=at[0], z=at[1], faction="none", count=1)
            ids = [p.get("id") or p.get("thingId") for p in sp.get("pawns") or [] if isinstance(p, dict)]
            need(ids and ids[0], "the probe %s did not spawn: %s" % (kind, json.dumps(sp)[:160]))
            try:
                hot = open_sun_is_hot(s, ids[0])
            finally:
                call(s, "jawa/pawn_force_incapacitate", pawn=ids[0], action="vanish")
            if hot:
                return kind
        return None

    @suite.chain("scene_animals_dash", tick_cap=120000)
    def scene_animals_dash(t):
        s = bind(t)
        with t.component("start_small_list"):
            assert_small_list(s)
        # The hot-sun fixture: a herd under a high sun that is hot for it. The kind is the first of HOT_HERDS that the
        # open sun of THIS map heats (hot_herd_kind): which high tile a run takes follows the clock, and on a mild one the
        # sun is not hot for a Dromedary, which then never dashes by the mod's design (tile 100491, E 74.5, air 27.5 C:
        # OpenSunIsHot False for a Dromedary, True for Deer; DirectSun rehearsal on ArchSmall 2026-12-13). The ullai of
        # the Pyrelands fixture needs the Pyrelands mod, which is not on the Direct Sun small list.
        hot = {}

        def hot_kind_here(st, what):
            kind = hot_herd_kind(s, st["a"])
            need(kind is not None, "%s: no kind of %s finds the open sun hot on this map (E %.1f; COULD NOT LOOK: a cool "
                 "map)" % (what, list(HOT_HERDS), st["E"]))
            return kind

        with t.component("hot_sun_herd_dashes"):
            st = stage_patches(s, E_HIGH, "Desert")
            kind = hot_kind_here(st, "hot sun")
            got = watch_herd(s, kind, st["a"])
            hot.update(st, kind=kind)
            t._record("hot sun E %.1f, %s: %s" % (st["E"], kind, got), got)
            need(got["samples"] > 0, "no census sample of the herd")
            # scenes.json: "a run with no dash on a hot-sun map is COULD NOT LOOK, never PASS"
            need(got["dashed"], "no dash in %d ticks under a hot sun (COULD NOT LOOK: the %s herd never left its patch: "
                 "%s)" % (WATCH_TICKS, kind, json.dumps(got.get("seen"))))
        # independent: stages its own TemperateForest map and herd
        with t.component("forest_herd_dashes", independent=True):
            map_at(s, E_HIGH, "TemperateForest")
            looked(A.hold_sky_clear, s, "forest herd")
            assert_fixed_sun(s, E_HIGH)
            mi = call(s, "jawa/map_info")
            centre = (int((mi.get("sizeX") or MAP_SIZE) / 2), int((mi.get("sizeZ") or MAP_SIZE) / 2))
            # the herd starts in open sun, with the forest's crowns round it to dash to: an animal that spawns in a
            # crown's shade has no sun to leave (DirectSun rehearsal 10, ArchBig 2026-12-14)
            # a dash reaches as far as the animal can cross open sun and meet its heat budget: 3 cells at least, more on a
            # hotter map (RM_SunHeatExtension.minDashCells), so the clearing is 3 x 3, its crowns within reach: the
            # 13 x 13 one left the Alpaca herd waiting where it stood (DirectSun diagnostic rehearsal, ArchBig 2026-12-14)
            for off in ((0, 0), (10, 0), (-10, 0), (0, 10), (0, -10)):
                spot = (centre[0] + off[0], centre[1] + off[1])
                call(s, "jawa/set_plants", ops="CLEAR:%d,%d,3,3" % (spot[0] - 1, spot[1] - 1))
                looked(A.advance, s, RECOMPUTE)
                if open_cells(s, [spot]):
                    centre = spot
                    break
            else:
                unmeasured("forest: no cleared spot of the map reads open sun (crowns shade every one)")
            # the kind this forest's open sun heats (hot_herd_kind): a Muffalo is not hot on every high tile (DirectSun
            # rehearsal 9, ArchBig 2026-12-14: 'no dash in the forest under a high sun'); Deer is out (Cherry Picker
            # cuts its race, 2026-12-13)
            kind = hot_herd_kind(s, centre)
            need(kind is not None, "forest: no kind of %s finds the open sun hot on this map (COULD NOT LOOK: a cool map)" % (
                list(HOT_HERDS),))
            got = watch_herd(s, kind, centre)
            t._record("forest herd: %s" % got, got)
            need(got["samples"] > 0, "no census sample of the forest herd")
            need(got["dashed"], "no dash in the forest under a high sun in %d ticks (COULD NOT LOOK: the %s herd, seen %s)" % (
                WATCH_TICKS, kind, json.dumps(got.get("seen"))[:600]))
        with t.component("foil_shadehop_off"):
            need(hot, "the hot fixture was not staged")
            set_rows(t, shadeHopEnabled=False)
            st = stage_patches(s, E_HIGH, "Desert")
            kind = hot_kind_here(st, "foil")      # a foil is an opportunity: a herd the sun heats on the foil's own map
            got = watch_herd(s, kind, st["a"])
            set_rows(t, shadeHopEnabled=True)
            t._record("shadeHopEnabled off, %s: %s" % (kind, got), got)
            need(got["samples"] > 0, "no census sample of the herd")
            if got["dashed"]:
                fail("with shadeHopEnabled off %d animals still dashed" % len(got["dashed"]))
        with t.component("gentle_sun_no_dash"):
            st = stage_patches(s, E_GENTLE, "Desert")
            kind = hot.get("kind") or "Dromedary"     # the kind that dashed under the hot sun grazes under the gentle one
            got = watch_herd(s, kind, st["a"])
            t._record("gentle sun E %.1f, %s: %s" % (st["E"], kind, got), got)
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
        cx, cz = site(s, (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE))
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
            # scenes.json: "a second colonist drafted". Undrafted through the first walk, it wandered off its row toward
            # the strip, and its walk was judged from there (DirectSun visit 1, Steve2 2026-12-11: 89, 93 and 25 % off
            # the line on one build)
            hold(s, st["drafted"])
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
            start = where(s, st["drafted"])
            need(start == (st["p0"][0], dest[1]), "the drafted colonist is not on its start cell: %s, want %s" % (
                start, (st["p0"][0], dest[1])))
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

    # ---- shared helpers for the remaining DirectSun 0.1.0 scenes ----

    def felt_temp(s, pid):
        """Pawn's AmbientTemperature (the felt temperature vanilla's Heatstroke reads, RM_SunHeatPatches), through the
        bridge's reviewed reader `ambientTemp` on thing:<id> (a `pawn:` target and the bare property are refused:
        DirectSun visit 1, Steve2 2026-12-11)."""
        r = call(s, "jawa/read_paths", reads=json.dumps([{"of": "thing:%s" % pid, "path": "ambientTemp"}]))
        vals = r.get("values") or []
        return num(vals[0].get("v")) if vals and vals[0].get("state") == "ok" else None

    def hediff_sev(s, pid, def_name):
        """Severity of `def_name` on `pid` (0.0 when the pawn is found and does not carry it, None if unreadable).
        jawa/pawn_get lists a pawn's hediffs; jawa/pawn_census carries none (DirectSun visit 1, Steve2 2026-12-11)."""
        r = call(s, "jawa/pawn_get", pawn=pid)
        for p in r.get("pawns") or []:
            if p.get("thingId") in (pid, "Thing_" + pid):
                hs = p.get("hediffs")
                if not isinstance(hs, list):
                    return None
                for h in hs:
                    if isinstance(h, dict) and h.get("def") == def_name:
                        v = num(h.get("severity"))
                        return 0.0 if v is None else v
                return 0.0
        return None

    def inspect_lines(s, thing_id):
        r = call(s, "jawa/inspect_string", thingIds=thing_id, limit=1)
        things = r.get("things") or []
        if not things or not isinstance(things[0].get("inspect"), list):
            return None
        return [str(x) for x in things[0]["inspect"]]

    def foil_cause_reading(s, st):
        """The cause reading of an empty foil read (rehearsals 2026-12-15 and 2026-12-16 read the open panel's inspect
        lines empty after mountainShadeEnabled went off): the raw inspect reply of each staged thing (its `error` when a
        comp threw) and every SolarGenerator and Plant_Rice on the current map with its id and place, so the line says
        whether the thing is gone, moved to a new id, or unreadable."""
        out = {}
        for k in ("crop_in", "crop_out", "gen_in", "gen_out"):
            try:
                r = call(s, "jawa/inspect_string", thingIds=st.get(k), limit=1)
                th = (r.get("things") or [None])[0]
                out[k] = {"id": st.get(k), "found": th is not None,
                          "error": (th or {}).get("error"), "inspect": (th or {}).get("inspect")}
            except Exception as e:  # noqa: BLE001  a cause reading never hides the fault it explains
                out[k] = {"id": st.get(k), "read": "%s: %s" % (type(e).__name__, e)}
        for d in ("SolarGenerator", "Plant_Rice"):
            try:
                out[d] = [(th.get("id"), th.get("x"), th.get("z"), th.get("hitPoints") or th.get("hp"))
                          for th in (call(s, "jawa/list_things", defName=d, limit=20).get("things") or [])]
            except Exception as e:  # noqa: BLE001
                out[d] = "%s: %s" % (type(e).__name__, e)
        out["p_out_c"] = st.get("p_out_c")
        return "cause reading %s" % out

    def power_output(s, thing_id):
        """Parses the solar panel's current W output from inspect_string ('Power output: N W')."""
        lines = inspect_lines(s, thing_id)
        if not lines:
            return None
        for line in lines:
            low = line.lower()
            if "power output" in low and "w" in low:
                tail = low.split(":")[-1].strip().split()[0].rstrip("w").strip()
                v = num(tail)
                if v is not None:
                    return v
        return None

    def drawn_cells(s, cells):
        """RM_ShadeOverlay.DrawnShadowCells(current, 'x,z;...') -> {(x, z): alpha}."""
        spec = ";".join("%d,%d" % c for c in cells)
        raw = looked(A.static, s, "RimMandrake.CreatureBehaviors.RM_ShadeOverlay", "DrawnShadowCells",
                     "current|%s" % spec)
        need(raw and raw != "grid=none" and raw != "drawers=none", "DrawnShadowCells unreadable: %r" % (raw,))
        out = {}
        for part in str(raw).split(";"):
            if "=" not in part:
                continue
            xy, val = part.split("=", 1)
            xs = xy.split(",")
            v = num(val)
            if len(xs) == 2 and v is not None:
                out[(int(xs[0]), int(xs[1]))] = v
        return out

    def crown_report(s):
        """RM_ShadeOverlay.CrownShadowReport(current) -> dict of key -> str."""
        raw = looked(A.static, s, "RimMandrake.CreatureBehaviors.RM_ShadeOverlay", "CrownShadowReport", "current")
        need(raw and "=" in str(raw) and "none" not in str(raw), "CrownShadowReport unreadable: %r" % (raw,))
        return dict(kv.split("=", 1) for kv in str(raw).split() if "=" in kv)

    def ground_glow(s, c):
        """GlowGrid.GroundGlowAt of cell c (jawa/glow_at): jawa/read_paths calls no method, so its path read of
        GroundGlowAt was refused every time (PATH_CALLS_METHOD, DirectSun visit 1, Steve2 2026-12-11)."""
        r = call(s, "jawa/glow_at", cells="%d,%d" % c)
        for row in r.get("cells") or []:
            if (row.get("x"), row.get("z")) == tuple(c):
                return num(row.get("groundGlow"))
        return None

    def ray_cells(origin, sdir, count, step=1):
        """`count` distinct cells stepping from `origin` along `sdir` (excluding origin)."""
        dx, dz = sdir
        m = max(abs(dx), abs(dz), 1e-6)
        ux, uz = dx / m, dz / m
        out = []
        for k in range(1, count + 1):
            c = (int(round(origin[0] + ux * k * step)), int(round(origin[1] + uz * k * step)))
            if not out or out[-1] != c:
                out.append(c)
        return out

    def lee_run(s, origin, sdir, limit=40, cause_substr=None):
        """Consecutive shaded cells down-sun from `origin`, optionally requiring `cause_substr` in cause."""
        pts = ray_cells(origin, sdir, limit)
        _, rows = sun(s, pts)
        need(len(rows) == len(pts), "shadegrid_read returned %d of %d ray cells" % (len(rows), len(pts)))
        run = 0
        for c in pts:
            row = rows.get(c) or {}
            sh = (row.get("shade") or 0) > 0
            if cause_substr is not None:
                sh = sh and cause_substr in str(row.get("cause") or "").lower()
            if not sh:
                break
            run += 1
        return run, pts, rows

    def band_run(s, origin, sdir, what, limit=60):
        """lee_run of a mountain band, with its site asserted: the band ends inside the ray and not at another roof. A
        band that ends at a roof or at the ray's end is not a band's length (UNMEASURED, the site). A band of no cells
        in front of the mass's own rock lee is a reading: the mountain layer is off or dead. -> (length, the ray's
        cells, their rows)."""
        n, pts, rows = lee_run(s, origin, sdir, limit=limit, cause_substr="mountain")
        need(n < len(pts), "%s: the band is cut by the end of the %d-cell ray, not by open sun" % (what, len(pts)))
        cause = (rows.get(pts[n]) or {}).get("cause")
        need(cause not in ("roof", "indoors"), "%s: the band is cut after %d cells at %s by '%s', not by open sun" % (
            what, n, pts[n], cause))
        return n, pts, rows

    def rect_exit(rect, sdir, sign=1):
        """From the centre of rect (x, z, w, h), stepping along sign x sdir: -> (the last cell inside, the first outside)."""
        x, z, w, h = rect
        c = (x + w // 2, z + h // 2)
        last = c
        for cell in ray_cells(c, (sign * sdir[0], sign * sdir[1]), w + h + 2):
            if not (x <= cell[0] < x + w and z <= cell[1] < z + h):
                return last, cell
            last = cell
        return last, last

    def massif_ridge_rects(ax, az, sdir):
        """-> ((x, z, 16, 16), (x, z, w, h)): the massif and the ridge in the 70 x 70 arena at (ax, az), for a sun whose
        shadows fall along sdir. The massif stands at the arena's up-sun end. The ridge stands across the sun from it,
        never down-sun of it, and the sun crosses the ridge's three cells. Under a sun along x: the ridge 3 x 12 in the
        massif's columns at the arena's other end in z. Under a sun along z that place is 22 cells down-sun of the
        massif, inside a low sun's band (51 cells at E 14: the band read 22 cells, then the ridge's 'roof', and the
        colonist past the band stood on the ridge; DirectSun rehearsal on ArchSmall 2026-12-12, shadowDir (-0.01, 1.0)),
        so there the ridge is the same layout with x and z changed over: 12 x 3."""
        dx, dz = sdir
        mx = ax + (6 if dx >= 0 else 48)
        mz = az + (8 if dz >= 0 else 44)
        if abs(dx) >= abs(dz):
            return (mx, mz, 16, 16), (ax + (6 if dx >= 0 else 56), az + (46 if dz >= 0 else 10), 3, 12)
        return (mx, mz, 16, 16), (ax + (46 if dx >= 0 else 10), az + (8 if dz >= 0 else 56), 12, 3)

    def stage_massif_and_ridge(s, e_band, biome="Desert", avoid=(), min_air=None, hottest=False):
        """On a mountainous map in e_band: a 70x70 arena cleared of the map's own rock, roof and plants; in it a 16x16
        Sandstone massif under RoofRockThick, a 3x12 Sandstone ridge under RoofRockThin, and an unroofed Sandstone
        outcrop beside a wall, with open ground down-sun of each. Asserts the natural roofs via get_roof_batch.
        DirectSun visit 1 (Steve2 2026-12-11): the arena kept the map's granite, so the cells past the massif read
        'indoors', and the edge cell was a corner inside the massif; both left the band unread (length 0)."""
        mi = map_at(s, e_band, biome, hilliness="Mountainous", avoid=avoid, min_air=min_air, hottest=hottest)
        looked(A.hold_sky_clear, s, "mountain")
        at_local_day(s)
        e, sdir = assert_fixed_sun(s, e_band)
        size = (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE)
        ax, az = max(10, size[0] // 2 - 35), max(10, size[1] // 2 - 35)
        arena = "%d,%d,70,70" % (ax, az)
        # the whole map loses its own rock and roof, not the arena alone: a natural mountain beside the arena cast its
        # band into it, onto the massif's up-sun side (visit 1, Steve2 2026-12-11), so only the staged mass casts
        clear_map_rock(s, size)
        d = call(s, "jawa/destroy_batch", rects=arena, categories="Plant")
        need(d.get("success") is not False, "the arena could not be cleared: %s" % json.dumps(d)[:200])
        call(s, "jawa/set_terrain_batch", ops="Soil:" + arena)
        (mx, mz, _, _), (rx, rz, rw, rh) = massif_ridge_rects(ax, az, sdir)
        rock = ["Sandstone:%d,%d" % (x, z) for x in range(mx, mx + 16) for z in range(mz, mz + 16)]
        rock += ["Sandstone:%d,%d" % (x, z) for x in range(rx, rx + rw) for z in range(rz, rz + rh)]
        b0 = call(s, "jawa/build_batch", ops=";".join(rock))
        r1 = call(s, "jawa/set_roof_batch", ops="RoofRockThick:%d,%d,16,16;RoofRockThin:%d,%d,%d,%d" % (mx, mz, rx, rz, rw, rh))
        need(b0.get("success") and r1.get("success"), "mountain staging failed: rock %s roof %s" % (
            b0.get("success"), r1.get("success")))
        looked(A.advance, s, RECOMPUTE)
        # The outcrop and its wall stand where they and 20 cells down-sun of each read open sun once the massif's band
        # is cast: at a low sun the band ran over the fixed (34, 34) outcrop, so its lee and the wall's both read 20
        # cells of 'mountain' (DirectSun rehearsal on ArchBig 2026-12-12). The wall stands 6 cells across the sun.
        ox, oz = outcrop_place(s, {"arena": (ax, az, 70, 70), "dir": sdir})
        wx, wz = beside_across_sun((ox, oz), sdir, 6)
        b1 = call(s, "jawa/build_batch", ops="Sandstone:%d,%d;Wall:%d,%d" % (ox, oz, wx, wz), stuff="Steel", faction="player")
        need(b1.get("success"), "outcrop staging failed: build %s" % b1.get("success"))
        looked(A.advance, s, RECOMPUTE)
        chk = call(s, "jawa/get_roof_batch", rects=arena)
        ops_str = str(chk.get("ops") or "")
        need("RoofRockThick" in ops_str and "RoofRockThin" in ops_str, "staged mountain roofs not read back: %s" % ops_str[:160])
        m_edge, _ = rect_exit((mx, mz, 16, 16), sdir)
        r_edge, _ = rect_exit((rx, rz, rw, rh), sdir)
        _, m_upsun = rect_exit((mx, mz, 16, 16), sdir, sign=-1)
        # the site is asserted: the first cell past each edge is open ground in the band, never 'indoors' or a roof
        _, past = sun(s, [ray_cells(m_edge, sdir, 1)[0], ray_cells(r_edge, sdir, 1)[0]])
        bad = [(c, r.get("cause")) for c, r in past.items() if r.get("cause") in ("indoors", "roof")]
        need(not bad, "the ground past the massif or ridge is not open: %s" % bad)
        return {"E": e, "dir": sdir, "massif_rect": (mx, mz, 16, 16), "ridge_rect": (rx, rz, rw, rh),
                "m_edge": m_edge, "r_edge": r_edge, "m_upsun": m_upsun, "outcrop": (ox, oz), "wall": (wx, wz),
                "arena": (ax, az, 70, 70)}

    def beside_across_sun(c, sdir, n):
        """The cell n cells from c across the sun (perpendicular to sdir): its lee runs beside c's, never through c."""
        dx, dz = sdir
        m = math.hypot(dx, dz) or 1.0
        return (int(round(c[0] - n * dz / m)), int(round(c[1] + n * dx / m)))

    def outcrop_place(s, st):
        """The outcrop's cell: the first shift of arena offset (34, 34) where the outcrop, the wall beside it and the 20
        cells down-sun of each read open sun (open_layout)."""
        def cells(g):
            o = g["outcrop"]
            w = beside_across_sun(o, st["dir"], 6)
            return [o, w] + ray_cells(o, st["dir"], 20) + ray_cells(w, st["dir"], 20)
        return open_layout(s, st, {"outcrop": (34, 34)}, cells, "outcrop and wall")["outcrop"]

    def arena_cell(st, ox, oz):
        """The arena cell at offset (ox, oz) in the arena's half away from the staged massif and its band. The massif
        stands on the arena's up-sun side, so a fixed offset lands in or beside it on some suns (DirectSun visit 1 run 5:
        a shade tent and the open cell read 'roof'); x mirrors when the sun's x is negative, z when its z is not."""
        ax, az, aw, ah = st["arena"]
        dx, dz = st["dir"]
        return (ax + ox if dx >= 0 else ax + aw - ox, az + ah - oz if dz >= 0 else az + oz)

    def need_clear_of_rock(st, cells):
        """UNMEASURED when a staged cell lies in or within two cells of the massif or the ridge (the staging, not the mod)."""
        for nm in ("massif_rect", "ridge_rect"):
            rx0, rz0, rw, rh = st[nm]
            inside = [c for c in cells if rx0 - 2 <= c[0] < rx0 + rw + 2 and rz0 - 2 <= c[1] < rz0 + rh + 2]
            need(not inside, "staged cells %s lie in or beside the %s %s" % (inside, nm[:-5], st[nm]))

    def footprint3(c):
        """A 3 x 3 thing's cells spawned centred on c (a shade tent)."""
        return {(c[0] + i, c[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)}

    def near_cells(cells, r):
        return {(x + i, z + j) for x, z in cells for i in range(-r, r + 1) for j in range(-r, r + 1)}

    def open_layout(s, st, offs, cells_of, what, avoid=()):
        """The layout `offs` ({name: (ox, oz)}, arena_cell offsets) shifted until every cell cells_of(layout) names reads
        open sun (each candidate's cells read once); at a low sun the massif's band ran through the camp's fixed offsets (visit 1,
        Steve2 2026-12-11; the toy world too). -> {name: cell}, or UNMEASURED SITE naming the unshifted layout's cells."""
        _, _, aw, ah = st["arena"]
        rows = {}
        shifts = sorted(((sx, sz) for sx in range(-28, 17, 4) for sz in range(-28, 17, 4)), key=lambda v: abs(v[0]) + abs(v[1]))
        first = None
        for sx, sz in shifts:
            if any(not (3 <= ox + sx <= aw - 4 and 3 <= oz + sz <= ah - 4) for ox, oz in offs.values()):
                continue
            got = {k: arena_cell(st, ox + sx, oz + sz) for k, (ox, oz) in offs.items()}
            need_cells = list(cells_of(got))
            if avoid and any(c in avoid for c in need_cells):
                continue
            new_cells = [c for c in need_cells if c not in rows]
            if new_cells:
                rows.update(sun(s, new_cells)[1])
            bad = [(c, (rows.get(c) or {}).get("cause")) for c in need_cells
                   if c not in rows or rows[c].get("shade") or rows[c].get("cause")]
            if not bad:
                return got
            first = first or bad
        need(False, "%s: no shift of the layout lies in open sun (unshifted: %s)" % (what, first))

    # the camp's tent stands at most this many cells across the sun from the band's crop cell. The band's rim lies 8 to
    # 11 cells across the sun from that cell (the massif is 16 wide; 11 under a diagonal sun), and a herd hops at most
    # maxDashCells, 24 (RM_SunHeatExtension), from a rim cell to its landing
    CAMP_REACH = 19

    def camp_shade_sites(s, st, c_band, c_open, what):
        """-> (tent, tree, wall): the camp's shade, across the sun from the band's crop cell and within a herd's reach of
        the band, on cells that read open sun: the first of 13, 15, 17 and 19 cells to either side, level with the crop
        cell or a few cells along the sun. At fixed arena offsets the tent stood 27 cells and more from the band's rim
        under a sun along z, past the dash cap, and the herd in the band rested ('mid_hot: no hot-tile herd dash
        observed', DirectSun rehearsals on ArchSmall 2026-12-12). The tree stands 6 cells past the tent, the wall
        between them 6 cells down-sun, so its lee falls away from both. UNMEASURED (the site) when no place is open."""
        ax, az, aw, ah = st["arena"]
        dx, dz = st["dir"]
        m = math.hypot(dx, dz) or 1.0
        u, p = (dx / m, dz / m), (-dz / m, dx / m)
        at = lambda k, a: (int(round(c_band[0] + p[0] * k + u[0] * a)), int(round(c_band[1] + p[1] * k + u[1] * a)))  # noqa: E731
        keep_off = near_cells([c_band, c_open], 6)
        first = None
        for along in (0, 4, 8, -3):
            for k in range(13, CAMP_REACH + 1, 2):
                for side in (1, -1):
                    tent, tree, wall = at(side * k, along), at(side * (k + 6), along), at(side * (k + 3), along + 6)
                    cells = footprint3(tent) | {tree, wall}
                    if any(not (ax + 3 <= c[0] <= ax + aw - 4 and az + 3 <= c[1] <= az + ah - 4) or c in keep_off for c in cells):
                        continue
                    rows = sun(s, sorted(cells))[1]
                    bad = [(c, (rows.get(c) or {}).get("cause")) for c in sorted(cells)
                           if c not in rows or rows[c].get("shade") or rows[c].get("cause")]
                    if not bad:
                        return tent, tree, wall
                    first = first or bad
        need(False, "%s: no place within %d cells across the sun of the band's crop cell %s lies in open sun on the arena "
                    "(first tried: %s)" % (what, CAMP_REACH, c_band, first))

    def need_open_grows(rate, what, lines=None):
        """UNMEASURED when the crop in open sun does not grow (rate 0: resting at local night, or the tile too hot or cold
        for it): a shaded crop cannot then be seen to grow slower than open, so no comparison was made (DirectSun
        rehearsal on ArchBig 2026-12-12: 'camp rice in band 0.0 vs open 0.0' read FAIL)."""
        need(rate is not None and rate > 0.0, "%s: the crop in open sun does not grow (rate %s %%): no comparison%s" % (
            what, rate, "" if lines is None else "; its inspect lines %s" % (lines,)))

    def need_open_sun(s, cells, what):
        """UNMEASURED SITE when a staged cell is already shaded before its casters stand: at a low sun the massif's band
        reached the camp's tent, tree and wall cells (offsets 50-56, 'mountain shade'; DirectSun visit 1, Steve2
        2026-12-11), so a tent colonist read low for the band, not the tent."""
        _, rows = sun(s, list(cells))
        bad = [(c, (rows.get(c) or {}).get("cause")) for c in cells
               if c not in rows or (rows[c].get("shade") or rows[c].get("cause"))]
        need(not bad, "%s: staged cells not in open sun before staging: %s" % (what, bad))

    # ---- scene_sun_by_height (sc_sun_by_height) ----

    HEAT_STEP = 250     # vanilla HediffGiver_Heat adds at least 0.000375 a 60-tick interval: 0.01 within 1,600 ticks
    HEAT_CAP = 3000     # danger: an open colonist the sun never strikes would hold the scene; twice that 1,600

    def cold_snap_settled(s):
        """A Cold Snap (vanilla, -20 C air, no sky change) and its 12,000-tick lerp: no tile under a high sun has a
        yearly air under 10 C on this planet, and over the Heatstroke wait the day's swing took the 35 C roofed air past
        the safe line (roofed Heatstroke 0.024, visit 1); the Cold Snap keeps the roofed control in safe air, the sun
        untouched. On the standing map it is done once, at its making."""
        c = call(s, "jawa/game_condition", action="start", condition="ColdSnap", durationTicks=30000)
        need(c.get("success"), "the Cold Snap did not take: %s" % json.dumps(c)[:200])
        looked(A.advance, s, 12500)   # advance-for: vanilla's Cold Snap lerps its -20 C in over 12000 ticks

    @suite.chain("scene_sun_by_height", tick_cap=80000)
    def scene_sun_by_height(t):
        s = bind(t)
        ZENITH = 55.0   # RM_DirectSun.ZenithDefaultC (shipped default)
        TOL = 1.5       # reading rounding + body-size/elevation tolerance
        st = {}
        with t.component("start_small_list"):
            t._record("packages", assert_small_list(s))
        for tag, band, biome in (("hot_high", E_HIGH, "Desert"), ("low", E_LOW, "Desert"), ("cold", E_MID, "IceSheet")):
            # independent: each height stages its own map, sets no rows, and resets the weather before it fails
            with t.component("sun_offset_%s" % tag, independent=True):
                # the hot map's air stays under vanilla's safe line (comfortable max 26 + 10 = 36 C), so only the sun can
                # strike: on a 29 C tile the roofed colonist felt 36.4 C of air and took Heatstroke itself (visit 1)
                # the cold map is an IceSheet painted on a mid-sun tile; the tile keeps its own air (29.8 C, visit 1), so
                # the coolest tiles are asked for and the Cold Snap below takes the air under 0 C
                map_at(s, band, biome, max_air={"hot_high": 20.0, "cold": -10.0}.get(tag),
                       prep=cold_snap_settled if tag in ("hot_high", "cold") else None)
                if tag == "low":
                    looked(A.hold_sky_clear, s, tag)
                else:   # map_at held the sky before the Cold Snap; a second hold would end the snap (not permanent)
                    w = call(s, "jawa/weather_get")
                    need("ColdSnap" in [x.get("def") for x in w.get("conditions") or []]
                         and (w.get("weather") or {}).get("current") == "Clear",
                         "%s: the Cold Snap does not stand, or the sky left Clear: %s" % (tag, json.dumps(w)[:200]))
                e, _ = assert_fixed_sun(s, band)
                mi = call(s, "jawa/map_info")
                cx, cz = site(s, (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE))
                open_c, roof_c = (cx - 6, cz), (cx + 6, cz)
                call(s, "jawa/build_batch", ops="Wall:%d,%d" % (cx + 6, cz - 1), stuff="Steel", faction="player")
                call(s, "jawa/set_roof_batch", ops="RoofConstructed:%d,%d,1,1" % roof_c)
                looked(A.advance, s, RECOMPUTE)
                need(open_cells(s, [open_c]), "%s: open cell not open" % tag)
                p_open, p_roof = adult(s, open_c), adult(s, roof_c)
                hold(s, p_open, p_roof)
                o_open, o_roof = offset(s, p_open), offset(s, p_roof)
                f_open, f_roof = felt_temp(s, p_open), felt_temp(s, p_roof)
                need(all(v is not None for v in (o_open, o_roof, f_open, f_roof)), "%s: empty reads" % tag)
                if tag == "cold":
                    need(f_roof < 0.0, "cold map outdoor/roofed temp %.1f C is not below 0 C" % f_roof)
                if tag == "hot_high":
                    need(f_roof <= 26.0, "hot_high: the roofed control's air %.1f C is over the comfortable 26 C, so the "
                         "day's swing can strike it without the sun" % f_roof)
                want = ZENITH * math.sin(math.radians(e))
                t._record("%s E %.1f want %.1f open %.1f roof %.1f felt %.1f/%.1f" % (tag, e, want, o_open, o_roof, f_open, f_roof),
                          {"E": e, "want": want, "open": o_open, "roof": o_roof, "felt": [f_open, f_roof]})
                if abs(o_open - want) > TOL:
                    fail("%s: open offset %.2f C differs from 55 x sin(%.1f) = %.2f C" % (tag, o_open, e, want))
                if o_roof > 0.05:
                    fail("%s: roofed colonist reads %.2f C offset" % (tag, o_roof))
                if abs((f_open - f_roof) - o_open) > TOL:
                    fail("%s: felt temp diff %.2f C does not match offset %.2f C" % (tag, f_open - f_roof, o_open))
                st[tag] = {"E": e, "open": o_open, "p_open": p_open, "p_roof": p_roof}
                if tag == "hot_high":
                    # until the open colonist carries Heatstroke past the claim's line, in steps of 250 ticks, at most
                    # HEAT_CAP: the old flat 6,000 ticks read open 0.188 (the line is 0.01, crossed in about 320 ticks;
                    # Steve2 2026-12-14), and a long wait let the day's own heat reach the control (FAIL 1 in 9, ArchBig)
                    h_open = h_roof = None
                    for _ in range(HEAT_CAP // HEAT_STEP):
                        looked(A.advance, s, HEAT_STEP)
                        h_open, h_roof = hediff_sev(s, p_open, "Heatstroke"), hediff_sev(s, p_roof, "Heatstroke")
                        if h_open is None or h_roof is None or h_open > 0.01:
                            break
                    need(h_open is not None and h_roof is not None, "Heatstroke unreadable on hot map")
                    t._record("hot Heatstroke open %.3f roof %.3f" % (h_open, h_roof), [h_open, h_roof])
                    if not (h_open > 0.01 and h_roof <= 0.001):
                        fail("hot map Heatstroke: open %.3f, roofed %.3f" % (h_open, h_roof))
                if tag == "low":
                    w = call(s, "jawa/weather_set", weather="Overcast", lockWeather=True)
                    need(w.get("success"), "Overcast weather_set failed")
                    looked(A.advance, s, 60)
                    o_over = offset(s, p_open)
                    call(s, "jawa/weather_set", weather="Clear", lockWeather=True)
                    looked(A.advance, s, 60)
                    o_back = offset(s, p_open)
                    need(o_over is not None and o_back is not None, "weather offsets unreadable")
                    t._record("low clear %.2f overcast %.2f back %.2f" % (o_open, o_over, o_back), [o_open, o_over, o_back])
                    if not (o_over < o_open - 0.5 and abs(o_back - o_open) <= 0.5):
                        fail("weather dim failed: clear %.2f overcast %.2f back %.2f" % (o_open, o_over, o_back))
        with t.component("high_exceeds_low"):
            need("hot_high" in st and "low" in st, "both tiles not measured")
            if not (st["hot_high"]["open"] > st["low"]["open"] + 5.0):
                fail("substellar offset %.2f C not larger than low-E %.2f C" % (st["hot_high"]["open"], st["low"]["open"]))
        with t.component("foil_sun_heat_off"):
            need("cold" in st, "no active map for foil")
            set_rows(t, sunHeatEnabled=False)
            looked(A.advance, s, RECOMPUTE)
            o_off = offset(s, st["cold"]["p_open"])
            f_o, f_r = felt_temp(s, st["cold"]["p_open"]), felt_temp(s, st["cold"]["p_roof"])
            set_rows(t, sunHeatEnabled=True)
            need(all(v is not None for v in (o_off, f_o, f_r)), "foil reads empty")
            t._record("sunHeatEnabled off: offset %.2f felt %.1f/%.1f" % (o_off, f_o, f_r), [o_off, f_o, f_r])
            if o_off > 0.01 or abs(f_o - f_r) > 0.5:
                fail("with sunHeatEnabled off: offset %.2f C, felt %.1f vs %.1f C" % (o_off, f_o, f_r))

    # ---- scene_lee_of_solids (sc_lee_of_solids) ----

    # cells from a caster's centre to its footprint's edge: RM_LureAwning is 3 x 3 and RM_LongShadeMast is 3 x 1 (turned
    # either way); the drawing stamps a caster's own square and the grid shades only down-sun of it, so a cell up-sun of
    # the centre is "lit" only beyond this reach (rehearsals 15 and 16, ArchSmall 2026-12-15: the mast's own end cell
    # drawn 0.9 and read as a lit cell drawn)
    FOOT_HALF = {"awning": 1, "mast": 1}

    @suite.chain("scene_lee_of_solids", tick_cap=80000)
    def scene_lee_of_solids(t):
        s = bind(t)
        runs = {}
        with t.component("start_small_list"):
            assert_small_list(s)
        for tag, band in (("high", E_MID), ("low", E_LOW)):
            # independent: each height stages its own map and reads no earlier height's runs
            with t.component("lees_%s" % tag, independent=True):
                map_at(s, band, "Desert")
                looked(A.hold_sky_clear, s, "lees_" + tag)
                e, sdir = assert_fixed_sun(s, band)
                mi = call(s, "jawa/map_info")
                cx, cz = site(s, (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE))
                side = (0, 1) if abs(sdir[0]) >= abs(sdir[1]) else (1, 0)
                pos = {
                    "wall": (cx - 6 * side[0], cz - 6 * side[1]),
                    "rock": (cx - 2 * side[0], cz - 2 * side[1]),
                    "mast": (cx + 2 * side[0], cz + 2 * side[1]),
                    "awning": (cx + 6 * side[0], cz + 6 * side[1]),
                }
                ops = "Wall:%d,%d;Sandstone:%d,%d;RM_LongShadeMast:%d,%d" % (pos["wall"] + pos["rock"] + pos["mast"])
                b = call(s, "jawa/build_batch", ops=ops, stuff="Steel", faction="player")
                need(b.get("success"), "%s: casters build failed" % tag)
                # the awning is made of fabric or leather, as the tent is: a steel one read unshaded on one tile
                ba = call(s, "jawa/build_batch", ops="RM_LureAwning:%d,%d" % pos["awning"], stuff="Cloth", faction="player")
                need(ba.get("success"), "%s: the awning build failed" % tag)
                looked(A.advance, s, RECOMPUTE)
                build_reply = json.dumps(b)[:300] + " | awning " + json.dumps(ba)[:300]
                got = {}
                for k, c in pos.items():
                    rlen, pts, _ = lee_run(s, c, sdir, limit=25)
                    got[k] = rlen
                    # Control: the first cell up-sun past the caster's footprint must be open. The awning is 3 x 3 and
                    # shades its own footprint (RM_LureAwning.xml), so one step up-sun of its centre lies under it
                    # (DirectSun visit 1, Steve2 2026-12-11: 'up-sun cell of awning reads shade' in five runs)
                    up = ray_cells(c, (-sdir[0], -sdir[1]), FOOT_HALF.get(k, 0) + 1)[-1]
                    _, urows = sun(s, [up])
                    need(up in urows, "%s: up-sun cell unreadable" % tag)
                    if (urows[up].get("shade") or 0) > 0:
                        fail("%s: up-sun cell of %s reads shade" % (tag, k))
                t._record("%s E %.1f lees %s" % (tag, e, got), got)
                if got["wall"] <= 0 or got["mast"] <= got["wall"] or got["rock"] != got["wall"] or got["awning"] <= 0:
                    # what the casters' own cells read: a caster that was not built reads no shade at its centre
                    ac = pos["awning"]
                    around = [(ac[0] + i, ac[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
                    _, arows = sun(s, around)
                    seen = {"%d,%d" % c: [(arows.get(c) or {}).get("shade"), (arows.get(c) or {}).get("cause")] for c in around}
                    fail("%s: lees unexpected (want mast > wall == rock > 0, awning > 0): %s; E %.1f, shadow dir (%.2f, %.2f), "
                         "tile %s, awning at %s, its 3 x 3 cells (shade, cause): %s; the build reply: %s" % (
                             tag, got, e, sdir[0], sdir[1], mi.get("tile"), ac, json.dumps(seen), build_reply))
                # Colonist in wall lee vs one step past
                wpts = ray_cells(pos["wall"], sdir, got["wall"] + 2)
                p_in, p_out = adult(s, wpts[0]), adult(s, wpts[got["wall"]])
                oi, oo = offset(s, p_in), offset(s, p_out)
                need(oi is not None and oo is not None and oo > 0.5, "%s: colonist lee offsets unreadable (%s, %s)" % (tag, oi, oo))
                if oi > 0.5:
                    fail("%s: colonist in wall lee reads %.2f C (open %.2f C)" % (tag, oi, oo))
                runs[tag] = {"got": got, "pos": pos, "dir": sdir}
        with t.component("low_sun_lees_longer"):
            need("high" in runs and "low" in runs, "both tiles not measured")
            for k in ("wall", "rock", "mast"):
                if not (runs["low"]["got"][k] > runs["high"]["got"][k]):
                    fail("%s lee not longer on low-sun tile (%d vs %d)" % (k, runs["low"]["got"][k], runs["high"]["got"][k]))
        with t.component("foil_sun_shield_off"):
            need("low" in runs, "low-sun fixture missing")
            set_rows(t, sunShieldEnabled=False)
            looked(A.advance, s, RECOMPUTE)
            m_off, _, _ = lee_run(s, runs["low"]["pos"]["mast"], runs["low"]["dir"], limit=20)
            w_off, _, _ = lee_run(s, runs["low"]["pos"]["wall"], runs["low"]["dir"], limit=20)
            set_rows(t, sunShieldEnabled=True)
            t._record("sunShieldEnabled off: mast %d wall %d" % (m_off, w_off), [m_off, w_off])
            if m_off > 0 or w_off <= 0:
                fail("with sunShieldEnabled off: mast lee %d (want 0), wall lee %d (want > 0)" % (m_off, w_off))

    # ---- scene_drawn_shade (sc_drawn_shade; RIMMANDRAKE_DIRECTSUN_THIS_VERSION_DRAW_THE_REAL_SHADE_FOR) ----
    # His card of 2026-12-15: "Draw DirectSun's real shade for every solid, tent and parasol, and switch off the base
    # game's clock shadows on DirectSun worlds", and "the game's shadows MUST obey the fixed sun too".
    # PASS reads: on each tile the game's shadow vector (_CastVect) lies within DRAWN_OFF_DEG of the grid's shadow
    # direction; every lee cell of the wall, the rock, the mast and the awning and every footprint cell of the tent is
    # drawn (alpha > DRAWN_MIN) and never darker than the grid's shade (alpha <= shade + DRAWN_TOL); the cell up-sun of
    # each caster and the cell where the clock put its stub lie outside the drawn outline (alpha < DRAWN_OUTSIDE); the
    # parasol wearer's shade is drawn (parasolsDrawn > 0).
    # FAIL reads: a vector off the grid's direction by more than DRAWN_OFF_DEG, a lee or tent cell drawn as nothing or
    # darker than the grid's, a lit cell inside the outline, or no parasol shade drawn.
    # RIMMANDRAKE_DIRECT_SUN_THE_DRAWN_REAL_SHADE_IS_STAIR_STEPPED: the drawing is each caster's swept footprint with a
    # soft edge, so a cell whose centre lies near the outline draws lighter than the grid's shade there; that the inside
    # of a shade equals the grid within DRAWN_TOL, and that the outline is straight, is decided offline (Program.cs
    # drawn_shade_covers_the_cells_the_grid_shades, drawn_shade_edges_are_straight_and_cover_the_footprint), and the
    # picture by the captures and a fresh judge.
    # Foils: "Draw the real shade" off gives the base game's clock vector back and draws no lee while the grid still
    # shades; "Shadows fall one way" off (the grid casts along no sun, the state of a world whose sun turns) draws no
    # real shade and leaves the clock vector alone.

    DRAWN_OFF_DEG = 1.0     # the vector is the grid's own direction (offline: drawn_shade_vector_points_where_the_grid_casts
                            # reads it within 0.01 deg); 1 deg is far below any angle a player could see
    DRAWN_MIN = 0.05        # the band scene's own drawn threshold (scene_mountain_band_drawn)
    LOOK_GROUND = 30        # cells of one ground round the site: wider than the capture's half (40 cells at 28 px a cell)
    DRAWN_TOL = 0.05        # the inside of a drawn shade reads the grid's value within 0.05 (offline); a soft edge is lighter
    DRAWN_OUTSIDE = 0.5     # half the darkest caster's shade: where the soft edge crosses the outline (offline)

    def vector_report(s):
        """RM_ShadeOverlay.ShadowVectorReport(current) -> dict."""
        raw = looked(A.static, s, "RimMandrake.CreatureBehaviors.RM_ShadeOverlay", "ShadowVectorReport", "current")
        need(raw and "=" in str(raw) and "grid=none" not in str(raw), "ShadowVectorReport unreadable: %r" % (raw,))
        return dict(kv.split("=", 1) for kv in str(raw).split() if "=" in kv)

    def vec(rep, key):
        parts = [num(v) for v in str(rep.get(key, "")).split(",")]
        need(len(parts) >= 2 and all(p is not None for p in parts[:2]), "report key %s unreadable: %r" % (key, rep))
        return parts

    def angle_deg(a, b):
        la, lb = math.hypot(a[0], a[1]), math.hypot(b[0], b[1])
        if la < 1e-6 or lb < 1e-6:
            return float("nan")
        c = max(-1.0, min(1.0, (a[0] * b[0] + a[1] * b[1]) / (la * lb)))
        return math.degrees(math.acos(c))

    def drawn_look(s, t, name, cells, comp):
        """A capture of the drawn shade for the judge (DIRECTSUN_LOOK); never decides the scene."""
        if not LOOK.get("dir"):
            return
        keep = dict(LOOK)
        LOOK.update(cells={tuple(c): {} for c in cells}, placed=set(), by={})
        try:
            call(s, "rimworld/pause_game")
            look_capture(s, t, name, comp)
        finally:
            LOOK.update(cells=keep.get("cells") or {}, placed=keep.get("placed") or set(), by=keep.get("by") or {})

    @suite.chain("scene_drawn_shade", tick_cap=40000)
    def scene_drawn_shade(t):
        s = bind(t)
        st = {}
        with t.component("start_small_list"):
            assert_small_list(s)
        for tag, band in (("mid", E_MID), ("low", E_LOW)):
            # independent: each height stages its own map; the foils read st, not this row
            with t.component("drawn_shade_%s" % tag, independent=True):
                map_at(s, band, "Desert")
                looked(A.hold_sky_clear, s, "drawn_" + tag)
                e, sdir = assert_fixed_sun(s, band)
                mi = call(s, "jawa/map_info")
                size = (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE)
                cx, cz = site(s, size)
                # one ground under the whole capture: find_site lays a square of soil on the desert's sand, and its edge
                # stood in the picture as a large dark square round the casters (his look of 2026-12-15)
                gx0, gz0 = max(0, cx - LOOK_GROUND), max(0, cz - LOOK_GROUND)
                call(s, "jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % (
                    gx0, gz0, min(size[0], cx + LOOK_GROUND + 1) - gx0, min(size[1], cz + LOOK_GROUND + 1) - gz0))
                side = (0, 1) if abs(sdir[0]) >= abs(sdir[1]) else (1, 0)
                pos = {"wall": (cx - 6 * side[0], cz - 6 * side[1]), "rock": (cx - 2 * side[0], cz - 2 * side[1]),
                       "mast": (cx + 2 * side[0], cz + 2 * side[1]), "awning": (cx + 6 * side[0], cz + 6 * side[1])}
                tent = (cx - 6 * side[1] + 7 * side[0], cz - 6 * side[0] + 7 * side[1])
                b = call(s, "jawa/build_batch", ops="Wall:%d,%d;Sandstone:%d,%d;RM_LongShadeMast:%d,%d" % (
                    pos["wall"] + pos["rock"] + pos["mast"]), stuff="Steel", faction="player")
                ba = call(s, "jawa/build_batch", ops="RM_LureAwning:%d,%d;RM_ShadeTent:%d,%d" % (pos["awning"] + tent),
                          stuff="Cloth", faction="player")
                need(b.get("success") and ba.get("success"), "%s: casters build failed: %s | %s" % (
                    tag, json.dumps(b)[:200], json.dumps(ba)[:200]))
                pc = (cx - 8 * side[1] - 4 * side[0], cz - 8 * side[0] - 4 * side[1])
                need(open_cells(s, [pc]), "%s: the parasol cell %s is not open" % (tag, pc))
                pid = adult(s, pc)
                w = call(s, "jawa/pawn_gear", **{"pawn": pid, "action": "wear", "def": "RM_Parasol", "stuff": "Cloth"})
                need(w.get("success"), "%s: the parasol could not be worn: %s" % (tag, w.get("message")))
                hold(s, pid)
                looked(A.advance, s, RECOMPUTE)
                call(s, "rimworld/jump_camera_to_cell", x=cx, z=cz)
                looked(A.advance, s, 5)     # a frame: the sky manager writes the vector and the drawer builds the layer
                rep = vector_report(s)
                cast, grid_dir = vec(rep, "castVect"), vec(rep, "gridDir")
                off = angle_deg(cast, grid_dir)
                clock_off = angle_deg(vec(rep, "clockVect"), grid_dir)
                lee, up_cells, stub_cells = {}, [], []
                for k, c in pos.items():
                    rlen, pts, rows = lee_run(s, c, sdir, limit=25)
                    lee[k] = [(p, (rows.get(p) or {}).get("shade") or 0.0) for p in pts[:rlen]]
                    up_cells.append(ray_cells(c, (-sdir[0], -sdir[1]), FOOT_HALF.get(k, 0) + 1)[-1])
                cv = vec(rep, "clockVect")
                for k in ("wall", "rock"):    # where the base game's clock stub lay: one cell along the clock's vector
                    m = max(abs(cv[0]), abs(cv[1]), 1e-6)
                    stub = (pos[k][0] + int(round(cv[0] / m)), pos[k][1] + int(round(cv[1] / m)))
                    if stub not in [p for p, _ in lee[k]]:
                        stub_cells.append(stub)
                tent_cells = [(tent[0] + i, tent[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
                _, trows = sun(s, tent_cells + up_cells + stub_cells)
                want = [(p, v) for k in lee for p, v in lee[k]] + [(c, (trows.get(c) or {}).get("shade") or 0.0)
                                                                    for c in tent_cells]
                dc = drawn_cells(s, [p for p, _ in want] + up_cells + stub_cells)
                crep = crown_report(s)
                bad = [(p, round(v, 3), round(dc.get(p, 0.0), 3)) for p, v in want
                       if v > 0 and (dc.get(p, 0.0) <= DRAWN_MIN or dc.get(p, 0.0) > v + DRAWN_TOL)]
                lit_drawn = [(p, round(dc.get(p, 0.0), 3)) for p in up_cells + stub_cells
                             if not ((trows.get(p) or {}).get("shade") or 0) and dc.get(p, 0.0) >= DRAWN_OUTSIDE]
                parasols = int(float(crep.get("parasolsDrawn", "0")))
                t._record("%s E %.1f vector off %.2f deg (clock off %.0f deg) realShade %s; lees %s; tent %d cells; "
                          "unmatched %s; lit drawn %s; parasols %d; report %s" % (
                              tag, e, off, clock_off, rep.get("realShade"), {k: len(v) for k, v in lee.items()},
                              len(tent_cells), bad, lit_drawn, parasols, crep),
                          {"rep": rep, "crep": crep, "bad": bad, "lit_drawn": lit_drawn})
                drawn_look(s, t, "scene_drawn_shade_%s" % tag, list(pos.values()) + tent_cells + [pc], "drawn_shade_%s" % tag)
                st[tag] = {"pos": pos, "dir": sdir, "want": want, "tent": tent_cells, "pc": pc}
                if not (off <= DRAWN_OFF_DEG) or rep.get("realShade") != "True" or rep.get("pinsShadow") != "True":
                    fail("%s: the game's shadows are drawn along %s, %.2f deg off the grid's %s (realShade %s, pinsShadow %s)"
                         % (tag, cast, off, grid_dir, rep.get("realShade"), rep.get("pinsShadow")))
                if bad or lit_drawn or parasols <= 0 or not lee["wall"] and tag == "low":
                    fail("%s: drawn shade disagrees with the grid: unmatched (cell, grid, drawn) %s; lit cells drawn %s; "
                         "parasols drawn %d; wall lee %d cells; casters %s, tent %s, parasol cell %s, up-sun cells %s, "
                         "clock stub cells %s, sun direction %s, drawn at the cells up-sun and at the stubs %s" % (
                             tag, bad[:8], lit_drawn[:8], parasols, len(lee["wall"]), pos, tent, pc, up_cells, stub_cells,
                             sdir, {c: round(dc.get(c, 0.0), 2) for c in up_cells + stub_cells}))
        with t.component("foil_drawn_shade_off"):
            need("low" in st, "low-sun fixture missing")
            set_rows(t, drawnShadeEnabled=False)
            looked(A.advance, s, 5)
            rep = vector_report(s)
            cast, clock = vec(rep, "castVect"), vec(rep, "clockVect")
            dc = drawn_cells(s, [p for p, _ in st["low"]["want"]])
            _, grows = sun(s, [p for p, _ in st["low"]["want"]])
            drawn_look(s, t, "scene_drawn_shade_low_row_off", list(st["low"]["pos"].values()) + st["low"]["tent"],
                       "foil_drawn_shade_off")
            set_rows(t, drawnShadeEnabled=True)
            still = [p for p, _ in st["low"]["want"] if dc.get(p, 0.0) > DRAWN_MIN]
            shaded = [p for p, _ in st["low"]["want"] if (grows.get(p) or {}).get("shade")]
            clock_back = angle_deg(cast, clock) <= DRAWN_OFF_DEG and abs(math.hypot(*cast[:2]) - math.hypot(*clock[:2])) < 0.05
            t._record("drawnShadeEnabled off: realShade %s cast %s clock %s; drawn %d of %d, grid %d" % (
                rep.get("realShade"), cast, clock, len(still), len(st["low"]["want"]), len(shaded)), rep)
            if rep.get("realShade") != "False" or not clock_back or still or not shaded:
                fail("with drawnShadeEnabled off: realShade %s, vector %s (clock %s), drawn cells %d (want 0), grid cells %d "
                     "(want > 0)" % (rep.get("realShade"), cast, clock, len(still), len(shaded)))
        with t.component("foil_sun_casts_no_way"):
            need("low" in st, "low-sun fixture missing")
            set_rows(t, directionalShadeEnabled=False)
            looked(A.advance, s, RECOMPUTE)
            rep = vector_report(s)
            cast, clock = vec(rep, "castVect"), vec(rep, "clockVect")
            dc = drawn_cells(s, [p for p, _ in st["low"]["want"]])
            set_rows(t, directionalShadeEnabled=True)
            looked(A.advance, s, RECOMPUTE)
            still = [p for p, _ in st["low"]["want"] if dc.get(p, 0.0) > DRAWN_MIN]
            t._record("directionalShadeEnabled off: realShade %s cast %s clock %s drawn %d" % (
                rep.get("realShade"), cast, clock, len(still)), rep)
            if rep.get("realShade") != "False" or angle_deg(cast, clock) > DRAWN_OFF_DEG or still:
                fail("with the grid casting along no sun: realShade %s, vector %s (clock %s), drawn lee cells %d (want 0)" % (
                    rep.get("realShade"), cast, clock, len(still)))

    # ---- scene_creature_lee_moves (sc_creature_lee_moves) ----

    @suite.chain("scene_creature_lee_moves", tick_cap=40000)
    def scene_creature_lee_moves(t):
        s = bind(t)
        st = {}
        with t.component("start_harrok_on_strip"):
            assert_small_list(s)
            map_at(s, E_MID, "Desert")
            looked(A.hold_sky_clear, s, "moving_shade")
            e, sdir = assert_fixed_sun(s, E_MID)
            mi = call(s, "jawa/map_info")
            cx, cz = site(s, (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE))
            p0, p1 = (cx - 6, cz), (cx + 6, cz)
            need(open_cells(s, [p0, p1]), "strip ends not open")
            sp = call(s, "jawa/spawn_pawn", kindDef="RM_Harrok", x=p0[0], z=p0[1], faction="player", count=1)
            pawns = sp.get("pawns") or []
            need(pawns and (pawns[0].get("id") or pawns[0].get("thingId")), "RM_Harrok did not spawn: %s" % json.dumps(sp)[:160])
            pid = pawns[0].get("id") or pawns[0].get("thingId")
            looked(A.advance, s, 90)   # > MovingShadeRefreshTicks (60)
            st.update({"pid": pid, "p0": p0, "p1": p1, "dir": sdir, "E": e})
        with t.component("lee_moves_with_creature"):
            need("pid" in st, "harrok not staged")
            at_moving_refresh(s)
            pos0 = where(s, st["pid"])
            need(pos0 is not None, "harrok position unreadable")
            c0 = ray_cells(pos0, st["dir"], 4)
            _, r0 = sun(s, c0)
            sh0 = [c for c in c0 if (r0.get(c) or {}).get("shade")]
            need(sh0, "harrok casts no moving shade at start %s: %s" % (pos0, r0))
            cells = walk_trace(s, st["pid"], st["p1"], drafted=None, ticks=1800)
            looked(A.advance, s, 90)
            at_moving_refresh(s)
            pos1 = where(s, st["pid"])
            need(pos1 is not None and pos1 != pos0, "harrok did not move from %s (trace %s)" % (pos0, cells[-3:]))
            c1 = ray_cells(pos1, st["dir"], 4)
            _, r1 = sun(s, c0 + c1)
            old_still = [c for c in sh0 if c not in c1 and (r1.get(c) or {}).get("shade")]
            new_sh = [c for c in c1 if (r1.get(c) or {}).get("shade")]
            t._record("moved %s -> %s, old_still %s, new_sh %s" % (pos0, pos1, old_still, new_sh), [old_still, new_sh])
            if old_still or not new_sh:
                fail("moving shade did not follow: left behind %s, new lee %s" % (old_still, new_sh))
            st["pos1"] = pos1
            st["c1"] = c1
        with t.component("foil_moving_shade_off"):
            need("c1" in st, "harrok did not move")
            set_rows(t, movingShadeEnabled=False)
            looked(A.advance, s, 90)
            _, roff = sun(s, st["c1"])
            set_rows(t, movingShadeEnabled=True)
            still = [c for c in st["c1"] if (roff.get(c) or {}).get("shade")]
            t._record("movingShadeEnabled off: shaded %s" % still, still)
            if still:
                fail("with movingShadeEnabled off cells near harrok still read shade: %s" % still)

    # ---- scene_mountain_bulk_and_height (sc_mountain_bulk_and_height) ----

    @suite.chain("scene_mountain_bulk_and_height", tick_cap=80000)
    def scene_mountain_bulk_and_height(t):
        s = bind(t)
        got = {}
        with t.component("start_small_list"):
            assert_small_list(s)
        for tag, band in (("mid", E_MID), ("low", E_BAND_LOW)):
            # independent: each band stages its own massif and ridge
            with t.component("mountain_bands_%s" % tag, independent=True):
                st = stage_massif_and_ridge(s, band)
                m_len, m_pts, m_rows = band_run(s, st["m_edge"], st["dir"], "%s: massif" % tag)
                r_len, _, _ = band_run(s, st["r_edge"], st["dir"], "%s: ridge" % tag)
                o_len, _, o_rows = lee_run(s, st["outcrop"], st["dir"], limit=20)
                w_len, _, _ = lee_run(s, st["wall"], st["dir"], limit=20)
                _, uprows = sun(s, [st["m_upsun"]])
                t._record("%s E %.1f massif %d ridge %d outcrop %d wall %d" % (tag, st["E"], m_len, r_len, o_len, w_len),
                          {"massif": m_len, "ridge": r_len, "outcrop": o_len, "wall": w_len})
                if "mountain" in str((uprows.get(st["m_upsun"]) or {}).get("cause") or "").lower():
                    fail("%s: up-sun side of massif reads mountain shade" % tag)
                if not (m_len > r_len > 0):
                    fail("%s: massif band (%d) not longer than ridge band (%d)" % (tag, m_len, r_len))
                if o_len != w_len or "mountain" in str((o_rows.get(ray_cells(st["outcrop"], st["dir"], 1)[0]) or {}).get("cause") or "").lower():
                    fail("%s: unroofed outcrop lee (%d) differs from wall (%d) or reads mountain cause" % (tag, o_len, w_len))
                # Colonist in massif band vs past its edge, in open sun (the site is asserted)
                past = m_pts[m_len]
                p_row = m_rows.get(past) or {}
                need(not (p_row.get("shade") or p_row.get("cause")), "%s: the cell past the massif's band, %s, is not open sun: %s" % (
                    tag, past, p_row.get("cause") or "shade %s" % p_row.get("shade")))
                p_in, p_out = adult(s, m_pts[0]), adult(s, past)
                oi, oo = offset(s, p_in), offset(s, p_out)
                need(oi is not None and oo is not None and oo > 0.5, "%s: band colonist offsets unreadable (%s, %s)" % (tag, oi, oo))
                if oi > 0.5:
                    fail("%s: colonist in mountain band feels %.2f C (open %.2f C)" % (tag, oi, oo))
                got[tag] = {"m": m_len, "r": r_len, "st": st}
        with t.component("lower_sun_longer_bands"):
            need("mid" in got and "low" in got, "both tiles not measured")
            if not (got["low"]["m"] > got["mid"]["m"] and got["low"]["r"] > got["mid"]["r"]):
                fail("bands not longer at lower E: massif %d vs %d, ridge %d vs %d" % (
                    got["low"]["m"], got["mid"]["m"], got["low"]["r"], got["mid"]["r"]))
        with t.component("foil_mountain_row_off"):
            need("low" in got, "low fixture missing")
            st = got["low"]["st"]
            set_rows(t, mountainShadeEnabled=False)
            looked(A.advance, s, RECOMPUTE)
            m_off, _, _ = lee_run(s, st["m_edge"], st["dir"], limit=40, cause_substr="mountain")
            set_rows(t, mountainShadeEnabled=True)
            t._record("mountainShadeEnabled off: mountain band %d" % m_off, m_off)
            if m_off > 0:
                fail("with mountainShadeEnabled off massif still casts %d mountain-band cells" % m_off)

    # ---- scene_mountain_mined_and_unroofed (sc_mountain_mined_and_unroofed) ----

    @suite.chain("scene_mountain_mined_and_unroofed", tick_cap=80000)
    def scene_mountain_mined_and_unroofed(t):
        s = bind(t)
        st = {}
        with t.component("start_massif_baseline"):
            assert_small_list(s)
            st.update(stage_massif_and_ridge(s, E_MID))
            mx, mz, mw, mh = st["massif_rect"]
            # Put natural Sandstone rock under part of the massif roof so we can mine it out cleanly.
            call(s, "jawa/build_batch", ops=";".join("Sandstone:%d,%d" % (mx + 4 + i, mz + 4 + j) for i in range(4) for j in range(4)),
                 stuff="Steel", faction="player")
            looked(A.advance, s, RECOMPUTE)
            m_len, m_pts, m_rows = lee_run(s, st["m_edge"], st["dir"], limit=40, cause_substr="mountain")
            need(m_len > 2, "baseline massif band too short: %d" % m_len)
            st["base_len"] = m_len
            st["base_pts"] = m_pts
            st["base_rows"] = {c: (m_rows[c].get("shade"), m_rows[c].get("cause")) for c in m_pts}
        with t.component("mined_massif_unchanged_and_roofs_cover"):
            need("base_pts" in st, "baseline missing")
            mx, mz, _, _ = st["massif_rect"]
            rx, rz, _, _ = st["ridge_rect"]
            # mining: the rock under the roof goes (a 4x4 room in the massif, the thin-roof colonist's cell in the ridge);
            # jawa/destroy_batch takes rects and categories (rect and defName were dropped unread: visit 1)
            d = call(s, "jawa/destroy_batch", rects="%d,%d,4,4;%d,%d,1,1" % (mx + 4, mz + 4, rx + 1, rz + 2),
                     categories="Building")
            need(d.get("success") is not False, "destroy_batch failed: %s" % json.dumps(d)[:200])
            looked(A.advance, s, RECOMPUTE)
            _, after_rows = sun(s, st["base_pts"])
            after = {c: (after_rows.get(c, {}).get("shade"), after_rows.get(c, {}).get("cause")) for c in st["base_pts"]}
            if after != st["base_rows"]:
                fail("mining under mountain roof changed the band")
            # Colonists under thin and thick mountain roof read no offset; open colonist reads full offset
            rx, rz, _, _ = st["ridge_rect"]
            p_thick = adult(s, (mx + 5, mz + 5))
            p_thin = adult(s, (rx + 1, rz + 2))
            p_open = adult(s, st["m_upsun"])
            o_th, o_tn, o_op = offset(s, p_thick), offset(s, p_thin), offset(s, p_open)
            need(all(v is not None for v in (o_th, o_tn, o_op)) and o_op > 0.5, "roof cover offsets unreadable")
            if o_th > 0.05 or o_tn > 0.05:
                fail("mountain roof cover failed: thick %.2f C, thin %.2f C (open %.2f C)" % (o_th, o_tn, o_op))
        with t.component("reload_band_equal"):
            need("base_pts" in st, "baseline missing")
            sv = call(s, "rimworld/save_game", saveName="ds_mined_reload_check")
            need(sv.get("success"), "save_game failed")
            ld = call(s, "rimworld/load_game_ready", saveName="ds_mined_reload_check")
            need(ld.get("success"), "load_game_ready failed")
            _, rel_rows = sun(s, st["base_pts"])
            reloaded = {c: (rel_rows.get(c, {}).get("shade"), rel_rows.get(c, {}).get("cause")) for c in st["base_pts"]}
            if reloaded != st["base_rows"]:
                fail("reloaded mountain band differs from pre-reload band")
        with t.component("unroofed_strip_shortens_band"):
            need("base_pts" in st, "baseline missing")
            ex, ez = st["m_edge"]
            dx = 1 if st["dir"][0] >= 0 else -1
            # Remove a 5-cell-deep strip of roof right at the sampled edge row
            x0 = ex - 4 if dx > 0 else ex
            r = call(s, "jawa/set_roof_batch", ops="None:%d,%d,5,3" % (x0, ez - 1), roofDef="None")
            need(r.get("success"), "unroof strip failed")
            looked(A.advance, s, RECOMPUTE)
            new_len, _, _ = lee_run(s, st["m_edge"], st["dir"], limit=40, cause_substr="mountain")
            t._record("unroofed strip: band %d -> %d" % (st["base_len"], new_len), [st["base_len"], new_len])
            if not (new_len < st["base_len"]):
                fail("removing edge mountain roof did not shorten the band (%d -> %d)" % (st["base_len"], new_len))

    # ---- scene_mountain_band_drawn (sc_mountain_band_drawn) ----

    @suite.chain("scene_mountain_band_drawn", tick_cap=80000)
    def scene_mountain_band_drawn(t):
        s = bind(t)
        drawn_lens = {}
        with t.component("start_small_list"):
            assert_small_list(s)
        # the low fixture stands last: each fixture's map replaces the one before, and the foil reads the low one's band
        # (staged before the pinned one, its cells were read on the pinned map: DirectSun rehearsal on Steve1 2026-12-12)
        for tag, band, biome in (("mid", E_MID, "Desert"), ("pinned", (35.0, 55.0), "RM_LongShade"), ("low", E_LOW, "Desert")):
            # independent: each height stages its own band; reads no earlier drawn_lens
            with t.component("drawn_band_%s" % tag, independent=True):
                st = stage_massif_and_ridge(s, band, biome=biome)
                call(s, "rimworld/jump_camera_to_cell", x=st["m_edge"][0], z=st["m_edge"][1])
                cam = call(s, "rimworld/get_camera_state")
                # the cell under the camera is mapPosition {x, z} (read live on ArchBig 2026-12-12); a top-level x never
                # existed, so this read was UNMEASURED on every run (visit 1: COULD NOT LOOK, camera state unreadable)
                at = cam.get("mapPosition") if isinstance(cam.get("mapPosition"), dict) else {}
                need(cam.get("success") is not False and num(at.get("x")) is not None and num(at.get("z")) is not None,
                     "%s: camera state unreadable: %s" % (tag, json.dumps(cam)[:200]))
                need(max(abs(num(at["x"]) - st["m_edge"][0]), abs(num(at["z"]) - st["m_edge"][1])) <= 2,
                     "%s: the camera is at %s, not on the band's edge %s" % (tag, at, st["m_edge"]))
                m_len, m_pts, m_rows = lee_run(s, st["m_edge"], st["dir"], limit=40, cause_substr="mountain")
                need(m_len > 1, "%s: grid band empty" % tag)
                looked(A.advance, s, 5)
                dc = drawn_cells(s, m_pts[:m_len + 4])
                rep = crown_report(s)
                band_drawn = int(float(rep.get("bandDrawn", "0")))
                matched = sum(1 for c in m_pts[:m_len] if dc.get(c, 0.0) > 0.05)
                past_drawn = [c for c in m_pts[m_len + 1:m_len + 4] if dc.get(c, 0.0) > 0.05]
                call(s, "rimworld/take_screenshot", fileName="ds_band_%s" % tag, suppressMessage=True)
                t._record("%s E %.1f grid %d drawn matched %d/%d bandDrawn %d" % (tag, st["E"], m_len, matched, m_len, band_drawn),
                          {"grid": m_len, "matched": matched, "past": past_drawn, "rep": rep})
                if matched < m_len or past_drawn or band_drawn <= 0:
                    fail("%s: drawn band disagrees with grid (matched %d/%d, past %s, bandDrawn %d)" % (
                        tag, matched, m_len, past_drawn, band_drawn))
                drawn_lens[tag] = {"len": m_len, "pts": m_pts[:m_len], "st": st}
        with t.component("drawn_band_longer_at_lower_sun"):
            need("mid" in drawn_lens and "low" in drawn_lens, "both tiles not measured")
            if not (drawn_lens["low"]["len"] > drawn_lens["mid"]["len"]):
                fail("drawn band not longer at lower sun (%d vs %d)" % (drawn_lens["low"]["len"], drawn_lens["mid"]["len"]))
        with t.component("foil_drawn_shadows_off"):
            need("low" in drawn_lens, "low fixture missing")
            pts = drawn_lens["low"]["pts"]
            # The drawn layer joins two sources: the band (renderedCrownShadows) and, since e8215e2d03, the real shade's
            # lee cells (drawnShadeEnabled), which the massif's own rock casts over the band's first cells. The foil
            # switches the band's row off and reads that the band's cells go (the report's bandDrawn); the cells that
            # stay drawn must be the real shade's, so the real shade's row goes off beside it and the layer holds
            # neither (DirectSun visit 2, ArchSmall 2026-12-15: 3 cells left with only the band's row off).
            set_rows(t, renderedCrownShadows=False)
            looked(A.advance, s, 5)
            band_off = int(float(crown_report(s).get("bandDrawn", "-1")))
            set_rows(t, drawnShadeEnabled=False)
            looked(A.advance, s, 5)
            dc = drawn_cells(s, pts)
            rep = crown_report(s)
            _, grows = sun(s, pts)
            set_rows(t, renderedCrownShadows=True, drawnShadeEnabled=True)
            still_drawn = [c for c in pts if dc.get(c, 0.0) > 0.01]
            still_grid = [c for c in pts if (grows.get(c) or {}).get("shade")]
            t._record("renderedCrownShadows off: band drawn %d; with the real shade off too: drawn %d grid %d" % (
                band_off, len(still_drawn), len(still_grid)), rep)
            if band_off != 0 or still_drawn or not still_grid:
                fail("with renderedCrownShadows off: band cells drawn %d (want 0); with drawnShadeEnabled off too: drawn "
                     "cells %d (want 0), grid cells %d (want > 0)" % (band_off, len(still_drawn), len(still_grid)))

    # ---- scene_crops_in_shade (sc_crops_in_shade) ----

    @suite.chain("scene_crops_in_shade", tick_cap=80000)
    def scene_crops_in_shade(t):
        s = bind(t)
        last_crops = None
        with t.component("start_small_list"):
            assert_small_list(s)
        for tag, band in (("low", E_LOW), ("high", E_HIGH)):
            # independent: each height sows its own crops; does not read last_crops
            with t.component("crops_%s" % tag, independent=True):
                st = stage_massif_and_ridge(s, band, min_air=GROW_AIR)
                m_len, m_pts, _ = lee_run(s, st["m_edge"], st["dir"], limit=40, cause_substr="mountain")
                # the mountain rises from an edge of height about one (RM_MountainShade.HeightAt), so under the high sun
                # its band is empty, as a wall's lee is: the band row stands on the low tile ('high: no mountain band
                # cell', DirectSun rehearsal on Steve1 2026-12-12)
                need(m_len >= 1 or tag == "high", "%s: no mountain band cell" % tag)
                t._record("%s crops: mountain band %d cells at E %s" % (tag, m_len, st.get("E")), m_len)
                ax, az, _, _ = st["arena"]
                dx, dz = st["dir"]
                # Stage a wall, a shade tent, a grown pine (own crown), and a powered sun lamp in a second wall's lee.
                # Under a high sun a wall (1.0 high) throws no lee: its cast is shorter than a cell (RM_SunHeatMath.
                # CastInto; the toy world's realistic cast read the lee crop's rate = open). There the lee is a long-shade
                # mast's (3 x 1, lee height 4.5, one cell of lee at least), read past the mast's footprint.
                caster = "RM_LongShadeMast" if tag == "high" else "Wall"
                past = (2 if abs(dx) >= abs(dz) else 1) if tag == "high" else 1
                # The layout shifts until every staged cell reads open sun, as the camp's does: at a low sun the massif's
                # band reached the fixed cells ((55, 55) 'mountain shade', DirectSun rehearsal on ArchBig 2026-12-12)
                lee_of = lambda c: ray_cells(c, st["dir"], past)[-1]  # noqa: E731
                # A twin sun lamp stands in open sun ('lamp_open'), 15 cells clear of every other crop: under a low sun
                # the open sky lights a crop less than a lit lamp does (the lamp row 100 % against the open's 40 %:
                # DirectSun rehearsal on Steve1 2026-12-12), so the shaded lamp row is compared with its lit twin
                g = open_layout(s, st, {"w1": (40, 14), "w2": (40, 24), "tent": (50, 14), "tree": (50, 24), "open": (40, 40),
                                        "lamp_open": (55, 40)},
                                lambda g: [g["w1"], lee_of(g["w1"]), g["w2"], lee_of(g["w2"]), g["tent"], g["tree"],
                                           g["open"], g["lamp_open"], (g["lamp_open"][0], g["lamp_open"][1] + 1)],
                                "%s crops" % tag)
                w1, w2, tent, tree, open_c, lamp_open = g["w1"], g["w2"], g["tent"], g["tree"], g["open"], g["lamp_open"]
                lee1, lee2 = lee_of(w1), lee_of(w2)
                band_c = m_pts[0] if m_len >= 1 else None
                need_clear_of_rock(st, [w1, lee1, w2, lee2, tent, tree, open_c, lamp_open])
                need_open_sun(s, [w1, lee1, w2, lee2, tent, tree, open_c, lamp_open], "%s crops" % tag)
                lamp_cs = [(lee2[0], lee2[1] + 1), (lamp_open[0], lamp_open[1] + 1)]
                call(s, "jawa/build_batch", ops="%s:%d,%d;%s:%d,%d;RM_ShadeTent:%d,%d" % (
                    (caster,) + w1 + (caster,) + w2 + tent), stuff="Steel", faction="player")
                call(s, "jawa/set_plants", ops="Plant_TreeSnagroot:%d,%d,1,1" % tree, growth=1.0, clearFirst=False)
                looked(A.advance, s, RECOMPUTE)
                # Verify glow grid is untouched by cast shade (R_glow_untouched), before any lamp stands: a lit sun lamp
                # lights the ground 14 cells around it above a low sun's sky glow, and the lamp row's lamp stands 10 cells
                # from this lee cell ('low: glow grid differs in wall lee (0.500 vs open 0.303)', DirectSun rehearsals on
                # ArchSmall 2026-12-12)
                _, lee_row = sun(s, [lee1])
                need((lee_row.get(lee1) or {}).get("shade"), "%s: the first caster's lee cell %s reads no shade" % (tag, lee1))
                g_open, g_lee = ground_glow(s, open_c), ground_glow(s, lee1)
                need(g_open is not None and g_lee is not None, "%s: glow grid unreadable" % tag)
                t._record("%s glow before the lamps: lee %.3f open %.3f" % (tag, g_lee, g_open), [g_lee, g_open])
                if abs(g_open - g_lee) > 0.02:
                    fail("%s: glow grid differs in wall lee (%.3f vs open %.3f)" % (tag, g_lee, g_open))
                call(s, "jawa/build_batch", ops="SunLamp:%d,%d;SunLamp:%d,%d" % (lamp_cs[0] + lamp_cs[1]), stuff="Steel",
                     faction="player")
                # the lamps are lit: no generator stands in the scene, so their power is switched on and read back (unlit,
                # the lamp row grew at the lee's 16 % against the open's 40 %: DirectSun rehearsal on Steve1 2026-12-12)
                lamps = call(s, "jawa/list_things", defName="SunLamp", limit=10).get("things") or []
                lamp_ids = []
                for lamp_c in lamp_cs:
                    lamp_id = next((th.get("id") for th in lamps if (th.get("x"), th.get("z")) == lamp_c), None)
                    need(lamp_id is not None, "%s: the sun lamp at %s did not stand: %s" % (tag, lamp_c, json.dumps(lamps)[:160]))
                    lit = call(s, "jawa/power_net", thing=lamp_id, forcePowerOn=True)
                    need(lit.get("powerOnAfter") is True, "%s: the sun lamp could not be lit: %s" % (tag, json.dumps(lit)[:200]))
                    lamp_ids.append(lamp_id)
                # Sow rice and devilstrand (highest vanilla min growth light) across all cells. None under the shade tent:
                # the tent is a building, and the game sows no plant under a building, so a player has no tent-shaded
                # crop (DirectSun rehearsal on Steve1 2026-12-12: 'missing sown plants: tent'); the tent stays a caster.
                # Each crop clears its own 1 x 1 cells first: sown additively, the devilstrand found the rice still standing
                # and no cell took it (DirectSun rehearsal on Steve1 2026-12-12: 'missing sown plants' at all five slots)
                slots = {"open": open_c, "lee": lee1, "band": band_c, "lamp": lee2, "lamp_open": lamp_open}
                slots = {k: c for k, c in slots.items() if c is not None}
                for crop_def in ("Plant_Rice", "Plant_Devilstrand"):
                    ops = ";".join("%s:%d,%d,1,1" % (crop_def, c[0], c[1]) for c in slots.values())
                    sown = call(s, "jawa/set_plants", ops=ops, growth=0.3, clearFirst=True)
                    looked(A.advance, s, 2000)
                    at_local_day(s)     # the advances carried the clock past noon (crops_are_read_at_local_noon)
                    listed = call(s, "jawa/list_things", defName=crop_def, limit=30).get("things") or []
                    by_pos = {(th.get("x"), th.get("z")): th.get("id") for th in listed}
                    need(all(c in by_pos for c in slots.values()), "%s %s: missing sown plants: %s (set_plants: %s)" % (
                        tag, crop_def, {k: c for k, c in slots.items() if c not in by_pos}, json.dumps(sown)[:300]))
                    rates = {k: growth_rate(s, by_pos[c]) for k, c in slots.items()}
                    need(all(v is not None for v in rates.values()), "%s %s: unreadable growth rates %s" % (tag, crop_def, rates))
                    for lamp_id in lamp_ids:
                        on = call(s, "jawa/power_net", thing=lamp_id)
                        need(on.get("powerOnBefore") is True, "%s %s: a sun lamp went dark: %s" % (tag, crop_def, json.dumps(on)[:200]))
                    t._record("%s %s rates %s" % (tag, crop_def, rates), rates)
                    need_open_grows(rates["open"], "%s %s" % (tag, crop_def))
                    for sh_k in [k for k in ("lee", "band") if k in slots]:
                        if not (0.0 < rates[sh_k] < rates["open"]):
                            fail("%s %s: %s rate %.1f not strictly between 0 and open %.1f" % (tag, crop_def, sh_k, rates[sh_k], rates["open"]))
                    if abs(rates["lamp"] - rates["lamp_open"]) > 5.0:
                        fail("%s %s: sun-lamp crop rate in shade %.1f != its lit twin's in open sun %.1f" % (
                            tag, crop_def, rates["lamp"], rates["lamp_open"]))
                    last_crops = (slots, by_pos)    # the crop that still stands: the next sowing clears the one before
                # Own-crown check: tree growth rate matches an unshaded tree (no self-shade inspect line)
                tlist = call(s, "jawa/list_things", defName="Plant_TreeSnagroot", limit=10).get("things") or []
                tid = next((th.get("id") for th in tlist if (th.get("x"), th.get("z")) == tree), None)
                need(tid is not None, "%s: wild tree missing" % tag)
                t_lines = inspect_lines(s, tid)
                need(t_lines is not None, "%s: tree inspect unreadable" % tag)
                if any("shaded" in l.lower() and "canopy" in l.lower() for l in t_lines):
                    fail("%s: tree is shaded by its own crown: %s" % (tag, t_lines))
        with t.component("foil_shade_takes_light_off"):
            need(last_crops is not None, "no crop fixture for foil")
            slots, by_pos = last_crops
            set_rows(t, shadeTakesLightEnabled=False)
            looked(A.advance, s, RECOMPUTE)
            rates = {k: growth_rate(s, by_pos[c]) for k, c in slots.items()}
            shaded = [k for k in ("lee", "band") if k in slots]
            _, rows = sun(s, [slots[k] for k in shaded])
            set_rows(t, shadeTakesLightEnabled=True)
            need(all(v is not None for v in rates.values()), "foil growth rates unreadable")
            t._record("shadeTakesLightEnabled off: rates %s" % rates, rates)
            for sh_k in shaded:
                if abs(rates[sh_k] - rates["open"]) > 2.0 or not (rows.get(slots[sh_k]) or {}).get("shade"):
                    fail("with shadeTakesLightEnabled off: %s rate %.1f != open %.1f or shade gone" % (sh_k, rates[sh_k], rates["open"]))

    # ---- scene_panels_in_shade (sc_panels_in_shade) ----

    PANEL = [(i, j) for i in range(-1, 3) for j in range(-1, 3)]    # a 4x4 SolarGenerator's footprint from its cell

    def panel_cells(c):
        return [(c[0] + i, c[1] + j) for i, j in PANEL]

    def panel_side_walls(c, sdir):
        """The four cells one step up-sun of a panel's up-sun side (along the sun's main axis): their lee covers that
        side's first rows of the panel, a part of it (cot E 1 to 2.1 at E_MID)."""
        dx, dz = sdir
        if abs(dx) >= abs(dz):
            x = c[0] - 2 if dx > 0 else c[0] + 3
            return [(x, c[1] + j) for j in range(-1, 3)]
        z = c[1] - 2 if dz > 0 else c[1] + 3
        return [(c[0] + i, z) for i in range(-1, 3)]

    def open_panel_sites(s, st, c_band):
        """-> (c_sun, c_part): two squares of the arena whose panel footprint and side-wall cells read open sun, 8 cells
        apart at least, and 6 cells from every staged rock, wall and the band panel."""
        ax, az, aw, ah = st["arena"]
        keep = [st["massif_rect"], st["ridge_rect"], (st["outcrop"][0], st["outcrop"][1], 1, 1),
                (st["wall"][0], st["wall"][1], 1, 1), (c_band[0] - 1, c_band[1] - 1, 4, 4)]
        far = lambda c: all(not (rx - 6 <= c[0] < rx + rw + 6 and rz - 6 <= c[1] < rz + rh + 6)   # noqa: E731
                            for rx, rz, rw, rh in keep)
        found = []
        for gx in range(ax + 6, ax + aw - 6, 6):
            for gz in range(az + 6, az + ah - 6, 6):
                c = (gx, gz)
                if not far(c) or any(max(abs(c[0] - f[0]), abs(c[1] - f[1])) < 8 for f in found):
                    continue
                look = panel_cells(c) + panel_side_walls(c, st["dir"])
                _, rows = sun(s, look)
                if len(rows) == len(look) and all(not (rows[x].get("shade") or 0) and not rows[x].get("cause") for x in look):
                    found.append(c)
                    if len(found) == 2:
                        return found[0], found[1]
        need(False, "no two open 4x4 squares for the sun and part panels in the arena (found %s)" % found)

    @suite.chain("scene_panels_in_shade", tick_cap=60000)
    def scene_panels_in_shade(t):
        s = bind(t)
        pids = {}
        with t.component("start_three_panels"):
            assert_small_list(s)
            st = stage_massif_and_ridge(s, E_MID)
            m_len, m_pts, _ = lee_run(s, st["m_edge"], st["dir"], limit=40, cause_substr="mountain")
            need(m_len >= 5, "mountain band too short for a 4x4 solar panel: %d" % m_len)
            c_band = m_pts[2]
            # the sun and part panels stand on squares read open first, away from the staged casters; fixed offsets
            # put the 'part' panel in the massif's band on some suns, so part read as band (423 = 423, DirectSun
            # visit 1, Steve2 2026-12-11)
            c_sun, c_part = open_panel_sites(s, st, c_band)
            walls = panel_side_walls(c_part, st["dir"])
            call(s, "jawa/build_batch", ops=";".join(["Wall:%d,%d" % w for w in walls] + [
                "SolarGenerator:%d,%d" % c for c in (c_sun, c_part, c_band)]), stuff="Steel", faction="player")
            looked(A.advance, s, RECOMPUTE)
            gens = call(s, "jawa/list_things", defName="SolarGenerator", limit=10).get("things") or []
            for label, target in (("sun", c_sun), ("part", c_part), ("band", c_band)):
                hit = next((g.get("id") for g in gens if (g.get("x"), g.get("z")) == tuple(target)), None)
                need(hit is not None, "SolarGenerator %s not found at %s: %s" % (label, target, json.dumps(gens)[:200]))
                pids[label] = hit
            need(len(set(pids.values())) == 3, "the three panels are not three: %s" % pids)
            cells = {k: panel_cells(c) for k, c in (("sun", c_sun), ("part", c_part), ("band", c_band))}
            _, rows = sun(s, cells["sun"] + cells["part"] + cells["band"])
            shaded = {k: sum(1 for c in v if ((rows.get(c) or {}).get("shade") or 0) > 0) for k, v in cells.items()}
            band_all = all("mountain" in str((rows.get(c) or {}).get("cause") or "") for c in cells["band"])
            t._record("panel footprints shaded: %s; band all mountain %s" % (shaded, band_all), shaded)
            need(shaded["sun"] == 0 and 0 < shaded["part"] < 16 and band_all,
                 "the staging is not sun / part / band: shaded cells %s, band all mountain %s" % (shaded, band_all))
        with t.component("panel_outputs_ordered"):
            need(len(pids) == 3, "panels not staged")
            outs = {k: power_output(s, v) for k, v in pids.items()}
            need(all(v is not None for v in outs.values()), "panel outputs unreadable: %s" % outs)
            t._record("panel outputs W: %s" % outs, outs)
            if not (0.0 < outs["band"] < outs["part"] < outs["sun"]):
                fail("panel output order wrong (want 0 < band < part < sun): %s" % outs)
        with t.component("foil_shade_takes_light_off"):
            need(len(pids) == 3, "panels not staged")
            set_rows(t, shadeTakesLightEnabled=False)
            looked(A.advance, s, RECOMPUTE)
            outs = {k: power_output(s, v) for k, v in pids.items()}
            set_rows(t, shadeTakesLightEnabled=True)
            need(all(v is not None for v in outs.values()), "foil panel outputs unreadable")
            t._record("shadeTakesLightEnabled off: outputs %s" % outs, outs)
            if max(outs.values()) - min(outs.values()) > 5.0:
                fail("with shadeTakesLightEnabled off panels still differ: %s" % outs)

    # ---- scene_readouts_name_cause (sc_readouts_name_cause) ----

    @suite.chain("scene_readouts_name_cause", tick_cap=60000)
    def scene_readouts_name_cause(t):
        s = bind(t)
        st = {}
        with t.component("start_all_causes"):
            assert_small_list(s)
            mt = stage_massif_and_ridge(s, E_MID)
            m_len, m_pts, _ = lee_run(s, mt["m_edge"], mt["dir"], limit=40, cause_substr="mountain")
            need(m_len >= 2, "no mountain band cell")
            ax, az, _, _ = mt["arena"]
            # the cluster stands in the arena's half away from the massif and its band: stage_massif_and_ridge puts the
            # massif on the up-sun side, so fixed offsets put the tent and the open cell in or beside the massif on some
            # suns (DirectSun visit 1 run 5: shade tent->'roof', open->'roof')
            c_roof = arena_cell(mt, 40, 10)
            c_tent = arena_cell(mt, 48, 10)
            c_wall = arena_cell(mt, 40, 20)
            c_lee = ray_cells(c_wall, mt["dir"], 1)[0]
            c_mast = arena_cell(mt, 48, 20)
            c_mast_lee = ray_cells(c_mast, mt["dir"], 1)[0]
            c_tree = arena_cell(mt, 40, 30)
            c_open = arena_cell(mt, 56, 56)
            c_band = m_pts[0]
            c_harrok = arena_cell(mt, 48, 32)
            need_clear_of_rock(mt, [c_roof, c_tent, c_wall, c_lee, c_mast, c_mast_lee, c_tree, c_open, c_harrok])
            call(s, "jawa/build_batch", ops="Wall:%d,%d;Wall:%d,%d;RM_ShadeTent:%d,%d;RM_LongShadeMast:%d,%d;SolarGenerator:%d,%d" % (
                (c_roof[0], c_roof[1] - 1) + c_wall + c_tent + c_mast + m_pts[1]), stuff="Steel", faction="player")
            call(s, "jawa/set_roof_batch", ops="RoofConstructed:%d,%d,1,1" % c_roof)
            call(s, "jawa/set_plants", ops="Plant_TreeSnagroot:%d,%d,1,1;Plant_Rice:%d,%d,1,1" % (c_tree + c_lee), growth=0.8, clearFirst=False)
            looked(A.advance, s, RECOMPUTE)
            # The mod names the strongest cause at a cell, 'moving shade' last on a tie (RM_SunHeatMath.ShadeCauseWord),
            # so the harrok's lee is read only on a cell that no other cause shades. Which cells round its place those
            # are is read here, before any harrok stands: a read that owes nothing to the moving shade.
            near = [(c_harrok[0] + i, c_harrok[1] + k) for i in range(-6, 7) for k in range(-6, 7)]
            _, before = sun(s, near)
            clear = {c for c in near if c in before and not (before[c] or {}).get("cause") and not (before[c] or {}).get("shade")}
            c_place = ray_cells(c_harrok, mt["dir"], 1)[0]
            need(c_place in clear, "the cell %s down-sun of the harrok's place %s is shaded before any harrok stands: %s" % (
                c_place, c_harrok, before.get(c_place)))
            sp = call(s, "jawa/spawn_pawn", kindDef="RM_Harrok", x=c_harrok[0], z=c_harrok[1], faction="player", count=1)
            need(sp.get("pawns"), "harrok failed to spawn")
            harrok = sp["pawns"][0].get("id") or sp["pawns"][0].get("thingId")
            # the moving cell is read from where the harrok stands now, after one moving-shade refresh (60 ticks): it
            # wanders, and the cell down-sun of its spawn read '' (DirectSun visit 1, Steve2 2026-12-11)
            looked(A.advance, s, 90)
            for _ in range(3):
                at_moving_refresh(s)        # no advance from here to the readout: the lee lies by this cell
                pos = where(s, harrok)
                need(pos is not None, "the harrok's cell is unreadable")
                c_moving = ray_cells(pos, mt["dir"], 1)[0]
                if c_moving in clear:
                    break
                # it strayed to where another cause shades its down-sun cell (beside the tent: "moving->'shade tent'"
                # with the moving row off, ArchBig 2026-12-13): back to its place, then read again
                walk_trace(s, harrok, c_harrok, drafted=None, ticks=1800)
            else:
                unmeasured("the harrok does not stay clear of the other shade: at %s its down-sun cell %s is not one of "
                           "the cells read unshaded round its place %s (the site, not the mod)" % (pos, c_moving, c_harrok))
            hc, cot = 0.5 * 3.0, 1.0 / math.tan(math.radians(mt["E"]))
            c_canopy = (int(round(c_tree[0] + mt["dir"][0] * min(16.0, hc * cot))),
                        int(round(c_tree[1] + mt["dir"][1] * min(16.0, hc * cot))))
            crop = next((th.get("id") for th in (call(s, "jawa/list_things", defName="Plant_Rice", limit=10).get("things") or [])
                         if (th.get("x"), th.get("z")) == c_lee), None)
            panel = next((th.get("id") for th in (call(s, "jawa/list_things", defName="SolarGenerator", limit=10).get("things") or [])), None)
            need(crop and panel, "crop or panel missing")
            st.update({"causes": {"roof": c_roof, "shade tent": c_tent, "lee": c_lee, "mast": c_mast_lee,
                                  "canopy": c_canopy, "mountain": c_band, "moving": c_moving},
                       "open": c_open, "crop": crop, "panel": panel})
        with t.component("readouts_and_inspect_lines"):
            need("causes" in st, "causes not staged")
            cells = list(st["causes"].values()) + [st["open"]]
            _, rows = sun(s, cells)
            need(len(rows) == len(cells), "shadegrid_read short")
            expect_words = {"roof": "roof", "shade tent": "tent", "lee": "lee", "mast": "lee",
                            "canopy": "canopy", "mountain": "mountain", "moving": "moving"}
            bad = []
            for k, word in expect_words.items():
                got_cause = str((rows.get(st["causes"][k]) or {}).get("cause") or "").lower()
                if word not in got_cause:
                    bad.append("%s->%r" % (k, got_cause))
            open_cause = (rows.get(st["open"]) or {}).get("cause")
            if open_cause:
                bad.append("open->%r" % (open_cause,))
            c_lines = inspect_lines(s, st["crop"])
            p_lines = inspect_lines(s, st["panel"])
            need(c_lines is not None and p_lines is not None, "crop/panel inspect unreadable")
            if not any("shaded" in l.lower() and "lee" in l.lower() for l in c_lines):
                bad.append("crop inspect missing shaded cause: %s" % c_lines)
            if not any("shaded" in l.lower() and "mountain" in l.lower() for l in p_lines):
                bad.append("panel inspect missing shaded cause: %s" % p_lines)
            call(s, "rimworld/take_screenshot", fileName="ds_readouts", suppressMessage=True)
            t._record("readouts checked: bad=%s" % bad, {"bad": bad, "crop": c_lines, "panel": p_lines})
            if bad:
                fail("readout mismatches: %s" % "; ".join(bad))
        with t.component("foil_light_off_clears_crop_line"):
            need("crop" in st, "crop missing")
            set_rows(t, shadeTakesLightEnabled=False)
            looked(A.advance, s, 60)
            c_lines = inspect_lines(s, st["crop"])
            set_rows(t, shadeTakesLightEnabled=True)
            need(c_lines is not None, "foil crop inspect unreadable")
            if any("shaded" in l.lower() for l in c_lines):
                fail("with shadeTakesLightEnabled off crop still shows shaded line: %s" % c_lines)

    # ---- scene_sand_glare (sc_sand_glare) ----

    @suite.chain("scene_sand_glare", tick_cap=80000)
    def scene_sand_glare(t):
        s = bind(t)
        last = None
        with t.component("start_small_list"):
            assert_small_list(s)
        for tag, biome in (("desert", "Desert"), ("forest", "TemperateForest")):
            # independent: each height stages its own sand; does not read last
            with t.component("glare_%s" % tag, independent=True):
                map_at(s, E_LEE, biome)
                looked(A.hold_sky_clear, s, "glare_" + tag)
                e, sdir = assert_fixed_sun(s, E_LEE)
                mi = call(s, "jawa/map_info")
                cx, cz = site(s, (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE))
                # Lay natural Sand and PavedTile floor over Sand
                call(s, "jawa/set_terrain_batch", ops="Sand:%d,%d,10,10;PavedTile:%d,%d,4,4" % (cx - 5, cz - 5, cx + 1, cz - 5))
                w_sand, w_pave = (cx - 3, cz + 1), (cx + 2, cz - 3)
                lee_sand, lee_pave = ray_cells(w_sand, sdir, 1)[0], ray_cells(w_pave, sdir, 1)[0]
                call(s, "jawa/build_batch", ops="Wall:%d,%d;Wall:%d,%d" % (w_sand + w_pave), stuff="Steel", faction="player")
                looked(A.advance, s, RECOMPUTE)
                p_sand = adult(s, (cx - 3, cz - 3))
                p_pave = adult(s, (cx + 2, cz - 2))
                p_gog = adult(s, (cx - 1, cz - 3))
                w = call(s, "jawa/pawn_gear", **{"pawn": p_gog, "action": "wear", "def": "RM_SunGogglesGlass"})
                need(w.get("success"), "%s: goggles could not be worn: %s" % (tag, w.get("message")))
                hold(s, p_sand, p_pave, p_gog)
                # advance-for: the controls' resolution: sand reads 0.100 here (Steve2 2026-12-15) against the paving's
                # and goggles' line of 0.001, so a leak of 1 % of the sand's glare reads; a stop at the sand's own 0.01
                # would let a 6 % leak pass
                looked(A.advance, s, 3000)
                g_s, g_p, g_g = (hediff_sev(s, p, "RM_GlareBlind") for p in (p_sand, p_pave, p_gog))
                _, rows = sun(s, [lee_sand, lee_pave])
                for c in (lee_sand, lee_pave):
                    rc = rows.get(c) or {}
                    need((rc.get("shade") or 0) >= 0.99 and rc.get("cause") == "lee",
                         "%s: %s is not in a wall's full lee: %s" % (tag, c, rc))
                ex_s, ex_p = (rows.get(lee_sand) or {}).get("exposure"), (rows.get(lee_pave) or {}).get("exposure")
                need(all(v is not None for v in (g_s, g_p, g_g, ex_s, ex_p)), "%s: glare reads empty" % tag)
                t._record("%s glare: sand %.3f pave %.3f gog %.3f; lee exp sand %.2f pave %.2f" % (tag, g_s, g_p, g_g, ex_s, ex_p),
                          [g_s, g_p, g_g, ex_s, ex_p])
                if not (g_s > 0.01 and g_p <= 0.001 and g_g <= 0.001):
                    fail("%s: glare hediffs wrong (sand %.3f, pave %.3f, goggles %.3f)" % (tag, g_s, g_p, g_g))
                if not (ex_s > 0.05 and ex_p <= 0.01):
                    fail("%s: lee exposure wrong (sand %.2f, paved %.2f)" % (tag, ex_s, ex_p))
                last = {"sand_c": (cx - 3, cz - 2), "lee_sand": lee_sand}
        with t.component("foil_sand_glare_off"):
            need(last is not None, "no glare fixture")
            set_rows(t, sandGlareEnabled=False)
            looked(A.advance, s, RECOMPUTE)
            p_fresh = adult(s, last["sand_c"])
            hold(s, p_fresh)
            looked(A.advance, s, 1500)
            g_off = hediff_sev(s, p_fresh, "RM_GlareBlind")
            _, rows = sun(s, [last["lee_sand"]])
            ex_off = (rows.get(last["lee_sand"]) or {}).get("exposure")
            set_rows(t, sandGlareEnabled=True)
            need(g_off is not None and ex_off is not None, "foil glare reads empty")
            t._record("sandGlareEnabled off: hediff %.3f lee exp %.2f" % (g_off, ex_off), [g_off, ex_off])
            if g_off > 0.001 or ex_off > 0.01:
                fail("with sandGlareEnabled off: glare %.3f, lee exp %.2f" % (g_off, ex_off))

    # ---- scene_band_takes_heat_and_light (sc_band_takes_heat_and_light, interaction) ----

    @suite.chain("scene_band_takes_heat_and_light", tick_cap=60000)
    def scene_band_takes_heat_and_light(t):
        s = bind(t)
        st = {}
        with t.component("start_straddling_camp"):
            assert_small_list(s)
            mt = stage_massif_and_ridge(s, E_MID)
            m_len, m_pts, _ = lee_run(s, mt["m_edge"], mt["dir"], limit=40, cause_substr="mountain")
            # the massif is rock, so its own lee (cot E cells, under 2.2 at E 25) lies first behind it: the in-band half
            # and its 4x4 panel stand past that lee, so the mountain row alone tells the halves apart (visit 1)
            need(m_len >= 8 and len(m_pts) > m_len + 5, "band edge not straddleable (len %d)" % m_len)
            c_in, c_out = m_pts[5], m_pts[m_len + 3]
            side = (0, 1) if abs(mt["dir"][0]) >= abs(mt["dir"][1]) else (1, 0)
            p_in_c = (c_in[0] + 4 * side[0], c_in[1] + 4 * side[1])
            p_out_c = (c_out[0] + 4 * side[0], c_out[1] + 4 * side[1])
            call(s, "jawa/set_plants", ops="Plant_Rice:%d,%d,1,1;Plant_Rice:%d,%d,1,1" % (c_in + c_out), growth=0.3, clearFirst=False)
            call(s, "jawa/build_batch", ops="SolarGenerator:%d,%d;SolarGenerator:%d,%d" % (p_in_c + p_out_c), stuff="Steel", faction="player")
            looked(A.advance, s, RECOMPUTE)
            at_local_day(s)     # the advances carried the clock past noon (crops_are_read_at_local_noon)
            crops = {(th.get("x"), th.get("z")): th.get("id") for th in (call(s, "jawa/list_things", defName="Plant_Rice", limit=10).get("things") or [])}
            gens = call(s, "jawa/list_things", defName="SolarGenerator", limit=10).get("things") or []
            g_in = next((g.get("id") for g in gens if abs((g.get("x") or 0) - p_in_c[0]) <= 2 and abs((g.get("z") or 0) - p_in_c[1]) <= 2), None)
            g_out = next((g.get("id") for g in gens if abs((g.get("x") or 0) - p_out_c[0]) <= 2 and abs((g.get("z") or 0) - p_out_c[1]) <= 2), None)
            need(c_in in crops and c_out in crops and g_in and g_out, "straddling rice/panels missing")
            st.update({"c_in": c_in, "c_out": c_out, "crop_in": crops[c_in], "crop_out": crops[c_out], "p_out_c": p_out_c,
                       "gen_in": g_in, "gen_out": g_out, "pawn_in": adult(s, c_in), "pawn_out": adult(s, c_out)})
        with t.component("drawn_heat_and_light_agree"):
            need("c_in" in st, "straddling camp missing")
            dc = drawn_cells(s, [st["c_in"], st["c_out"]])
            oi, oo = offset(s, st["pawn_in"]), offset(s, st["pawn_out"])
            ri, ro = growth_rate(s, st["crop_in"]), growth_rate(s, st["crop_out"])
            pi, po = power_output(s, st["gen_in"]), power_output(s, st["gen_out"])
            need(all(v is not None for v in (oi, oo, ri, ro, pi, po)), "interaction reads empty")
            t._record("in vs out: drawn %.2f/%.2f, offset %.1f/%.1f, rice %.1f/%.1f, panel %.0f/%.0f" % (
                dc.get(st["c_in"], 0), dc.get(st["c_out"], 0), oi, oo, ri, ro, pi, po), [dc, oi, oo, ri, ro, pi, po])
            need_open_grows(ro, "interaction rice")
            if not (dc.get(st["c_in"], 0) > 0.05 and dc.get(st["c_out"], 0) <= 0.01):
                fail("drawn band does not cover the shaded half alone: %s" % dc)
            if not (oi <= 0.5 and oo > 0.5 and 0.0 < ri < ro and 0.0 < pi < po):
                fail("heat/light mismatch across band edge: offset %.1f/%.1f rice %.1f/%.1f panel %.0f/%.0f" % (oi, oo, ri, ro, pi, po))
        with t.component("foil_mountain_shade_off"):
            need("c_in" in st, "straddling camp missing")
            set_rows(t, mountainShadeEnabled=False)
            looked(A.advance, s, RECOMPUTE)
            dc = drawn_cells(s, [st["c_in"], st["c_out"]])
            ri, ro = growth_rate(s, st["crop_in"]), growth_rate(s, st["crop_out"])
            pi, po = power_output(s, st["gen_in"]), power_output(s, st["gen_out"])
            _, out_cells = sun(s, panel_cells(st["p_out_c"]))
            set_rows(t, mountainShadeEnabled=True)
            need(all(v is not None for v in (ri, ro, pi, po)), "foil reads empty: rice in/out %s/%s, panel in/out %s/%s; "
                 "lines %s; %s" % (ri, ro, pi, po, [(k, (inspect_lines(s, st[k]) or [])[:6]) for k in ("crop_in", "crop_out", "gen_in", "gen_out")],
                                   foil_cause_reading(s, st)))
            # the band's direction only: the in-band half is no darker than the open half. The open half's panel may keep a
            # shaded cell of its own (1636 W of 1700, the same with the row on and off: DirectSun rehearsals 2026-12-12);
            # its cells' shade and cause are recorded beside the reading
            t._record("mountainShadeEnabled off: drawn %s rice %.1f/%.1f panel %.0f/%.0f; open panel's shaded cells %s" % (
                dc, ri, ro, pi, po, sorted((c, r.get("shade"), r.get("cause")) for c, r in out_cells.items() if r.get("shade"))),
                [dc, ri, ro, pi, po])
            if dc.get(st["c_in"], 0) > 0.01 or ri < ro - 2.0 or pi < po - 5.0:
                fail("with mountainShadeEnabled off the band's half still loses: drawn %s rice %.1f/%.1f panel %.0f/%.0f" % (dc, ri, ro, pi, po))

    # ---- scene_whole_mountain_camp (sc_whole_mountain_camp) ----

    @suite.chain("scene_whole_mountain_camp", tick_cap=200000)
    def scene_whole_mountain_camp(t):
        s = bind(t)
        with t.component("start_small_list"):
            assert_small_list(s)

        camp_tiles = []

        def run_camp(tag, band, biome, second_order=False, herd=None, avoid=()):
            """herd: "hot" (a herd that finds the open sun hot dashes from the band), "cold" (the desert herd grazes in
            the open), None (no herd claim: under a low sun no herd kind finds the open sun hot, RM_ShadeHop.OpenSunIsHot,
            so the bar's two hot tiles are the mid and high ones; DirectSun rehearsal on Steve1 2026-12-12)."""
            base = log_base(s)
            # a hot camp stands on its band's hottest tile: on a mild one no herd finds the open sun hot (tile_in_band)
            st = stage_massif_and_ridge(s, band, biome=biome, avoid=tuple(avoid), min_air=None if herd == "cold" else GROW_AIR,
                                        hottest=(herd == "hot"))
            camp_tiles.append(call(s, "jawa/map_info").get("tile"))
            m_len, m_pts, _ = lee_run(s, st["m_edge"], st["dir"], limit=65, cause_substr="mountain")
            need(m_len >= 4, "%s: band too short (%d)" % (tag, m_len))
            c_band = m_pts[1]
            # the open colonist stands on the first cell past the band that reads open sun: two cells past it the ray
            # crossed another caster's lee, and the open colonist felt 0.0 ('low: colonist offsets unreadable (open 0.0
            # band 0.0 tent 1.99)', DirectSun rehearsal on Steve1 2026-12-12)
            # and on the arena's soil: the stage paints soil on the arena alone, and a desert map's ground outside it
            # takes no rice ('low: camp rice missing', DirectSun rehearsal on Steve1 2026-12-12)
            ax, az, aw, ah = st["arena"]
            past = [c for c in list(m_pts[m_len + 2:]) + [st["m_upsun"]]
                    if ax + 2 <= c[0] <= ax + aw - 3 and az + 2 <= c[1] <= az + ah - 3]
            lit = set(open_cells(s, past))
            c_open = next((c for c in past if c in lit), None)
            need(c_open is not None, "%s: no open-sun cell on the arena past the band or up-sun of the massif" % tag)
            # the tent, tree and wall keep clear of both crop cells, so that neither stands under them or in their lee,
            # and stand within a herd's reach of the band (camp_shade_sites)
            c_tent, c_tree, c_wall = camp_shade_sites(s, st, c_band, c_open, "%s camp" % tag)
            need_clear_of_rock(st, [c_tent, c_tree, c_wall])
            sown = {}
            tent_build = []

            def step_a():
                sown.update(call(s, "jawa/set_plants", ops="Plant_Rice:%d,%d,1,1;Plant_Rice:%d,%d,1,1" % (c_band + c_open),
                                 growth=0.3, clearFirst=False))
                # a wall of steel, a tent of cloth: RM_ShadeTent is made of fabric or leather
                tent_build.append(json.dumps(call(s, "jawa/build_batch", ops="Wall:%d,%d" % c_wall, stuff="Steel",
                                                  faction="player"))[:200])
                tent_build.append(json.dumps(call(s, "jawa/build_batch", ops="RM_ShadeTent:%d,%d" % c_tent, stuff="Cloth",
                                                  faction="player"))[:400])

            def step_b():
                call(s, "jawa/set_plants", ops="Plant_TreeSnagroot:%d,%d,1,1" % c_tree, growth=1.0, clearFirst=False)
                tent_build.append("panels " + json.dumps(call(s, "jawa/build_batch", ops="SolarGenerator:%d,%d;SolarGenerator:%d,%d" % (
                    (m_pts[2][0], m_pts[2][1] + 5) + (c_open[0], c_open[1] + 5)), stuff="Steel", faction="player"))[:900])

            (step_b() if second_order else step_a())
            (step_a() if second_order else step_b())
            # the wait for the grid, in thirds, watching the tent and any fire: a tent that stood after its build and was
            # rubble at the read (DirectSun diagnostic rehearsals, ArchBig 2026-12-14: upper_hot)
            tent_trace = []
            for k in range(3):
                looked(A.advance, s, RECOMPUTE // 3)
                tent_trace.append((
                    [th.get("hitPoints") for th in (call(s, "jawa/list_things", defName="RM_ShadeTent", limit=5).get("things") or [])],
                    [(th.get("x"), th.get("z")) for th in (call(s, "jawa/list_things", defName="Fire", limit=20).get("things") or [])][:6],
                    num(call(s, "jawa/cell_temperature", cell="%d,%d" % tuple(c_tent)).get("outdoorTemp")),
                    [c.get("def") for c in call(s, "jawa/weather_get").get("conditions") or []]))
            looked(A.advance, s, RECOMPUTE - 3 * (RECOMPUTE // 3))
            # Check colonist offsets, rice, panels, drawn band, and herd
            tent_before = [(th.get("x"), th.get("z"), th.get("hitPoints")) for th in (
                call(s, "jawa/list_things", defName="RM_ShadeTent", limit=10).get("things") or [])]
            p_open, p_band, p_tent = adult(s, c_open), adult(s, c_band), adult(s, c_tent)
            # the site, before the mod is judged: the tent stands on its cell and each colonist on its own. The build's
            # reply and the spawn's cell were not read, so a tent that was never built or a colonist spawned off its cell
            # read as the mod's failure ('cold: shade cover failed (open 31.5 band 0.0 tent 31.5)', once in six runs of
            # the camp, DirectSun rehearsal on ArchSmall 2026-12-13)
            tents = [(th.get("x"), th.get("z")) for th in (call(s, "jawa/list_things", defName="RM_ShadeTent", limit=10).get("things") or [])]
            if c_tent not in tents:
                near = call(s, "jawa/list_things", rect="%d,%d,7,7" % (c_tent[0] - 3, c_tent[1] - 3), limit=40)
                here = [(th.get("def"), th.get("x"), th.get("z"), th.get("hitPoints")) for th in near.get("things") or []]
                tent_all = [(th.get("x"), th.get("z")) for th in (call(s, "jawa/list_things", defName="RM_ShadeTent", limit=50).get("things") or [])]
                raise TentLost("%s: no RM_ShadeTent stands on %s after the build (RM_ShadeTent things at %s, anywhere %s, before the colonists spawned %s; the tent's hit points, fires and "
                           "air and game conditions by third of the wait %s; map tile %s, biome %s; things within 3 cells %s; wall at %s, tree at %s, the builds' replies %s): the site, not the mod" % (
                               tag, c_tent, tents, tent_all, tent_before, tent_trace, call(s, "jawa/map_info").get("tile"),
                               call(s, "jawa/map_info").get("mapBiome"), here, c_wall, c_tree, tent_build))
            stand = {"open": (where(s, p_open), c_open), "band": (where(s, p_band), c_band), "tent": (where(s, p_tent), c_tent)}
            need(all(at == want for at, want in stand.values()), "%s: a colonist does not stand on its cell (stands, cell): %s"
                 % (tag, json.dumps(stand)))
            oo, ob, ot = offset(s, p_open), offset(s, p_band), offset(s, p_tent)
            need(all(v is not None for v in (oo, ob, ot)) and oo > 0.5, "%s: colonist offsets unreadable (open %s band %s tent %s)" % (
                tag, oo, ob, ot))
            if ob > 0.5 or ot > FAR_LESS * oo:
                # the failing moment carries the three cells' shade rows
                _, at_tent = sun(s, [c_tent, c_band, c_open])
                fail("%s: shade cover failed (open %.1f band %.1f tent %.1f); the tent stands on %s and each colonist on its "
                     "cell; the shade rows read tent %s band %s open %s" % (
                         tag, oo, ob, ot, c_tent, json.dumps(at_tent.get(c_tent)), json.dumps(at_tent.get(c_band)),
                         json.dumps(at_tent.get(c_open))))
            at_local_day(s)     # the advances carried the clock past noon (crops_are_read_at_local_noon)
            crops = {(th.get("x"), th.get("z")): th.get("id") for th in (call(s, "jawa/list_things", defName="Plant_Rice", limit=10).get("things") or [])}
            need(c_band in crops and c_open in crops, "%s: camp rice missing (band %s, open %s; set_plants %s)" % (
                tag, c_band, c_open, json.dumps(sown)[:300]))
            rb, ro = growth_rate(s, crops[c_band]), growth_rate(s, crops[c_open])
            need(rb is not None and ro is not None, "%s: rice rates unreadable" % tag)
            need_open_grows(ro, "%s camp rice" % tag, lines=None if ro else (inspect_lines(s, crops[c_open]), c_open,
                                                                         call(s, "jawa/glow_at", cells="%d,%d" % c_open)))
            if not (0.0 < rb < ro):
                fail("%s: camp rice in band %.1f vs open %.1f" % (tag, rb, ro))
            dc = drawn_cells(s, [c_band, c_open])
            if not (dc.get(c_band, 0) > 0.05 and dc.get(c_open, 0) <= 0.01):
                fail("%s: drawn band mismatch: %s" % (tag, dc))
            # a hot tile's herd is a kind for which the open sun is hot (the dash's opportunity); the cold tile's is the
            # desert herd, whose open sun there is not hot
            if herd is not None:
                kind = hot_herd_kind(s, c_band) if herd == "hot" else "Dromedary"
                need(kind is not None, "%s: no kind of %s finds the open sun hot (COULD NOT LOOK)" % (tag, list(HOT_HERDS)))
                got = watch_herd(s, kind, c_band, ticks=3000)
                t._record("%s herd %s: %s" % (tag, kind, got), got)
                need(got["samples"] > 0, "%s: herd unreadable" % tag)
                if herd == "cold" and got["dashed"]:
                    fail("%s: cold-tile herd dashed instead of grazing" % tag)
                if herd == "hot" and not got["dashed"]:
                    need(False, "%s: no hot-tile herd dash observed (COULD NOT LOOK): %s at %s, tent %s tree %s wall %s; saw %s" % (
                        tag, kind, c_band, c_tent, c_tree, c_wall, json.dumps(got.get("seen"))[:900]))
            sample = m_pts[:min(12, len(m_pts))] + [c_tent, c_open]
            _, pre = sun(s, sample)
            pre_map = {c: (pre.get(c, {}).get("shade"), pre.get(c, {}).get("cause")) for c in sample}
            if not second_order:
                sv = call(s, "rimworld/save_game", saveName="ds_camp_%s" % tag)
                ld = call(s, "rimworld/load_game_ready", saveName="ds_camp_%s" % tag)
                need(sv.get("success") and ld.get("success"), "%s: save/reload failed" % tag)
                _, post = sun(s, sample)
                post_map = {c: (post.get(c, {}).get("shade"), post.get(c, {}).get("cause")) for c in sample}
                if post_map != pre_map:
                    fail("%s: camp shade differs after reload" % tag)
            errs = log_errors(s, base)
            if errs:
                fail("%s: mod errors logged: %s" % (tag, errs[:2]))
            return pre_map

        def run_camp_again(tag, band, biome, tries=3, **kw):
            """run_camp, staged again on the band's next tile when its tent is gone at the read (TentLost): the hottest
            tile of the upper band lost its tent in three of five rehearsals, cause not found (DirectSun on ArchBig
            2026-12-14). Every try lost: UNMEASURED."""
            lost = []
            for _ in range(tries):
                try:
                    return run_camp(tag, band, biome, avoid=tuple(camp_tiles), **kw)
                except TentLost as e:
                    lost.append(str(e)[:700])
            unmeasured("%d tiles lost the tent: %s" % (tries, " || ".join(lost)))

        def run_camp_once(*a, **kw):
            try:
                return run_camp(*a, **kw)
            except TentLost as e:
                unmeasured(str(e))

        first_low = {}
        with t.component("camp_low_and_reload"):
            first_low["map"] = run_camp_once("low", E_LOW, "Desert", second_order=False)
        with t.component("camp_mid_hot"):
            run_camp_again("mid_hot", E_MID, "Desert", second_order=False, herd="hot")
        with t.component("camp_upper_hot"):
            # a second tile, not the mid one's: under a high sun the massif's band is too short for the camp
            run_camp_again("upper_hot", E_UPPER, "Desert", second_order=False, herd="hot")
        # independent: run_camp_once stages its own IceSheet tile; no avoid list, no set_rows
        with t.component("camp_cold_tile", independent=True):
            run_camp_once("cold", E_MID, "IceSheet", second_order=False, herd="cold")
        with t.component("foil_second_build_order"):
            need("map" in first_low, "first run missing")
            second = run_camp_once("low_order2", E_LOW, "Desert", second_order=True)
            if len(second) != len(first_low["map"]):
                fail("second build order shade map size changed")

    # ---- check_tick_cost (C_tick_cost) ----

    @suite.chain("check_tick_cost", tick_cap=60000)
    def check_tick_cost(t):
        s = bind(t)
        MAX_MS = 50.0   # RIMMANDRAKE_SPREAD_SHADE_GRID_RECOMPUTE_OVER_ITS_INTERVAL freeze bar (maxMs < 50)
        with t.component("start_mountain_camp"):
            assert_small_list(s)
            stage_massif_and_ridge(s, E_MID)
        for tag, all_off in (("all_on", False), ("all_off", True)):
            with t.component("tick_cost_%s" % tag):
                if all_off:
                    set_rows(t, **{n: False for n in [r[0] for r in ROWS] + QUIET_ROWS})
                # map_comp_timing samples ticks the game runs at the caller's speed: a paused game gives none (visit 1)
                call(s, "rimworld/set_time_speed", speed=1)
                try:
                    r = call(s, "jawa/map_comp_timing", ticks=2100)
                finally:
                    call(s, "rimworld/set_time_speed", speed=0)
                if all_off:
                    set_rows(t, **{n: True for n in [r[0] for r in ROWS] + QUIET_ROWS})
                comps = r.get("components") or r.get("rows") or []
                hit = next((c for c in comps if "RM_MapComponent_ShadeGrid" in str(c.get("type") or c.get("name") or "")), None)
                need(hit is not None, "%s: RM_MapComponent_ShadeGrid missing from map_comp_timing: %s" % (tag, json.dumps(r)[:200]))
                mx = num(hit.get("maxMs"))
                need(mx is not None, "%s: maxMs unreadable: %s" % (tag, hit))
                t._record("%s RM_MapComponent_ShadeGrid maxMs %.2f (limit %.1f)" % (tag, mx, MAX_MS), hit)
                if mx >= MAX_MS:
                    fail("%s: RM_MapComponent_ShadeGrid maxMs %.2f >= %.1f ms" % (tag, mx, MAX_MS))

    # ---- scene_low_sun_flood (sc_low_sun_flood, exploration) ----

    @suite.chain("scene_low_sun_flood", tick_cap=30000)
    def scene_low_sun_flood(t):
        s = bind(t)
        with t.component("measure_terminator_flood_share"):
            assert_small_list(s)
            mi = map_at(s, E_GENTLE, "Desert", hilliness="Mountainous")
            looked(A.hold_sky_clear, s, "flood")
            e, _ = assert_fixed_sun(s, E_GENTLE)
            size = (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE)
            pts = [(x, z) for x in range(10, size[0] - 10, 8) for z in range(10, size[1] - 10, 8)]
            _, rows = sun(s, pts[:200])
            need(rows, "shadegrid_read returned no cells")
            open_g = [r for r in rows.values() if r.get("cause") not in ("roof", "indoors")]
            need(open_g, "no unroofed cells sampled")
            in_band = sum(1 for r in open_g if "mountain" in str(r.get("cause") or "").lower())
            t._record("E %.1f: %d of %d open cells (%.1f %%) in mountain band" % (e, in_band, len(open_g), 100.0 * in_band / len(open_g)),
                      {"E": e, "in_band": in_band, "open": len(open_g)})

    # ---- the three checks that ran as their own scripts until the quiet range (live_direct_sun_angle.py still_sun_row
    # and air_heat_row, live_tree_crowns.py): the same reads, as chains, so the range runs them like every other scene
    # (RIMMANDRAKE_PORT_DIRECTSUN_SCENES_ONTO_QUIET_RANGE). Each makes its own map, as the scripts' --fresh-map did.

    def _row(t, row, what):
        """A script row {"verdict", "fails", "why"} as this component's verdict. A reply the row could not parse (a
        ValueError, TypeError or KeyError in its arithmetic) reaches here as an exception, not a row: see _rowed."""
        t._record("%s: %s" % (what, json.dumps(row, default=str)[:300]), row)
        v = str(row.get("verdict") or "")
        if v == "FAIL":
            fail("%s: %s" % (what, "; ".join(row.get("fails") or []) or row))
        need(v == "PASS", "%s read %s: %s" % (what, v or "no verdict", row.get("why") or row))

    def _rowed(fn, *a):
        """Runs a script row; a reply it could not parse is the instrument's fault, so UNMEASURED, never the mod's FAIL."""
        try:
            return looked(fn, *a)
        except (ValueError, TypeError, KeyError) as e:
            unmeasured("%s could not read a reply: %s: %s" % (fn.__name__, type(e).__name__, e))

    @suite.chain("scene_sun_stands_still", tick_cap=80000)
    def scene_sun_stands_still(t):
        s = bind(t)
        with t.component("start_small_list_and_fixed_sun"):
            t._record("running packages", assert_small_list(s))
            map_at(s, E_MID, "Desert")
            looked(A.hold_sky_clear, s, "still sun")
            assert_fixed_sun(s, E_MID)
        with t.component("elevation_still_across_a_day"):
            _row(t, _rowed(A.still_sun_row, s), "the sun's elevation over 60000 ticks")

    @suite.chain("scene_air_heat_not_cooled", tick_cap=30000)
    def scene_air_heat_not_cooled(t):
        s = bind(t)
        with t.component("start_small_list_and_forge"):
            t._record("running packages", assert_small_list(s))
            mi = map_at(s, E_MID, "RM_TheForge")
            looked(A.hold_sky_clear, s, "RM_TheForge")
            assert_fixed_sun(s)
            open_c = looked(A.find_site, s, (mi.get("sizeX") or MAP_SIZE, mi.get("sizeZ") or MAP_SIZE))
        with t.component("air_heat_off_leaves_sun_offset"):
            _row(t, _rowed(A.air_heat_row, s, tuple(open_c)), "the Forge's air heat on and off")

    @suite.chain("scene_crown_disc_and_felling", tick_cap=20000)
    def scene_crown_disc_and_felling(t):
        import live_tree_crowns as C
        s = bind(t)
        with t.component("start_small_list_and_open_forest"):
            t._record("running packages", assert_small_list(s))
            mi = map_at(s, E_MID, "TemperateForest")
            looked(A.hold_sky_clear, s, "crowns")
            assert_fixed_sun(s)
            # a deciduous crown casts a fraction of its shade while leafless (RM_SunHeatMath.CrownOpacity): read in the
            # quarter whose air leaves the tree its leaves (DirectSun rehearsal 11, ArchBig 2026-12-14: canopy 0.3)
            at_local_day(s, need_temp=LEAF_TEMP)
            size = min(int(mi.get("sizeX") or MAP_SIZE), int(mi.get("sizeZ") or MAP_SIZE))
        with t.component("crown_disc_moves_down_sun_and_goes_when_felled"):
            cells = ";".join("%d,%d" % (x, z) for x in range(35, size - 30, 25) for z in range(35, size - 30, 25))
            said = []
            out = C.crowns(s, cells, keep_tree=CROWNS_KEEP_TREE, say=lambda *a, **k: said.append(" ".join(map(str, a))))
            t._record("crowns: %s" % said[-3:], said)
            if out.get("verdict") == "FAIL":      # what the tree and the sun read, beside the failed cells
                out = dict(out, fails=list(out.get("fails") or [])[:4] + [
                    "read: " + " | ".join(l for l in said if not l.startswith("clear"))[:700]])
            _row(t, out, "a grown pine's crown disc")
else:
    suite = None


def count_ticks(s):
    """Counts the ticks the scene ran (each jawa/safe_advance's `executed`) on the session: -> the tally dict, read by
    main after each scene for its TICKS line (the walk's telemetry split: ticks advanced beside the wall time)."""
    tally = {"ticks": 0, "advances": 0, "t0": time.time()}
    inner = s.call

    def counted(tool, *a, **kw):
        r = inner(tool, *a, **kw)
        if tool == "jawa/safe_advance" and isinstance(r, dict):
            try:
                tally["ticks"] += int(r.get("executed") or 0)
                tally["advances"] += 1
            except (TypeError, ValueError):
                pass
        return r
    s.call = counted
    return tally


LOOK = {"dir": None, "cells": {}, "done": False, "ppc": 28, "max_side": 56}   # 56 cells at 28 px a cell: 1568 px


def look_cells(fn):
    """Wraps the shade read so a look knows the scene's cast: every cell the scene read, with the row it read."""
    def read(s, cells, *a, **kw):
        out = fn(s, cells, *a, **kw)
        rows = out[1] if isinstance(out, tuple) and len(out) > 1 and isinstance(out[1], dict) else {}
        for c, row in rows.items():
            LOOK["cells"][tuple(c)] = row
        return out
    return read


PLACING = re.compile(r"(?:build|spawn|place|plant|terrain|roof|thing_read|shadegrid|walk)", re.I)   # not glow_at: its 0,0 is a sky probe


def look_placed(kw):
    """-> the cells a bridge call names (x and z; cells 'x,z;...'; ops 'Def:x,z;...'; rect 'x,z,w,h' corners)."""
    out = []
    if isinstance(kw.get("x"), int) and isinstance(kw.get("z"), int):
        out.append((kw["x"], kw["z"]))
    toks = []
    for key in ("cells", "ops", "cell", "at", "rect"):
        v = kw.get(key)
        if isinstance(v, str):
            toks += [t.split(":")[-1].strip() for t in v.split(";")]
    for t in toks:
        n = t.split(",")
        if not all(re.fullmatch(r"\d{1,3}", v) for v in n):
            continue
        n = [int(v) for v in n]
        if len(n) == 2:
            out.append((n[0], n[1]))
        elif len(n) == 4 and n[2] <= 12 and n[3] <= 12:    # a small rect; a cleared field or the whole map is no cast
            out += [(n[0], n[1]), (n[0] + n[2] - 1, n[1] + n[3] - 1)]
    return out


def look_rect(cells, map_size=None, side=None):
    """-> [x, z, w, h] around the cells read (2 cells of margin), at most `side` cells a side about their middle, inside
    the map; None when no cell was read."""
    side = side or LOOK["max_side"]
    if not cells:
        return None
    xs, zs = [c[0] for c in cells], [c[1] for c in cells]
    x0, x1, z0, z1 = min(xs) - 2, max(xs) + 2, min(zs) - 2, max(zs) + 2
    cx, cz = (x0 + x1) // 2, (z0 + z1) // 2
    w, h = min(side, x1 - x0 + 1), min(side, z1 - z0 + 1)
    x, z = max(0, cx - w // 2), max(0, cz - h // 2)
    if map_size:
        x, z = min(x, map_size[0] - w), min(z, map_size[1] - h)
    return [x, z, w, h]


def look_capture(s, t, scene, component):
    """DIRECTSUN_LOOK=<folder>: the scene as staged, captured at play zoom (LOOK ppc) over the cells its claim read, with
    the rows the test read beside it (<scene>.json), for a judge to compare what is drawn with what the test reads.
    A look that cannot be taken prints COULD NOT LOOK and never changes the scene's verdict."""
    try:
        mi = call(s, "jawa/map_info")
        size = (mi.get("sizeX"), mi.get("sizeZ")) if mi.get("sizeX") else None
        cast = set(LOOK["cells"]) | set(LOOK.get("placed") or ())
        if size:
            cast = {c for c in cast if 0 <= c[0] < size[0] and 0 <= c[1] < size[1]}
        rect = look_rect(list(cast), size)
        if rect is None:
            print("LOOK %s: COULD NOT LOOK: the scene read no shade cell and placed nothing" % scene, flush=True)
            return
        if os.path.join(UTILS, "modcheck") not in sys.path:
            sys.path.insert(0, os.path.join(UTILS, "modcheck"))
        import play_zoom
        cal = LOOK.setdefault("cal", play_zoom.Calibration())
        ppc = LOOK["ppc"]
        try:
            shot = play_zoom.shoot(s, cal, tuple(rect), 0, ppc, "ds_look_" + scene, fail)
        except Exception as e:  # noqa: BLE001  a band that did not fit the viewport: once more at a smaller zoom
            print("LOOK %s: at %d px a cell: %s; again at %d" % (scene, LOOK["ppc"], str(e)[:160], LOOK["ppc"] - 6), flush=True)
            ppc = LOOK["ppc"] - 6
            shot = play_zoom.shoot(s, play_zoom.Calibration(), tuple(rect), 0, ppc, "ds_look_" + scene, fail)
        shot = play_zoom.local_path(shot)
        os.makedirs(LOOK["dir"], exist_ok=True)
        png = os.path.join(LOOK["dir"], scene + ".png")
        shutil.copyfile(shot, png)
        rows = {"%d,%d" % c: r for c, r in LOOK["cells"].items() if rect[0] <= c[0] < rect[0] + rect[2]
                and rect[1] <= c[1] < rect[1] + rect[3]}
        side = {"scene": scene, "after": component, "rect": rect, "ppc": ppc, "map": mi,
                "records": [str(e.get("call"))[:300] for c in t.components for e in c.evidence][-12:], "rows_read": rows,
                "placed_by": {k: sorted(v)[:40] for k, v in (LOOK.get("by") or {}).items()}}
        with open(os.path.join(LOOK["dir"], scene + ".json"), "w") as fh:
            json.dump(side, fh, indent=1, default=str)
        print("LOOK %s: %s (rect %s, %d rows read in frame)" % (scene, png, rect, len(rows)), flush=True)
    except Exception as e:  # noqa: BLE001  a look never decides the scene
        print("LOOK %s: COULD NOT LOOK: %s" % (scene, str(e)[:200]), flush=True)


class _LookComponent(object):
    """t.component with a look after the scene's first claim component (not start_, not foil_) that passes."""
    def __init__(self, inner, s, t, scene, name):
        self.inner, self.s, self.t, self.scene, self.name = inner, s, t, scene, name

    def __enter__(self):
        return self.inner.__enter__()

    def __exit__(self, *exc):
        out = self.inner.__exit__(*exc)
        if exc[0] is None and not LOOK["done"] and not self.name.startswith(("start_", "foil_")):
            LOOK["done"] = True
            look_capture(self.s, self.t, self.scene, self.name)
        return out


def look_on(s, t, scene):
    """Arms the look for one scene run: the shade reads and the cells the scene builds on or reads things at are kept,
    and t.component captures after the first claim."""
    LOOK.update(cells={}, placed=set(), by={}, done=False)
    if not getattr(s.call, "_look", False):
        inner = s.call

        def placing(tool, **kw):
            if PLACING.search(tool):
                got = look_placed(kw)
                LOOK["placed"].update(got)
                if got:
                    LOOK.setdefault("by", {}).setdefault(tool, set()).update(got)
            return inner(tool, **kw)
        placing._look = True
        s.call = placing
    plain = t.component

    def component(name, *a, **kw):
        return _LookComponent(plain(name, *a, **kw), s, t, scene, name)
    t.component = component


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
        tally = count_ticks(s)
        LOOK["dir"] = os.environ.get("DIRECTSUN_LOOK") or None
        if LOOK["dir"] and not getattr(A.shade, "_look", False):
            A.shade = look_cells(A.shade)
            A.shade._look = True
        STANDING["on"] = os.environ.get("DIRECTSUN_FRESH_MAPS") != "1"   # 1: the old fresh random map, for a comparison
        if STANDING["on"]:
            try:
                hold_calm(s)
            except Exception as e:  # noqa: BLE001  the judge's ExpectationFailed: no scene runs on a game not calm
                if not _is_expectation(e):
                    raise
                print("UNMEASURED calm: %s" % e, flush=True)
                return 2
        for n in names:
            STANDING.update(scene=None, n=0)
            try:
                drop_maps(s)    # each scene starts with only the quicktest home map
            except Exception as e:  # noqa: BLE001  the judge's own ExpectationFailed, whichever module made it
                if not _is_expectation(e):
                    raise
                print("UNMEASURED %s/start: the earlier test maps could not be dropped: %s" % (n, e), flush=True)
                rc = 2
                continue
            t = TestContext(s)
            if LOOK["dir"]:
                look_on(s, t, n)
            base = log_base(s) if hasattr(A, "log_seq") else None
            tally.update(ticks=0, advances=0, t0=time.time())
            chains[n](t)
            print("TICKS %s: %d ticks in %d clock advances, %.0f s wall" % (n, tally["ticks"], tally["advances"],
                                                                            time.time() - tally["t0"]), flush=True)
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
            # the site's reading after the scene: a hostile on any map makes a non-pass the site's to explain first
            c = call(s, "jawa/site_census")
            hostile = ["%s@%s" % (h.get("def"), m.get("id")) for m in c.get("maps") or [] for h in m.get("hostiles") or []]
            print("QUIET %s: %d hostile on %d maps %s" % (n, len(hostile), len(c.get("maps") or []), hostile[:6]), flush=True)
        if STANDING["on"]:
            call(s, "jawa/quiet_site", action="release")
    return 1 if failed else rc


if __name__ == "__main__":
    sys.exit(main())
