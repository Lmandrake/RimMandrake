#!/usr/bin/env python3
"""stage_map.py - make the stage of a test game: the green room and one stage map, kept as a fixture save
(RIMMANDRAKE_BUILD_STAGE_MAP_CAST_ONLY_NO_BYSTANDERS; 05_build_design.md §Decision 7: the station fence).

    python3 src/RimMandrake/Utils/stage_map.py make <game> --kind settlement|pocket [--size 100] [--save NAME]
    python3 src/RimMandrake/Utils/stage_map.py census <game>
    python3 src/RimMandrake/Utils/stage_map.py register <game> --save NAME     (a colony map: the walk save is its own stage)

The green room is the map that the game holds when `make` starts (a quicktest colony when the game stands at the menu): it
keeps the free colonists that the engine needs. `make` adds the stage map, empties it (every pawn vanished, every destroyable
thing and roof cleared, one terrain of fertility 0 over every cell, fog lifted), makes it the current map, saves the game as
the fixture save and writes the stage file (scene_world.py stage_made) that gives `s.stage(station=dict(...))` its
allocator. Kinds: `settlement` an ordinary player settlement map on a flat world tile, with edges, a home status and
incident targets; `pocket` a pocket map from the game's own debug action "Generate Pocket Map" (no edge, no home, no
incident, a fixed outdoor temperature). `register` writes a `colony` stage file for a save that is already a colony.

Plants: the terrain has fertility 0, so the wild plant spawner finds no cell (WildPlantSpawner reads fertility). Wild
animals: the calm of a scene holds the wild spawner (jawa/quiet_site calm), and `census` names any pawn on the stage.
WSL runs the outer part (the driver lock: game_lock.py run); python.exe runs the part that talks to the game.
Exit 0 = done, 1 = the game refused a step (named), 2 = could not look (no bridge, no map, the lock is held)."""
import argparse
import json
import os
import shlex
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
TERRAIN = "Granite_Rough"     # natural, fertility 0, takes heavy builds (RimSage: TerrainDef Granite_Rough)
POCKET_GENS = ("MetalHell", "Undercave", "Labyrinth")   # the first that the debug action lists is used
ITEM = "RIMMANDRAKE_BUILD_STAGE_MAP_CAST_ONLY_NO_BYSTANDERS"
MEAL_STACKS = 3               # stacks of 10 survival meals per colonist: about 15 days of food for a scene session


class Stop(Exception):
    def __init__(self, code, why):
        super().__init__(why)
        self.code, self.why = code, why


# ------------------------------------------------------------------ the outer part (WSL): the lock, then python.exe
def outer(argv):
    a = argv[:]
    if len(a) < 2 or a[0] not in ("make", "census", "register"):
        print(__doc__)
        return 2
    game = a[1]
    # --despite-hold WHY goes to the driver lock (game_lock.py run), not to the inner part: a make for a walk that the
    # user holds the game for was refused with no way past (seen 2026-12-11, Ignition's walk save rebuild on ArchBig).
    lock_extra = []
    if "--despite-hold" in a:
        i = a.index("--despite-hold")
        if i + 1 >= len(a):
            print("stage_map: --despite-hold needs its reason")
            return 2
        lock_extra = a[i:i + 2]
        del a[i:i + 2]
    # A wsl.exe child of a Windows python gets each name in WSLENV that the parent did not set as "" (measured 2026-11-24):
    # RIMFLOW_DRIVER_LOCK="" then reads as "no lock path", and ArchBig's make could not take its lock. Drop such empty names.
    for k in [w.split("/")[0] for w in os.environ.get("WSLENV", "").split(":") if w]:
        if os.environ.get(k) == "":
            del os.environ[k]
    # budget: danger=a hung game_instance.py holds the make; evidence=none seen, a hang guard; longest=1s (one measured run, 2026-11-24)
    env = subprocess.run([sys.executable, os.path.join(HERE, "game_instance.py"), "env", game], capture_output=True, text=True, timeout=60)
    if env.returncode != 0:
        print("stage_map: no game %r: %s" % (game, env.stderr.strip() or env.stdout.strip()))
        return 2
    e = dict(os.environ)
    for ln in env.stdout.splitlines():
        if ln.startswith("export ") and "=" in ln:
            toks = shlex.split(ln)
            if len(toks) == 2 and toks[0] == "export" and "=" in toks[1]:
                k, v = toks[1].split("=", 1)
                e[k] = v
    e["PYTHONIOENCODING"] = "utf-8"
    e["WSLENV"] = e.get("WSLENV", "") + ":PYTHONIOENCODING"
    # budget: danger=a hung wslpath holds the make; evidence=none seen, a hang guard; longest=1s (one measured run, 2026-11-24)
    win = lambda p: subprocess.run(["wslpath", "-w", p], capture_output=True, text=True, timeout=60).stdout.strip()  # noqa: E731
    cmd = [sys.executable, os.path.join(REPO, "src", "RimMandrake", "rimflow", "game_lock.py"), "run", game,
           "--for", "%s: stage_map %s" % (ITEM, " ".join(a))] + lock_extra + ["--", "python.exe", win(os.path.abspath(__file__)), "--inner"] + a
    try:
        # budget: danger=a make whose game never answers holds the driver lock; evidence=none seen, a hang guard; longest=53s (prove_stage_map.py make pocket, 2026-11-24)
        return subprocess.run(cmd, env=e, stdin=subprocess.DEVNULL, timeout=1800).returncode
    except subprocess.TimeoutExpired:
        print("stage_map: COULD NOT FINISH: the make passed its 1800 s hang guard; the game is in an unknown state")
        return 2


# ------------------------------------------------------------------ the inner part (python.exe): the game
def connect():
    sys.path.insert(0, HERE)
    import rimbridge_client as rb
    h, p, tok = rb.resolve_endpoint()
    # budget: danger=a bridge call that never answers holds the make and its game; evidence=none seen, a hang guard; longest=8s (a save load, bridge split of prove_stage_map.py, 2026-11-24)
    c = rb.RimBridge(host=h, port=p, token=tok)
    c.connect()
    return c


def call(c, tool, **args):
    r = c.call(tool, args, check=False)
    return r if isinstance(r, dict) else {"success": False, "raw": str(r)}


def must(r, what):
    if r.get("success") is False or r.get("error"):
        raise Stop(1, "%s: %s" % (what, str(r.get("message") or r.get("error") or r)))
    return r


def maps(c):
    """-> [{mapId, tile, biome}] of the loaded maps (set_current_map lists them on a refusal)."""
    r = call(c, "jawa/set_current_map", mapId=-987654)
    ms = r.get("loadedMaps") or (r.get("details") or {}).get("loadedMaps")
    if not isinstance(ms, list):
        raise Stop(2, "the loaded maps could not be read: %s" % str(r))
    return ms


def current(c):
    mi = call(c, "jawa/map_info")
    if mi.get("success") is not True:
        raise Stop(2, "no current map: %s" % str(mi))
    return mi


def pawns_on(c, rect=None):
    r = call(c, "jawa/list_pawns", **({"rect": rect} if rect else {}))
    if r.get("success") is False or not isinstance(r.get("pawns"), list):
        raise Stop(2, "the pawns of the map could not be read: %s" % str(r))
    return r["pawns"]


# jawa/clear_area destroys only def.destroyable things; a steam geyser stays under the stage, a plant staged on its cell is
# lost on reload and the scene reads UNKNOWN_THING (Ignition dn_steady_front, SteamGeyser49171, 2026-12-14).
UNDESTROYABLES = ("JawaBench.BridgeTools.JawaBenchStageUndestroyables", "DespawnUndestroyables")
OLD_COMPANION = ("Type not found", "No public static")


def despawn_undestroyables(c, say):
    """-> the count despawned, or None when the game's companion predates the helper (said: the old stage is kept)."""
    r = call(c, "jawa/static_call", type=UNDESTROYABLES[0], method=UNDESTROYABLES[1], args="current")
    why = str(r.get("message") or r.get("error") or "")
    if r.get("success") is False and why.startswith(OLD_COMPANION):
        say("undestroyables KEPT (steam geysers stay under the stage): this game's JawaBench companion predates %s.%s; "
            "deploy it (bridgetools/build.py --apply) and relaunch" % UNDESTROYABLES)
        return None
    must(r, "despawn undestroyables")
    try:
        return int(r.get("result"))
    except (TypeError, ValueError):
        raise Stop(1, "despawn undestroyables returned %r, not a count" % (r.get("result"),))


def clear_conditions(c, label, say=None):
    """End active game conditions affecting the current map and advance 2 ticks so GameConditionManagerTick expires
    them, then re-pause. jawa/game_condition(action=end) only sets Duration = TicksPassed, which never expires while
    the game is paused (measured 2026-12-16, ArchSmall: map 0 kept Odyssey's WindyGameCondition at tick 1 through
    save and site_census because dry_sky ran 0 ticks on a Clear stage map). Costs zero ticks when none are active."""
    w = call(c, "jawa/weather_get")
    conds = (w.get("conditions") or []) if isinstance(w, dict) else []
    ended = []
    for cond in conds:
        if not isinstance(cond, dict) or cond.get("affectsThisMap") is False:
            continue
        cdef = cond.get("def")
        if not cdef:
            continue
        kw = {"action": "end", "condition": cdef}
        if cond.get("scope") == "world":
            kw["worldWide"] = True
        r = call(c, "jawa/game_condition", **kw)
        if r.get("success") is not False:
            ended.append(cdef)
    if ended:
        _run(c, 2)
        must(call(c, "rimworld/pause_game", pause=True), "pause after ending conditions on %s" % label)
        if say:
            say("%s conditions ended: %s (2 ticks run to expire)" % (label, ", ".join(ended)))
    return ended


def empty_map(c, sx, sz, say):
    """Vanish every pawn (including fogged, dormant, held-in-casket and lord-only hostiles), clear every destroyable
    thing, threat structure and roof, lay one terrain, lift the fog. -> the census after."""
    t0 = time.time()
    # Sweep hidden hostiles, sleeping lords and fogged/dormant threat structures BEFORE clear_area/unfogAll so casket
    # sleepers vanish cleanly instead of ejecting when caskets are destroyed.
    must(call(c, "jawa/kill_hostiles", hiddenOnly=True, destroyCorpses=True), "vanish hidden hostiles on stage")
    gone = 0
    for p in pawns_on(c):
        if isinstance(p, dict) and p.get("id"):
            must(call(c, "jawa/pawn_force_incapacitate", pawn=p["id"], action="vanish"), "vanish %s" % p["id"])
            gone += 1
    # A 464-square range clear exceeded the bridge's 60-second main-thread await.
    # Use the already measured 100-square stage operation, covering each cell once.
    destroyed, rows, terrain_ok = 0, 0, True
    for z in range(0, sz, 100):
        for x in range(0, sx, 100):
            rect = '%d,%d,%d,%d' % (x, z, min(100, sx-x), min(100, sz-z))
            cl = must(call(c, 'jawa/clear_area', rect=rect, dryRun=False), 'clear_area '+rect)
            te = must(call(c, 'jawa/set_terrain_batch', ops=TERRAIN+':'+rect, clearOverlays=True), 'set_terrain_batch '+rect)
            must(call(c, 'jawa/set_weather_buildup', kind='snow', mode='set', rect=rect, depth=0.0, readBack=0),
                 'clear snow ' + rect)
            sa = call(c, 'jawa/set_weather_buildup', kind='sand', mode='set', rect=rect, depth=0.0, readBack=0)
            if sa.get('success') is False and 'odyssey' not in str(sa.get('message') or sa.get('error') or '').lower():
                must(sa, 'clear sand ' + rect)
            destroyed += cl.get('destroyedCount', 0)
            rows += (te.get('readBack') or {}).get('rows', 0)
            terrain_ok = terrain_ok and (te.get('readBack') or {}).get('ok') is True
    kept = despawn_undestroyables(c, say)
    must(call(c, "jawa/set_fog", action="unfogAll"), "set_fog unfogAll")
    must(call(c, "jawa/kill_hostiles", hiddenOnly=True, destroyCorpses=True), "vanish hidden hostiles after unfog on stage")
    must(call(c, "jawa/kill_hostiles", hiddenOnly=False, destroyCorpses=True), "kill awake hostiles after unfog on stage")
    must(call(c, "jawa/quiet_site", action="apply", clearThreats=True, proximityLetters=True), "clear threat structures on stage")
    clear_conditions(c, "stage", say)
    left = pawns_on(c)
    say("emptied: %d pawn(s) vanished, %s thing(s) cleared, %s undestroyable(s) despawned, terrain %s on %s cell(s) (read-back ok=%s), fog lifted, %d pawn(s) left, %.1f s"
        % (gone, destroyed, "no" if kept is None else kept, TERRAIN, rows, terrain_ok, len(left), time.time() - t0))
    return left


def _clear_band(c, bx, bz, bw, bh):
    """Clear destroyable things and paint bare stone over (bx, bz, bw, bh) in <=100x100 disjoint chunks."""
    destroyed = 0
    for z in range(bz, bz + bh, 100):
        for x in range(bx, bx + bw, 100):
            rect = '%d,%d,%d,%d' % (x, z, min(100, bx + bw - x), min(100, bz + bh - z))
            cl = must(call(c, 'jawa/clear_area', rect=rect, dryRun=False), 'clear_area ' + rect)
            must(call(c, 'jawa/set_terrain_batch', ops=TERRAIN + ':' + rect, clearOverlays=True), 'set_terrain_batch ' + rect)
            destroyed += cl.get('destroyedCount', 0)
    return destroyed


def provision(c, say):
    """Feed and quiet the green room: vanish hidden and awake hostiles/lords/non-colonists, clear Ancient Dangers,
    threat structures and clutter outside the colonists' box, lift fog, end standing map-0 conditions, and place
    survival meals beside each colonist with food full. A quicktest map holds wild predators, insect caves, an Ancient
    Danger (held casket sleepers and fogged fleshbeasts via lord) whose proximity letter auto-pauses the game and
    triggers site_watch SITE breaches while a test or walk runs on map 1 (measured 2026-12-11 on ArchSmall, tick 39367;
    Ignition walk_look_arrival_1, 2026-12-16: 17 map-0 breaches)."""
    r = call(c, "jawa/pawn_census", faction="player")
    col = [p for p in r.get("pawns") or [] if p.get("isColonist")]
    if not col:
        raise Stop(2, "the green room's colonists could not be read: %s" % str(r))
    col_ids = {p.get("id") for p in col if p.get("id")}
    mi = current(c)
    mid = mi.get("mapId")
    kh_args = {"mapId": mid} if mid is not None else {}
    # Sweep casket sleepers, fogged fleshbeasts via lord, and fogged/dormant threat structures BEFORE clear_area/unfogAll.
    must(call(c, "jawa/kill_hostiles", hiddenOnly=True, destroyCorpses=True, **kh_args),
         "vanish hidden hostiles on green room")
    gone = 0
    for p in pawns_on(c):
        if isinstance(p, dict) and p.get("id") and p["id"] not in col_ids:
            must(call(c, "jawa/pawn_force_incapacitate", pawn=p["id"], action="vanish"), "vanish green-room %s" % p["id"])
            gone += 1
    sx, sz = int(mi["sizeX"]), int(mi["sizeZ"])
    kx0 = max(0, min(int(p["x"]) for p in col) - 2)
    kz0 = max(0, min(int(p["z"]) for p in col) - 2)
    kx1 = min(sx, max(int(p["x"]) for p in col) + MEAL_STACKS + 2)
    kz1 = min(sz, max(int(p["z"]) for p in col) + 3)
    destroyed = 0
    for bx, bz, bw, bh in ((0, 0, kx0, sz), (kx1, 0, sx - kx1, sz),
                           (kx0, 0, kx1 - kx0, kz0), (kx0, kz1, kx1 - kx0, sz - kz1)):
        if bw > 0 and bh > 0:
            destroyed += _clear_band(c, bx, bz, bw, bh)
    must(call(c, "jawa/set_fog", action="unfogAll"), "green room unfogAll")
    must(call(c, "jawa/kill_hostiles", hiddenOnly=True, destroyCorpses=True, **kh_args),
         "vanish hidden hostiles after unfog on green room")
    must(call(c, "jawa/kill_hostiles", hiddenOnly=False, destroyCorpses=True, **kh_args),
         "kill awake hostiles after unfog on green room")
    must(call(c, "jawa/quiet_site", action="apply", clearThreats=True, proximityLetters=True),
         "clear threat structures on green room")
    meals = 0
    for p in col:
        for dx in range(MEAL_STACKS):
            s = call(c, "rimworld/spawn_thing", defName="MealSurvivalPack", x=int(p["x"]) + dx, z=int(p["z"]) + 1, stackCount=10)
            meals += 10 if s.get("success") is not False else 0
        must(call(c, "jawa/pawn_need", pawn=p["id"], action="need", need="Food", level=1.0), "food need of %s" % p["id"])
    clear_conditions(c, "green room", say)
    say("green room quieted & fed: %d non-colonist(s) vanished, %d thing(s) cleared, %d meal(s) beside %d colonist(s), food need full"
        % (gone, destroyed, meals, len(col)))


def _pick_near(c, near, taken):
    """-> a flat, settleable tile within 2000 tile ids of `near` that is not in `taken`, or None."""
    spans = [(max(0, hi - 59), hi) for hi in range(near - 1, max(-1, near - 2001), -60)]
    spans += [(lo, lo + 59) for lo in range(max(0, near + 1), max(0, near) + 2001, 60)]
    for lo, hi in spans:
        r = call(c, "jawa/world_tile_get", range="%d-%d" % (lo, hi), limit=hi - lo + 1)
        flat = [t["tile"] for t in (r.get("tiles") or []) if t.get("hilliness") == "Flat" and t["tile"] not in taken]
        if not flat:
            continue
        s = call(c, "jawa/tile_settleable", tiles=",".join(str(t) for t in flat))
        for row in s.get("tiles") or s.get("rows") or []:
            if row.get("settleable") is True or row.get("ok") is True:
                return int(row.get("tile"))
    return None


# A lightning storm that never ends strikes the stage every few hundred ticks (vanilla GameCondition_Flashstorm: a strike
# each 320-800 ticks; a mod's standing front registers it permanent at map init, so ending it does not outlive a load).
# Each strike leaves fire and filth. Danger: the range's null run reads SITE, and a scene can lose its cast to a strike.
# Evidence: DirectSun rehearsal, ArchSmall, 2026-12-13: the stage on tile 90022, inside the Weather Suite's terminator band
# (RM_WS_TerminatorFront, class GameCondition_Flashstorm), took nine Filth_Ash in a 250-tick null run and a new block of
# ash about every 300 ticks after it. The class is read from the live def, so no mod's def name stands here.
STORM_CLASSES = ("RimWorld.GameCondition_Flashstorm",)
# How many tiles the make tries before it stops. Danger: a world where every flat tile stands under such a storm would
# generate maps without end. Evidence: the terminator band covers 45 % of this planet (63-117 degrees of arc from the
# substellar point), so eight tiles spread over the world all fail about once in 550 makes.
STORM_TRIES = 8


def standing_storms(c):
    """-> the defs of the current map's game conditions whose class is one of STORM_CLASSES. Conditions or a class that
    cannot be read stop the make (exit 2): an unread tile is never read as a quiet one."""
    w = call(c, "jawa/weather_get")
    conds = w.get("conditions")
    if w.get("success") is not True or not isinstance(conds, list):
        raise Stop(2, "the stage map's game conditions could not be read: %s" % str(w))
    defs = sorted({str(x.get("def")) for x in conds if isinstance(x, dict) and x.get("def") and x.get("affectsThisMap") is not False})
    if not defs:
        return []
    r = call(c, "jawa/read_paths", reads=json.dumps([{"of": "def:GameConditionDef/" + d, "path": "conditionClass"} for d in defs]))
    vals = r.get("values")
    if not isinstance(vals, list) or len(vals) != len(defs) or any(not isinstance(v, dict) or v.get("state") != "ok" for v in vals):
        raise Stop(2, "the class of the stage map's game conditions %s could not be read: %s" % (defs, str(r)))
    return [d for d, v in zip(defs, vals) if str(v.get("v")) in STORM_CLASSES]


def drop_map_on(c, tile, home):
    """Drops the map on `tile` by its place in the game's map list (read in the same act), never the green room's."""
    if tile == home:
        raise Stop(1, "the green room's tile %d is never dropped" % home)
    r = call(c, "jawa/read_paths", reads=json.dumps([{"of": "game", "path": "maps.Count"}]))
    v = (r.get("values") or [{}])[0]
    if v.get("state") != "ok":
        raise Stop(2, "the game's maps could not be counted: %s" % str(r))
    n = int(float(v.get("v")))
    r = call(c, "jawa/read_paths", reads=json.dumps([{"of": "game", "path": "maps[%d].info.parent.tile.tileId" % i} for i in range(n)]))
    vals = r.get("values") or []
    if len(vals) != n or any(x.get("state") != "ok" for x in vals):
        raise Stop(2, "the tiles of the game's maps could not be read: %s" % str(r))
    at = [i for i, x in enumerate(vals) if int(float(x.get("v"))) == tile]
    if len(at) != 1:
        raise Stop(1, "%d map(s) stand on tile %d: none is dropped" % (len(at), tile))
    must(call(c, "jawa/map_drop", mapIndex=at[0], notifyPlayer=False), "map_drop of tile %d" % tile)
    if any(m.get("tile") == tile for m in maps(c)):
        raise Stop(1, "the map on tile %d is still loaded after the drop" % tile)


# The end of a rain or a snow starts things: a mod answers it once (ExplosiveGrowth scatters RM_Filth_RainPuddle when the
# rain stops). The range forces Clear at the start of its null run, so on a stage saved under rain that answer falls
# inside the null window. Danger: the null run reads SITE on the range's own act. Evidence: DirectSun rehearsal,
# ArchSmall, 2026-12-13, tile 24694 (RM_TheRot): 'new thing: RM_Filth_RainPuddle' x17, 250 ticks after the forced Clear.
DRY_STEP = 250       # ticks between two reads of the sky; the null run's own interval
DRY_STEPS = 40       # a forced Clear read dry within one step (measured above); 40 steps guard a sky that never dries
DRY_MARGIN = 500     # the clock runs this long under the dry sky, so the answer to the end of the rain is on the map


def _sky(c):
    w = call(c, "jawa/weather_get")
    cur = w.get("weather")
    if w.get("success") is not True or not isinstance(cur, dict):
        raise Stop(2, "the stage map's weather could not be read: %s" % str(w))
    wet = float(cur.get("rainRate") or 0.0) > 0.0 or float(cur.get("snowRate") or 0.0) > 0.0
    return cur.get("current"), cur.get("last"), wet


def _run(c, ticks):
    """Runs exactly `ticks` ticks of the game clock, or stops the make."""
    left = int(ticks)
    for _ in range(20):          # a stop splits an advance into parts; 20 parts guard a clock that will not run
        if left <= 0:
            return
        r = must(call(c, "jawa/safe_advance", action="start", ticks=left, stopOn="modal_stuck,colony_loss",
                      budgetTicks=max(left, 30000)), "safe_advance")
        done = int(r.get("executed") or 0)
        if done <= 0:
            raise Stop(1, "the clock did not run under the stage: %s" % str(r))
        left -= done
    raise Stop(1, "the clock still owes %d tick(s) after 20 parts" % left)


def dry_sky(c, say):
    """Leaves the current map under a clear sky that has stood dry for DRY_MARGIN ticks, with no weather lock on it.
    A sky that is already clear and dry costs no tick."""
    cur, last, wet = _sky(c)
    if cur == "Clear" and last == "Clear" and not wet:
        return
    must(call(c, "jawa/weather_set", weather="Clear", lockWeather=True), "weather_set Clear")
    try:
        for _ in range(DRY_STEPS):
            _run(c, DRY_STEP)
            now, _, wet = _sky(c)
            if now == "Clear" and not wet:
                break
        else:
            raise Stop(1, "the stage's sky (%s) did not read clear and dry in %d ticks under a forced Clear"
                       % (cur, DRY_STEP * DRY_STEPS))
        _run(c, DRY_MARGIN)
    finally:
        # the lock expires on the tick after the unlock, never while the game is paused (jawa/weather_set's lockCaveat;
        # measured 2026-12-13, ArchSmall: WeatherController still listed after the unlock, gone two ticks later)
        call(c, "jawa/weather_set", unlock=True)
        _run(c, 2)
    w = call(c, "jawa/weather_get")
    if any(isinstance(x, dict) and x.get("def") == "WeatherController" for x in w.get("conditions") or []):
        raise Stop(1, "the weather lock is still on the stage after the unlock: it would be saved into the fixture")
    must(call(c, "rimworld/pause_game", pause=True), "pause")
    say("the stage's sky was %s: forced Clear, dry, and %d ticks run under it before the empty" % (cur, DRY_MARGIN))


def stage_proof():
    """What a settlement stage's record says of its site, one key for each site rule of the make: the storm classes its
    tile was checked against (settle_stage) and the settled clear sky it was emptied under (dry_sky).
    range_live.stage_has_room reuses no empty stage whose record lacks a part of it: a stage saved before a rule
    existed is made again (measured 2026-12-13, ArchSmall: a stage saved under rain was reused and read SITE again)."""
    return {"no_standing_storm": list(STORM_CLASSES), "settled_clear_sky": True}


def settle_stage(c, home, size, say):
    """Generates the settlement stage map and makes it current -> (tile, the generation's reply, the map's row).
    The first tile is beside the green room. A tile whose fresh map stands under a storm that never ends
    (standing_storms) is left: its map is dropped and the next tile is taken far off, because such a front covers a
    region (STORM_TRIES tiles, spread evenly over the world's tile ids)."""
    r = call(c, "jawa/world_tile_get", range="0-0", limit=1)
    count = r.get("tilesCount")
    anchors = [home]
    if isinstance(count, int) and count > 0:
        anchors += [(home + k * (count // STORM_TRIES)) % count for k in range(1, STORM_TRIES)]
    tried, seen = [], []
    for near in anchors:
        tile = _pick_near(c, near, {m.get("tile") for m in maps(c)} | {home} | set(tried))
        if tile is None:
            continue
        g = generate_settlement(c, tile, size, say)
        new = [m for m in maps(c) if m.get("tile") == tile]
        if len(new) != 1:
            raise Stop(1, "after the make, %d map(s) stand on tile %d: %s" % (len(new), tile, maps(c)))
        must(call(c, "jawa/set_current_map", mapId=new[0]["mapId"]), "set_current_map")
        if current(c).get("mapId") != new[0]["mapId"]:   # a switch can reply success and not take (measured 2026-11-24)
            raise Stop(1, "the stage map %s did not become current" % new[0]["mapId"])
        storms = standing_storms(c)
        if not storms:
            return tile, g, new[0]
        tried.append(tile)
        seen += [d for d in storms if d not in seen]
        say("tile %d (%s) stands under %s, a lightning storm that never ends: dropping its map and taking a tile far off"
            % (tile, g.get("biome"), ", ".join(storms)))
        drop_map_on(c, tile, home)
    if not tried:
        raise Stop(1, "no flat settleable tile was found within 2000 tiles of tile %d" % home)
    raise Stop(1, "each of the %d tiles tried (%s) stands under a lightning storm that never ends (%s): no stage was made; "
               "a stage needs a tile without one" % (len(tried), ", ".join(str(x) for x in tried), ", ".join(seen)))


def generate_settlement(c, tile, size, say):
    args = dict(tile=tile, suggestedMapParent='Settlement', sizeX=size, sizeZ=size, faction='Player',
                # budget: danger=a generation that never returns holds the game; evidence=464-square generation took 150 s on Steve1, 2026-12-10; longest=150s
                _rimBridgeTimeoutMs=1800000)
    result = call(c, 'jawa/world_tile_map_generate', **args)
    detail = str(result.get('error') or result.get('message') or '')
    if result.get('success') is False and 'The operation did not finish within' in detail:
        # The main-thread action can finish after its await timed out. A read queued
        # behind that action confirms the tile before the idempotent finalize path.
        present = [m for m in maps(c) if m.get('tile') == tile]
        if len(present) != 1:
            raise Stop(1, 'map generation timed out; no single completed map at tile %s: %s' % (tile, present))
        say('generation caller timed out, but tile %s is now loaded; finalizing that existing map: %s' % (tile, detail))
        result = must(call(c, 'jawa/world_tile_map_generate', **args), 'finalize late world_tile_map_generate')
        if result.get('wasAlreadyGenerated') is not True:
            raise Stop(1, 'late map finalization did not confirm reuse of tile %s' % tile)
    result = must(result, 'world_tile_map_generate')
    if (result.get('mapFinalize') or {}).get('failedSteps'):
        raise Stop(1, 'generated map finalization failed: %s' % result['mapFinalize'])
    actual = result.get('mapSize') or {}
    if (actual.get('x'), actual.get('z')) != (size, size):
        raise Stop(1, 'generated tile map size differs from requested %sx%s: %s' % (size, size, actual))
    return result


def make(c, kind, size, save, say):
    sys.path.insert(0, HERE)
    import scene_stations as ST
    import scene_world
    st = call(c, "rimworld/get_game_info")
    if st.get("success") is False or not isinstance(st.get("state"), dict):
        raise Stop(2, "the game state could not be read: %s" % str(st))
    if st["state"].get("programState") == "Playing" and len(maps(c)) != 1:
        say("the game holds %d maps: leaving it for the main menu (a test game is disposable)" % len(maps(c)))
        must(call(c, "rimworld/go_to_main_menu"), "go_to_main_menu")
        for _ in range(120):            # the menu comes in seconds; 120 polls of 1 s guard a menu that never comes
            st = call(c, "rimworld/get_game_info")
            if st.get("success") is False or not isinstance(st.get("state"), dict):
                raise Stop(2, "the game state could not be read: %s" % str(st))
            if st["state"].get("programState") == "Entry":
                break
            time.sleep(1)
        else:
            raise Stop(1, "the game did not reach the main menu in 120 s: %s" % st["state"])
    if st["state"].get("programState") != "Playing":
        say("the game stands at %s: starting a quicktest for the green room" % (st.get("state") or {}).get("programState"))
        # budget: danger=a quicktest start that never answers holds the make; evidence=none seen, a hang guard; longest=8s (bridge split load, prove_stage_map.py, 2026-11-24)
        must(call(c, "rimworld/start_debug_game_ready", timeoutMs=280000, readiness="mapData", pauseIfNeeded=True), "quicktest")
        for _ in range(600):            # a quicktest is ready in about 90 s; 600 polls of 1 s guard a start that never ends
            s2 = (call(c, "rimworld/get_game_info").get("state") or {})
            if s2.get("programState") == "Playing" and s2.get("automationReady") is not False and not s2.get("longEventPending"):
                break
            time.sleep(1)
        else:
            raise Stop(1, "the quicktest did not reach Playing in 600 s: %s" % s2)
        call(c, "rimworld/pause_game", pause=True)
    green = current(c)
    if len(maps(c)) != 1:
        raise Stop(1, "the game holds %d maps; a stage is made from a game that holds only the green room" % len(maps(c)))
    colonists = [p for p in pawns_on(c) if isinstance(p, dict) and str(p.get("faction")).lower() in ("playercolony", "player", "ofplayer")]
    say("green room: map %s, tile %s, %s, %d colonist(s)" % (green.get("mapId"), green.get("tile"), green.get("mapBiome"), len(colonists)))
    provision(c, say)
    t0 = time.time()
    if kind == "settlement":
        tile, g, row = settle_stage(c, int(green["tile"]), size, say)
        new = [row]
        what = "settlement map on tile %d (%s)" % (tile, g.get("biome"))
    else:
        kids = call(c, "rimworld/list_debug_action_children", path="Actions\\Generate Pocket Map...")
        labels = [k.get("label") for k in kids.get("children") or []]
        gen = next((x for x in POCKET_GENS if x in labels), None)
        if gen is None:
            raise Stop(1, "the debug action lists no pocket generator of %s: %s" % (POCKET_GENS, labels[:20]))
        must(call(c, "rimworld/execute_debug_action", path="Actions\\Generate Pocket Map...\\" + gen), "Generate Pocket Map " + gen)
        new = [m for m in maps(c) if m.get("mapId") != green.get("mapId")]
        what = "pocket map (%s, 100x100: the debug action's size)" % gen
        size = None
    if len(new) != 1:
        raise Stop(1, "after the make, %d new map(s) are loaded: %s" % (len(new), maps(c)))
    must(call(c, "jawa/set_current_map", mapId=new[0]["mapId"]), "set_current_map")
    mi = current(c)
    if mi.get("mapId") != new[0]["mapId"]:       # a switch can reply success and not take (measured 2026-11-24): never empty the green room
        raise Stop(1, "the stage map %s did not become current (current: %s)" % (new[0]["mapId"], mi.get("mapId")))
    sx, sz = int(mi["sizeX"]), int(mi["sizeZ"])
    if kind == 'settlement' and (sx, sz) != (size, size):
        raise Stop(1, 'generated map size %sx%s differs from requested %sx%s' % (sx, sz, size, size))
    made_s = time.time() - t0
    say("made the %s: map %s, %dx%d, %.1f s" % (what, mi.get("mapId"), sx, sz, made_s))
    if kind == "settlement":
        dry_sky(c, say)      # before the empty: what the end of a rain leaves on the map is cleared with the rest
    left = empty_map(c, sx, sz, say)
    if left:
        raise Stop(1, "the stage still holds %d pawn(s) after the empty: %s" % (len(left), left[:3]))
    must(call(c, "rimworld/pause_game", pause=True), "pause")
    must(call(c, "rimworld/save_game", saveName=save), "save_game")
    record = json.loads(ST.Stage(save, kind, (sx, sz)).to_json())
    if kind == "settlement":
        record.update(stage_proof())   # the proof range_live.stage_has_room asks before a reuse
    path = scene_world.RealWorld().stage_made(save, json.dumps(record, sort_keys=True, indent=1))
    say("MADE %s stage %s: %dx%d, map %s current, green room map %s; make %.1f s, total %.1f s; stage file %s"
        % (kind, save, sx, sz, mi.get("mapId"), green.get("mapId"), made_s, time.time() - t0, path))
    return 0


def census(c, say):
    mi = current(c)
    ps = pawns_on(c)
    say("stage map %s (%sx%s): %d pawn(s)%s" % (mi.get("mapId"), mi.get("sizeX"), mi.get("sizeZ"), len(ps),
                                                 "".join("\n  %s %s %s at %s" % (p.get("id"), p.get("kind") or p.get("def"), p.get("faction"),
                                                                                p.get("position") or p.get("cell")) for p in ps[:40])))
    return 0


def register(c, save, say):
    sys.path.insert(0, HERE)
    import scene_stations as ST
    import scene_world
    mi = current(c)
    path = scene_world.RealWorld().stage_made(save, ST.Stage(save, "colony", (int(mi["sizeX"]), int(mi["sizeZ"]))).to_json())
    say("REGISTERED colony stage %s: %sx%s; stations on it are shared map; stage file %s" % (save, mi["sizeX"], mi["sizeZ"], path))
    return 0


def inner(argv):
    ap = argparse.ArgumentParser(prog="stage_map.py")
    ap.add_argument("verb", choices=("make", "census", "register"))
    ap.add_argument("game")
    ap.add_argument("--kind", choices=("settlement", "pocket"), default="settlement")
    ap.add_argument("--size", type=int, default=100)
    ap.add_argument("--save")
    a = ap.parse_args(argv)
    say = lambda s: print(s, flush=True)  # noqa: E731
    try:
        c = connect()
    except Exception as e:  # noqa: BLE001 - no bridge is could-not-look, named
        say("COULD NOT LOOK: no bridge: %s: %s" % (type(e).__name__, e))
        return 2
    try:
        if a.verb == "make":
            return make(c, a.kind, a.size, a.save or "RM_Stage_%s_%s" % (a.game, a.kind), say)
        if a.verb == "register":
            if not a.save:
                raise Stop(2, "register names the colony save: --save NAME")
            return register(c, a.save, say)
        return census(c, say)
    except Stop as e:
        say("%s: %s" % ("REFUSED" if e.code == 1 else "COULD NOT LOOK", e.why))
        return e.code


if __name__ == "__main__":
    if sys.argv[1:2] == ["--inner"]:
        sys.exit(inner(sys.argv[2:]))
    sys.exit(outer(sys.argv[1:]))
