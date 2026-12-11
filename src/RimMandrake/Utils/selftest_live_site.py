#!/usr/bin/env python3
"""selftest_live_site.py - live_site.py's pure parts and its --menu-dwell sequence against a fake bridge
(WORLD_NULLTEX_FLOOD_HUNT_STACKLESS_SO_FAR). No game: the fake records calls and answers like the bridge."""
import contextlib
import io
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import live_site as L  # noqa: E402

FAILS = []
# GAMEENV_FIX_HARNESS_47EE6093_ITEMS_WAIT: the real Player.log lines of BENCH_r17_midrain's dead load, 2026-11-06 ~15:17Z
# (save XML elided); the site waited 300 s for a map after this and was filed as a harness fault
DEATH = """Loading game from file BENCH_r17_midrain with mods:
  - brrainz.harmony
  - Ludeon.RimWorld
</tileRiverDistancesDeflate><tileMutatorTiles></tileMutatorTiles><tileMutatorDefs></tileMutatorDefs></li></values></layers></grid>
Exception from asynchronous event: System.NullReferenceException: Object reference not set to an instance of an object
[Ref 3625251D]
  at RimWorld.Planet.WorldGrid.CreateRequiredLayers () [0x00109] in <61e4173561894da49d210260257b5097>:0 
  at RimWorld.Planet.WorldGrid.GenerateFreshWorld () [0x00006] in <61e4173561894da49d210260257b5097>:0 
  at RimWorld.Planet.World.ExposeData () [0x0005a] in <61e4173561894da49d210260257b5097>:0 
"""


def check(label, ok):
    print(("PASS " if ok else "FAIL ") + label)
    if not ok:
        FAILS.append(label)


class FakeRB:
    def __init__(self, log, ticks=500, menu_ok=True):
        self.log, self.ticks, self.menu_ok = log, ticks, menu_ok
        self.state = {"programState": "Playing"}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def call(self, tool, params=None):
        self.log.append(tool)
        if tool == "jawa/map_info":
            return {"tile": 7, "mapBiome": FakeRB.biome, "sizeX": 50, "sizeZ": 50}
        if tool == "jawa/world_tile_set":
            FakeRB.biome = (params or {}).get("biome") or FakeRB.biome
            return {"success": True}
        if tool == "jawa/time_clock":
            return {"ticksGame": self.ticks}
        if tool == "rimworld/go_to_main_menu" and self.menu_ok:
            FakeRB.shared["programState"] = "Entry"
        if tool == "rimworld/start_debug_game_ready":
            FakeRB.shared["programState"] = "Playing"
        if tool == "rimworld/get_ui_state":
            ps = FakeRB.shared["programState"]
            if ps == "MapInitializing" and FakeRB.shared.pop("loading", False):     # a load_game reads MapInitializing
                FakeRB.shared["programState"] = "Entry" if FakeRB.dies else "Playing"
                if FakeRB.dies and FakeRB.death_log:
                    with open(FakeRB.death_log, "a", encoding="utf-8") as f:
                        f.write(DEATH)
            return {"programState": ps}
        if tool == "jawa/running_mods":
            return {"packageIds": list(FakeRB.running)}
        if tool == "rimworld/load_game":
            FakeRB.loads.append(dict(params or {}))
            if FakeRB.missing and not (params or {}).get("ignoreModCompatibility"):
                return {"success": False, "code": "save.missing_mods", "message": "6 mod(s) not active"}
            FakeRB.shared.update(programState="MapInitializing", loading=True)
            return {"success": True}
        if tool == "rimworld/get_game_info":     # await_lifecycle's map check (READYWAITS_MIGRATE_REMAINING_52_COPIES)
            return {"mapCount": 1 if FakeRB.shared["programState"] == "Playing" else 0}
        if tool == "jawa/list_things" and (params or {}).get("group") == "PowerTrader":
            return {"success": True, "things": [dict(t) for t in FakeRB.powered]}
        if tool == "rimworld/spawn_thing":
            FakeRB.spawns.append(dict(params or {}))
            if len(FakeRB.spawns) <= FakeRB.spawn_fails:
                return {"success": False, "message": "cell blocked"}
            if FakeRB.spawn_reads_back:
                FakeRB.powered.append({"id": "SolarGenerator1", "def": params.get("defName")})
            return {"success": True, "thingId": "SolarGenerator1"}
        if tool == "rimbridge/get_bridge_status":
            return {"state": {"automationReady": True, "currentMapId": 1, "longEventPending": False,
                              "programState": FakeRB.shared["programState"]}}
        return {"success": True}


def run(argv, running=("ludeon.rimworld", "7f.alienworlds"), **kw):
    log = []
    FakeRB.running = running
    FakeRB.biome = kw.pop("biome", "TemperateForest")
    FakeRB.shared = {"programState": kw.pop("state", "Playing")}
    FakeRB.missing = kw.pop("missing", False)
    FakeRB.loads = []
    FakeRB.dies = kw.pop("dies", False)
    FakeRB.death_log = kw.pop("death_log", None)
    FakeRB.powered = list(kw.pop("powered", ()))
    FakeRB.spawns = []
    FakeRB.spawn_fails = kw.pop("spawn_fails", 0)
    FakeRB.spawn_reads_back = kw.pop("spawn_reads_back", True)
    L.connect = lambda timeout=None: FakeRB(log, **kw)
    clock = [0.0]       # a fake clock: every sleep advances it, so a wait that never succeeds ends at once
    L.time = types.SimpleNamespace(time=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s))
    guard = types.ModuleType("bridge_concurrency_guard")
    guard.refuse_if_foreign_activity = lambda what, **k: None
    sys.modules["bridge_concurrency_guard"] = guard
    return L.main(argv), log


# need_regen (pure)
check("need_regen ok when biome matches", L.need_regen({"mapBiome": "X"}, "X", [])[0] == "ok")
check("need_regen regen when biome differs", L.need_regen({"mapBiome": "Y"}, "X", [])[0] == "regen")
check("need_regen no when only --not-biome matches", L.need_regen({"mapBiome": "Y"}, None, ["Y"])[0] == "no")

# --biome / --not-biome (biome_site)
with contextlib.redirect_stdout(io.StringIO()):
    rc, log = run(["--biome", "TemperateForest"])
check("--biome already matching -> READY, no regen",
      rc == L.READY and "jawa/world_tile_set" not in log and "rimworld/execute_debug_action" not in log)
with contextlib.redirect_stdout(io.StringIO()):
    rc, log = run(["--biome", "RM_Stillsand"])
check("--biome differing -> sets tile, commits, regens, spawns colonists, READY",
      rc == L.READY and FakeRB.biome == "RM_Stillsand"
      and "jawa/world_tile_set" in log and "jawa/world_commit" in log
      and "rimworld/execute_debug_action" in log and "jawa/spawn_pawn" in log)
with contextlib.redirect_stdout(io.StringIO()):
    rc, log = run(["--biome", "RM_Stillsand"], ticks=10 ** 6)
check("--biome refuses a colony past --max-ticks",
      rc == L.NOT_READY and "jawa/world_tile_set" not in log)
with contextlib.redirect_stdout(io.StringIO()):
    rc, log = run(["--not-biome", "TemperateForest"])
check("--not-biome matching with no --biome -> NOT READY, no regen",
      rc == L.NOT_READY and "jawa/world_tile_set" not in log)

# --menu-dwell: first contact is a jawa/ call, then menu, then a quicktest back, READY
rc, log = run(["--menu-dwell", "5"])
check("menu-dwell READY", rc == L.READY)
check("menu-dwell first call is jawa/ (arms companion probes)", log and log[0].startswith("jawa/"))
check("menu-dwell goes to menu before the quicktest",
      "rimworld/go_to_main_menu" in log and "rimworld/start_debug_game_ready" in log
      and log.index("rimworld/go_to_main_menu") < log.index("rimworld/start_debug_game_ready"))
check("menu-dwell waits for Entry between them",
      "rimworld/get_ui_state" in log[log.index("rimworld/go_to_main_menu"):log.index("rimworld/start_debug_game_ready")])

# a colony past --max-ticks is never left
rc, log = run(["--menu-dwell", "5"], ticks=10 ** 6)
check("menu-dwell refuses a colony past --max-ticks", rc == L.NOT_READY and "rimworld/go_to_main_menu" not in log)

# a menu that never comes is NOT READY, never READY, and no quicktest is started over a live map
rc, log = run(["--menu-dwell", "5"], menu_ok=False)
check("menu never reached -> NOT READY, no quicktest", rc == L.NOT_READY and "rimworld/start_debug_game_ready" not in log)

# --game (GAMEENV_FIX_PROOFSITE_528224CB_ITEMS_WAIT): a map already up is left alone; the menu gets a quicktest
rc, log = run(["--game"])
check("--game with a map up -> READY, nothing started", rc == L.READY and "rimworld/start_debug_game_ready" not in log
      and "rimworld/go_to_main_menu" not in log)
rc, log = run(["--game"], state="Entry")
check("--game at the main menu -> a quicktest, READY", rc == L.READY and "rimworld/start_debug_game_ready" in log
      and "rimworld/go_to_main_menu" not in log)
rc, log = run(["--game"], state="MapInitializing")
check("--game over a load that never ends -> NOT READY, no quicktest started over it",
      rc == L.NOT_READY and "rimworld/start_debug_game_ready" not in log)

# --powered (GAMEENV_FIX_PROOFSITE_28883863_ITEMS_WAIT): a map with no PowerTrader building gets one SolarGenerator,
# read back; a map that has one is left alone; a spawn that never reads back is NOT READY, never a site
rc, log = run(["--game", "--powered"], powered=[{"id": "Lamp1", "def": "StandingLamp"}])
check("--powered with a powered building -> READY, nothing spawned", rc == L.READY and not FakeRB.spawns)
rc, log = run(["--game", "--powered"])
check("--powered on a powerless map -> one SolarGenerator spawned, READY",
      rc == L.READY and [s.get("defName") for s in FakeRB.spawns] == ["SolarGenerator"])
rc, log = run(["--game", "--powered"], spawn_fails=2)
check("--powered tries the next cell after a refused spawn", rc == L.READY and len(FakeRB.spawns) == 3
      and len({(s["x"], s["z"]) for s in FakeRB.spawns}) == 3)
rc, log = run(["--game", "--powered"], spawn_reads_back=False)
check("--powered whose spawn never reads back -> NOT READY after ONE spawn", rc == L.NOT_READY and len(FakeRB.spawns) == 1)
rc, log = run(["--game"])
check("--game without --powered spawns nothing", not FakeRB.spawns and "rimworld/spawn_thing" not in log)
rc, log = run(["--game", "--powered"], state="MapInitializing")
check("--powered after a site that failed spawns nothing", rc == L.NOT_READY and not FakeRB.spawns)
try:
    with contextlib.redirect_stderr(io.StringIO()):
        L.main(["--menu-dwell", "5", "--powered"])
    check("argparse refuses --powered with --menu-dwell", False)
except SystemExit as e:
    check("argparse refuses --powered with --menu-dwell", e.code == 2)

# --needs/--without (GENERATOR_MODS_PROVE_INERT_AFTER_CREATION): a wrong RUNNING list ends on `reload needed:`, loads nothing
import live_def_check  # noqa: E402
live_def_check.aliases = lambda *a: {}
out = io.StringIO()
with contextlib.redirect_stdout(out):
    rc, log = run(["--needs", "7f.alienworlds", "--without", "oblitus.mylittleplanet", "--save", "S"],
                  running=("ludeon.rimworld", "7f.alienworlds", "oblitus.mylittleplanet"))
last = [x for x in out.getvalue().splitlines() if x.strip()][-1]
check("wrong list -> NOT READY, last line `reload needed:`, no load_game",
      rc == L.NOT_READY and last.startswith("reload needed:") and "oblitus.mylittleplanet" in last
      and "rimworld/load_game" not in log)
with contextlib.redirect_stdout(io.StringIO()):
    rc, log = run(["--needs", "7f.alienworlds.tidallylocked", "--save", "S"])
check("a missing --needs id -> reload needed, no load", rc == L.NOT_READY and "rimworld/load_game" not in log)
with contextlib.redirect_stdout(io.StringIO()):
    rc, log = run(["--needs", "7f.alienworlds", "--without", "oblitus.mylittleplanet", "--save", "S"])
check("right list -> the save loads, READY", rc == L.READY and log[0] == "jawa/running_mods" and "rimworld/load_game" in log)
gap = L.load_gap([], ["x.y"], None, {})
check("an unread running list is NOT READY, never `reload needed`", gap and not gap[-1].startswith("reload needed"))
check("load_gap: a fitting list is None", L.load_gap(["a.b"], ["c.d"], {"a.b"}, {}) is None)

# --ignore-missing-mods (GENERATOR_MODS_PROVE_INERT_AFTER_CREATION): the save records MLP/SF the experiment runs without
with contextlib.redirect_stdout(io.StringIO()):
    rc, log = run(["--without", "oblitus.mylittleplanet", "--save", "S"], missing=True)
check("a save recording absent mods, plain load -> NOT READY (the bridge pre-check)", rc == L.NOT_READY)
with contextlib.redirect_stdout(io.StringIO()):
    rc, log = run(["--without", "oblitus.mylittleplanet", "--save", "S", "--ignore-missing-mods"], missing=True)
check("--ignore-missing-mods -> load_game carries ignoreModCompatibility, READY",
      rc == L.READY and FakeRB.loads and FakeRB.loads[-1].get("ignoreModCompatibility") is True)
with contextlib.redirect_stdout(io.StringIO()):
    rc, log = run(["--without", "oblitus.mylittleplanet", "--save", "S", "--ignore-missing-mods"],
                  running=("ludeon.rimworld", "oblitus.mylittleplanet"), missing=True)
check("--ignore-missing-mods still checks the running list first", rc == L.NOT_READY and not FakeRB.loads)

# RETIRED mods (GAMEENV_FIX_HARNESS_A412C1DF_ITEMS_WAIT): the canonical start records mods retired after it was saved
# The 11 mods its header names and FULL.LATEST lacks (measured 2026-11-06; drop one here if it ever returns to the list)
R3_RETIRED = ["ironscruff.primordialgeysers", "m00nl1ght.geologicallandforms", "mandrake.rm.ninefold",
              "mandrake.rut.greentideraidant", "mandrake.rut.ishkolandmarks", "mandrake.rut.rustcathedralroaches",
              "mandrake.rut.shokkweaveeconomy", "mlie.advancedbiomes", "sihv.rombonesport",
              "vanillaracesexpanded.archon", "zylle.morevanillabiomes"]
real_full, real_save_ids, real_full_ids = L.full_list_ids(), L.save_mod_ids, L.full_list_ids
check("RETIRED: the committed full list reads", bool(real_full) and "ludeon.rimworld" in real_full)
check("RETIRED: all 11 of the canonical start's dead mods are off the committed full list",
      not set(R3_RETIRED) & set(real_full or ()))
check("RETIRED: retired_gap splits retired from short",
      L.retired_gap(["a", "b", "c"], ["a"], ["a", "c"]) == (["b"], ["c"]))
check("RETIRED: retired_gap on an unread input calls nothing retired",
      L.retired_gap(None, ["a"], ["a"]) == ([], None) and L.retired_gap(["a"], None, ["a"]) == ([], None)
      and L.retired_gap(["a"], ["a"], None) == ([], None))


def retired_case(recorded, full, argv=("--save", "S"), **kw):
    L.save_mod_ids, L.full_list_ids = (lambda save: recorded), (lambda: full)
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            rc, _ = run(list(argv), missing=True, **kw)
    finally:
        L.save_mod_ids, L.full_list_ids = real_save_ids, real_full_ids
    return rc, out.getvalue()


HERE_MODS = ["ludeon.rimworld", "7f.alienworlds"]
rc, text = retired_case(HERE_MODS + R3_RETIRED, HERE_MODS + ["mandrake.rsw.coldstorage"])
check("RETIRED: only retired mods missing -> retried with ignoreModCompatibility, READY, and it says so",
      rc == L.READY and len(FakeRB.loads) == 2 and FakeRB.loads[0].get("ignoreModCompatibility") is None
      and FakeRB.loads[1].get("ignoreModCompatibility") is True and "11 retired" in text and "mlie.advancedbiomes" in text)
rc, text = retired_case(HERE_MODS + ["mlie.advancedbiomes", "sarg.alphaanimals"], HERE_MODS + ["sarg.alphaanimals"])
check("RETIRED: one missing mod still on the full list -> NOT READY, no second load, the short mod named",
      rc == L.NOT_READY and len(FakeRB.loads) == 1 and "sarg.alphaanimals" in text)
for label, recorded, full in (("save header", None, HERE_MODS), ("full list", HERE_MODS + ["x.y"], None)):
    rc, text = retired_case(recorded, full)
    check("RETIRED: an unread %s -> NOT READY, no second load" % label, rc == L.NOT_READY and len(FakeRB.loads) == 1)
rc, text = retired_case(HERE_MODS, HERE_MODS)
check("RETIRED: a refusal the header does not explain -> NOT READY, no second load",
      rc == L.NOT_READY and len(FakeRB.loads) == 1)
L.save_mod_ids, L.full_list_ids = (lambda save: ["x.y"]), (lambda: ["a.b"])
_rd = L.reply
L.reply = lambda r: {}      # an unreadable jawa/running_mods answer
try:
    with contextlib.redirect_stdout(io.StringIO()):
        rc, _ = run(["--save", "S"], missing=True)
finally:
    L.reply, L.save_mod_ids, L.full_list_ids = _rd, real_save_ids, real_full_ids
check("RETIRED: an unread running load -> NOT READY, no second load", rc == L.NOT_READY and len(FakeRB.loads) == 1)
# the header reader on a file shaped like a real save, and its path through game_paths
import game_paths as _gp  # noqa: E402
with tempfile.TemporaryDirectory(prefix="selftest_live_site_saves_") as _dir:
    with open(os.path.join(_dir, "S.rws"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0"?>\n<savegame><meta><modIds><li>Ludeon.RimWorld</li><li>mlie.AdvancedBiomes</li></modIds>'
                '<modSteamIds><li>0</li></modSteamIds></meta></savegame>')
    _saves, _gp.SAVES = _gp.SAVES, _dir
    try:
        check("RETIRED: save_mod_ids reads a header, lowercased", L.save_mod_ids("S") == ["ludeon.rimworld", "mlie.advancedbiomes"])
        check("RETIRED: save_mod_ids of no file is None", L.save_mod_ids("NoSuchSave") is None)
    finally:
        _gp.SAVES = _saves
# --stage-with (GAMEENV_FIX_PROOFSITE_DFFDAFCB_ITEMS_WAIT): the mod's stager builds its scene in the running game, nothing saved
scenes = []
real_scene = L.run_scene_stager


def _scene(rc, line="READY: scene"):
    def go(path, max_ticks, timeout_s):
        scenes.append((path, max_ticks, timeout_s))
        return rc, line
    return go


try:
    L.run_scene_stager = _scene(0)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc, log = run(["--needs", "7f.alienworlds", "--without", "oblitus.mylittleplanet", "--game", "--stage-with", "FlowWorks", "--max-seconds", "2100"])
    check("--stage-with: runs FlowWorks' stager with its limit and READY (%s)" % scenes,
          rc == L.READY and len(scenes) == 1 and scenes[0][2] == 2100
          and scenes[0][0].endswith(os.path.join("FlowWorks", "stage_proof_site.py")))
    scenes.clear()
    L.run_scene_stager = _scene(2, "NOT READY: the staged scene reads links=3 < 100")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc, log = run(["--game", "--stage-with", "FlowWorks"])
    check("--stage-with: a stager that fails -> NOT READY, its reason in the LAST line (the row's why)",
          rc == L.NOT_READY and "links=3 < 100" in buf.getvalue().strip().splitlines()[-1])
    scenes.clear()
    L.run_scene_stager = _scene(0)
    with contextlib.redirect_stdout(io.StringIO()):
        rc, log = run(["--needs", "no.such.mod", "--game", "--stage-with", "FlowWorks"])
    check("--stage-with: a load that fails its --needs stages nothing", rc == L.NOT_READY and not scenes)
    for bad in (["--game", "--stage-with", "NoSuchMod"], ["--menu-dwell", "5", "--stage-with", "FlowWorks"]):
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                L.main(bad)
            refused = False
        except SystemExit as e:
            refused = e.code == 2
        check("--stage-with refuses %s" % bad, refused)
finally:
    L.run_scene_stager = real_scene

# run_scene_stager: empty stdout + multi-line stderr returns only the last line of stderr
with tempfile.TemporaryDirectory(prefix="selftest_live_site_stager_") as _stmp:
    _bad_stager = os.path.join(_stmp, "fail_stager.py")
    with open(_bad_stager, "w", encoding="utf-8") as f:
        f.write("import sys\nsys.stderr.write('Traceback:\\n  line 1\\nRuntimeError: boom\\n')\nsys.exit(1)\n")
    with contextlib.redirect_stdout(io.StringIO()):
        _src, _sline = L.run_scene_stager(_bad_stager, 120000, 30)
    check("run_scene_stager: multi-line stderr with empty stdout returns only the last line",
          _src == 1 and _sline == "RuntimeError: boom")

# --restage-with (ATMOSBASE_PROOF_FIX_UNLIT_LEAVES_DARK_LAMP): a refused fixture is re-made on the running list, then loaded
staged = []
real_stager = L.run_stager


def _stager(path, save):
    staged.append((path, save))
    FakeRB.missing = False      # the re-made save records the running list
    return 0


try:
    L.run_stager = _stager
    with contextlib.redirect_stdout(io.StringIO()):
        rc, log = run(["--save", "rm_proof_atmosphere", "--restage-with", "AtmosphericBase"], missing=True)
    check("--restage-with: refused load -> stager on that save, second load READY",
          rc == L.READY and len(staged) == 1 and staged[0][1] == "rm_proof_atmosphere"
          and staged[0][0].endswith(os.path.join("AtmosphericBase", "stage_proof_site.py")) and len(FakeRB.loads) == 2)
    staged.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        rc, log = run(["--save", "rm_proof_atmosphere", "--restage-with", "AtmosphericBase"])
    check("--restage-with: a loadable fixture is not re-made", rc == L.READY and not staged and len(FakeRB.loads) == 1)
    L.run_stager = lambda path, save: 2
    with contextlib.redirect_stdout(io.StringIO()):
        rc, log = run(["--save", "rm_proof_atmosphere", "--restage-with", "AtmosphericBase"], missing=True)
    check("--restage-with: a stager that cannot make the site -> NOT READY, no second load",
          rc == L.NOT_READY and len(FakeRB.loads) == 1)

    # --restage-with from Entry: stager leaves the game Playing and may write Player.log;
    # save_site must refresh was_up (so it awaits leaving Playing) and log offset (so pre-restage log lines are ignored)
    with tempfile.TemporaryDirectory(prefix="selftest_live_site_restage_") as _rtmp:
        _rlog = os.path.join(_rtmp, "Player.log")
        open(_rlog, "w", encoding="utf-8").close()

        def _stager_from_menu(path, save):
            FakeRB.missing = False
            FakeRB.shared["programState"] = "Playing"
            with open(_rlog, "a", encoding="utf-8") as f:
                f.write(DEATH.replace("BENCH_r17_midrain", save))
            return 0

        _real_plog = L.player_log_path
        L.player_log_path = lambda: _rlog
        L.run_stager = _stager_from_menu
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                rc, log = run(["--save", "rm_proof_atmosphere", "--restage-with", "AtmosphericBase"],
                              state="Entry", missing=True)
        finally:
            L.player_log_path = _real_plog
        _load_idxs = [idx for idx, call in enumerate(log) if call == "rimworld/load_game"]
        _after_second = log[_load_idxs[-1] + 1:] if len(_load_idxs) == 2 else []
        check("--restage-with from Entry refreshes was_up (awaits leaving Playing) and log offset",
              rc == L.READY and len(_load_idxs) == 2 and _after_second.count("rimworld/get_ui_state") >= 2)
finally:
    L.run_stager = real_stager

# a load that DIES (GAMEENV_FIX_HARNESS_47EE6093_ITEMS_WAIT): BENCH_r17_midrain went back to the menu with an NRE
_real_plog = L.player_log_path
try:
    with tempfile.TemporaryDirectory(prefix="selftest_live_site_plog_") as tmp:
        plog = os.path.join(tmp, "Player.log")
        with open(plog, "w", encoding="utf-8") as f:     # an exception BEFORE the load line is the old game's, never the load's
            f.write("Exception from asynchronous event: System.Exception: an earlier game's\n")
        L.player_log_path = lambda: plog
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc, log = run(["--needs", "7f.alienworlds", "--save", "BENCH_r17_midrain", "--ignore-missing-mods"],
                          dies=True, death_log=plog)
        said = out.getvalue()
        polls = log.count("rimworld/get_ui_state")
        check("a dead load -> NOT READY at once, naming the exception and its top frame, as a site defect (%d polls): %s"
              % (polls, said.strip().splitlines()[-1][:160] if said.strip() else "-"),
              rc == L.NOT_READY and polls < 10
              and "site defect: the save BENCH_r17_midrain does not load on the running list" in said
              and "NullReferenceException" in said and "WorldGrid.CreateRequiredLayers" in said and "an earlier game" not in said)
    L.player_log_path = lambda: None     # no readable log: the menu holding MENU_DEAD_S after the load ends it
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc, log = run(["--save", "BENCH_r17_midrain"], dies=True)
    polls = log.count("rimworld/get_ui_state")
    check("a dead load with no Player.log -> NOT READY after the menu dwell, not the 300 s budget (%d polls)" % polls,
          rc == L.NOT_READY and "does not load on the running list" in out.getvalue()
          and polls <= 2 + L.MENU_DEAD_S // 5 + 2)
    check("the dead-load line is a site defect to relentless_envcause, never a harness fault",
          all(w not in out.getvalue() for w in ("did not reach Playing", "harness fault")))
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc, log = run(["--save", "S"], state="Playing")
    i = log.index("rimworld/load_game")
    check("a game already on a map: after load_game the wait first sees it leave Playing, then READY",
          rc == L.READY and "READY: S loaded" in out.getvalue() and log[i + 1:].count("rimworld/get_ui_state") >= 2)
finally:
    L.player_log_path = _real_plog

# argument exclusivity
for argv in (["--save", "ASHKARR_DEV_START_2026-10-20_PARITY_QUIET_R3", "--restage-with", "AtmosphericBase"],
             ["--save", "rm_proof_atmosphere", "--restage-with", "NoSuchMod"], ["--biome", "X", "--ignore-missing-mods"]):
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            L.main(argv)
        check("argparse refuses %s" % argv, False)
    except SystemExit as e:
        check("argparse refuses %s" % argv, e.code == 2)
for argv in (["--menu-dwell", "5", "--save", "x"], ["--menu-dwell", "0"], []):
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            L.main(argv)
        check("argparse refuses %s" % argv, False)
    except SystemExit as e:
        check("argparse refuses %s" % argv, e.code == 2)

print("SELFTEST " + ("PASS" if not FAILS else "FAIL: %d" % len(FAILS)))
sys.exit(1 if FAILS else 0)
