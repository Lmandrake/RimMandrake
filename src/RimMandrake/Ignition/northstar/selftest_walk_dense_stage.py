#!/usr/bin/env python3
"""selftest_walk_dense_stage.py - offline selftest of Ignition's self-contained dense stage rebuild.

No game, no bridge. Danger guarded: walk_look arrival 1 on ArchSmall (2026-12-14) ended NOT READY at decide
because Ignition's walk_stage.json declared `loads: ["RM_Stage_{game}_dense"]` and ArchSmall's RM_Stage_ArchSmall_dense.rws
(saved 2026-12-03) still named 3 classes removed in Ignition 0.2.0. Building RM_Stage_<game>_dense fresh at step 0
of walk_stage.json's rebuild removes any dependency on a pre-existing per-game dense stage save across ArchBig,
ArchSmall, Steve1, Steve2, and Steve3.
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import nullcontext, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
IGN = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(IGN, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
RIMFLOW = os.path.join(REPO, "src", "RimMandrake", "rimflow")
for _p in (HERE, os.path.join(IGN, "scenes"), UTILS, RIMFLOW):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import dense  # noqa: E402
import stage_map as SM  # noqa: E402
import walk_stage as WS  # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, ok))
    print("%-4s %-70s %s" % ("PASS" if ok else "FAIL", name, "" if ok else str(detail)[:400]))


class FakeBridge:
    """In-memory RimBridge fake for walk_dense_stage.py."""

    def __init__(self, states):
        self.states = list(states)
        self.calls = []
        self.events = []
        self.closed = False

    def call(self, tool, args=None, check=True):
        self.calls.append((tool, dict(args or {})))
        if tool == "rimworld/get_game_info":
            nxt = self.states.pop(0) if len(self.states) > 1 else self.states[0]
            if isinstance(nxt, Exception):
                raise nxt
            self.events.append(nxt.get("state"))
            return nxt
        if tool == "rimworld/go_to_main_menu":
            return {"success": True}
        if tool == "jawa/static_call":
            return dict(self.static_reply) if hasattr(self, "static_reply") else {"success": True, "result": "0"}
        if tool == "jawa/site_census":
            return {
                "success": True, "ticksGame": 100, "storyteller": True, "queued": 0, "calm": False, "readErrors": [],
                "maps": [
                    {"id": 0, "index": 0, "current": False, "hostiles": [], "hostilesTotal": 0, "lords": [], "threats": [],
                     "colonists": [], "fires": 0, "fireCells": [], "conditions": []},
                    {"id": 1, "index": 1, "current": True, "hostiles": [], "hostilesTotal": 0, "lords": [], "threats": [],
                     "colonists": [], "fires": 0, "fireCells": [], "conditions": []},
                ],
            }
        return {"success": True}

    def close(self):
        self.closed = True


def check_walk_stage_config():
    cfg = WS.load_config("Ignition")
    rb = cfg.get("rebuild") or {}
    steps = rb.get("steps") or []

    for game in ("ArchBig", "ArchSmall", "Steve1", "Steve2", "Steve3", "Steve4"):
        loads = WS.rebuild_loads(rb, game)
        check("ignition_rebuild_loads_no_preexisting_save_" + game,
              loads == [],
              "expected [], got %r" % (loads,))

    step0 = steps[0] if len(steps) >= 1 else {}
    step1 = steps[1] if len(steps) >= 2 else {}
    step2 = steps[2] if len(steps) >= 3 else {}
    check("step0_runs_walk_dense_stage_with_no_loads",
          step0.get("run") == "src/RimMandrake/Ignition/northstar/walk_dense_stage.py"
          and "--game" in (step0.get("args") or [])
          and step0.get("loads") == [],
          repr(step0))
    check("step1_runs_walk_turn_north_with_no_loads",
          step1.get("run") == "src/RimMandrake/Utils/scene.py"
          and "src/RimMandrake/Ignition/northstar/walk_turn_north.py" in (step1.get("args") or [])
          and "--game" in (step1.get("args") or [])
          and step1.get("loads") == [],
          repr(step1))
    check("step2_loads_ignition_0_1_0_walk",
          step2 == {"load": "IGNITION_0.1.0_WALK"},
          repr(step2))

    rewritten = WS.on_game(rb, "Steve1")["steps"]
    s0_args = rewritten[0].get("args") or [] if len(rewritten) >= 1 else []
    s1_args = rewritten[1].get("args") or [] if len(rewritten) >= 2 else []
    check("on_game_rewrites_game_flag_for_both_run_steps",
          len(rewritten) >= 2
          and "--game" in s0_args and s0_args[s0_args.index("--game") + 1] == "Steve1"
          and "--game" in s1_args and s1_args[s1_args.index("--game") + 1] == "Steve1",
          (s0_args, s1_args))

    digest = WS.rebuild_digest(cfg, REPO)
    check("rebuild_digest_is_nonempty",
          bool(digest) and len(digest) == 64,
          repr(digest))


def check_walk_dense_stage_module():
    try:
        import walk_dense_stage as WDS
    except ImportError as e:
        check("walk_dense_stage_module_importable", False, str(e))
        return
    check("walk_dense_stage_module_importable", True)

    # 1. Playing game (even with 1 map) is sent to Entry before stage_map.make runs;
    #    transient bridge errors during menu transition are tolerated.
    fb_play = FakeBridge([
        {"success": True, "state": {"programState": "Playing", "longEventPending": False}},
        RuntimeError("transient bridge drop while leaving map"),
        {"success": True, "state": {"programState": "Playing", "longEventPending": True}},
        {"success": True, "state": {"programState": "Entry", "longEventPending": False}},
    ])
    made = []

    def fake_make(c, kind, size, save, say):
        c.events.append("make")
        made.append((c, kind, size, save))
        return 0

    with patch.object(SM, "connect", return_value=fb_play), \
         patch.object(SM, "make", side_effect=fake_make), \
         patch.object(WDS.time, "sleep", return_value=None):
        rc = WDS.main(["--game", "archsmall"])
    tools = [t for t, _ in fb_play.calls]
    check("playing_game_goes_to_main_menu_before_make",
          rc == 0
          and "rimworld/go_to_main_menu" in tools
          and fb_play.events[-2:] == [{"programState": "Entry", "longEventPending": False}, "make"]
          and made == [(fb_play, "settlement", dense.DENSE_SIZE, "RM_Stage_ArchSmall_dense")]
          and fb_play.closed,
          (rc, tools, fb_play.events, made, fb_play.closed))

    # 2. Game already at Entry skips go_to_main_menu and normalizes --game case.
    fb_entry = FakeBridge([
        {"success": True, "state": {"programState": "Entry", "longEventPending": False}},
    ])
    made2 = []
    with patch.object(SM, "connect", return_value=fb_entry), \
         patch.object(SM, "make", side_effect=lambda c, k, s, sv, say: (made2.append((k, s, sv)) or 0)):
        rc2 = WDS.main(["--game", "steve1"])
    tools2 = [t for t, _ in fb_entry.calls]
    check("entry_game_skips_main_menu_and_normalizes_game_name",
          rc2 == 0
          and "rimworld/go_to_main_menu" not in tools2
          and made2 == [("settlement", 200, dense.dense_save("Steve1"))]
          and fb_entry.closed,
          (rc2, tools2, made2, fb_entry.closed))

    # 3. stage_map.Stop closes bridge and returns its exit code.
    fb_err = FakeBridge([
        {"success": True, "state": {"programState": "Entry", "longEventPending": False}},
    ])
    with patch.object(SM, "connect", return_value=fb_err), \
         patch.object(SM, "make", side_effect=SM.Stop(1, "simulated mapgen refusal")):
        rc3 = WDS.main(["--game", "ArchSmall"])
    check("stop_closes_bridge_and_propagates_exit_code",
          rc3 == 1 and fb_err.closed,
          (rc3, fb_err.closed))

    # 4. Bridge connect failure returns exit 2 (COULD NOT LOOK).
    with patch.object(SM, "connect", side_effect=ConnectionRefusedError("down")):
        rc4 = WDS.main(["--game", "ArchSmall"])
    check("connect_failure_returns_could_not_look_exit_2", rc4 == 2, rc4)

    # 5. Unknown game name is refused before touching the bridge.
    with patch.object(SM, "connect", side_effect=AssertionError("must not connect")):
        rc5 = WDS.main(["--game", "NotARealGame"])
    check("unknown_game_refused_before_bridge_connect", rc5 == 1, rc5)

    # 6. Running walk_dense_stage.py directly in a clean subprocess resolves REPO/Utils/rimflow imports cleanly.
    p = subprocess.run(
        [sys.executable, os.path.join(HERE, "walk_dense_stage.py"), "--game", "NotARealGame"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=30,
    )
    check("standalone_subprocess_imports_and_refuses_unknown_game",
          p.returncode == 1 and "REFUSED:" in p.stdout and "NotARealGame" in p.stdout and not p.stderr.strip(),
          (p.returncode, p.stdout, p.stderr))

    # A bridge drop on the first read must still return COULD NOT LOOK and close the bridge.
    fb_lost = FakeBridge([ConnectionResetError("lost on first state read")])
    output = io.StringIO()
    with patch.object(SM, "connect", return_value=fb_lost), \
         patch.object(SM, "make", side_effect=AssertionError("must not build")), \
         redirect_stdout(output):
        try:
            result = WDS.main(["--game", "ArchSmall"])
        except ConnectionResetError as e:
            result = repr(e)
    message = output.getvalue()
    check("first_state_read_failure_returns_could_not_look_exit_2",
          result == 2 and "COULD NOT LOOK:" in message
          and "lost on first state read" in message and fb_lost.closed,
          (result, message, fb_lost.closed))


def check_stays_green_stale_save_still_refused():
    """Guard: walk_stage.check_loads must still refuse a save naming a removed class."""
    d = tempfile.mkdtemp(prefix="ign_walk_dense_guard_")
    try:
        saves = os.path.join(d, "Saves")
        os.makedirs(saves)
        with open(os.path.join(saves, "RM_Stage_ArchSmall_dense.rws"), "w", encoding="utf-8") as f:
            f.write(
                "<savegame><meta><modIds><li>ludeon.rimworld</li></modIds></meta>"
                "<game><components><li Class=\"RimMandrake.EnvironmentalHazards.RM_MapComponent_ThresholdSmokeColumn\" />"
                "</components></game></savegame>"
            )
        caught = None
        try:
            WS.check_loads(["RM_Stage_ArchSmall_dense"], saves)
        except WS.Stop as e:
            caught = e
        check("stays_green_check_loads_still_refuses_removed_class_save",
              caught is not None and caught.code == WS.EX_FAULT
              and "RM_MapComponent_ThresholdSmokeColumn" in caught.why,
              str(caught))
    finally:
        shutil.rmtree(d)


def check_despawn_undestroyables():
    """Danger: stage_map.empty_map uses jawa/clear_area (GenDebug.ClearArea), which skips def.destroyable==false
    mapgen things like SteamGeyser (walk_look_arrival_1 Station 5 Incoming fire, ArchSmall 2026-12-14: SteamGeyser30192
    at (81,65) sat in the middle of the station). walk_dense_stage must despawn non-pawn undestroyables and re-save."""
    import walk_dense_stage as WDS

    # 1. When static_call despawns 3 undestroyables, walk_dense_stage pauses and re-saves the dense stage.
    fb = FakeBridge([{"success": True, "state": {"programState": "Entry", "longEventPending": False}}])
    fb.static_reply = {"success": True, "result": "3"}
    with patch.object(SM, "connect", return_value=fb), \
         patch.object(SM, "make", return_value=0):
        rc = WDS.main(["--game", "ArchSmall"])
    scalls = [a for t, a in fb.calls if t == "jawa/static_call"]
    saves = [a for t, a in fb.calls if t == "rimworld/save_game"]
    pauses = [a for t, a in fb.calls if t == "rimworld/pause_game"]
    order = [t for t, _ in fb.calls if t in ("jawa/static_call", "rimworld/pause_game", "rimworld/save_game")]
    check("despawns_undestroyables_and_resaves_when_removed",
          rc == 0
          and len(scalls) == 2
          and scalls[0].get("type") == "RimMandrake.Ignition.RM_CompAirFixture"
          and scalls[0].get("method") == "DespawnUndestroyablesForStage"
          and scalls[0].get("args") == "current"
          and scalls[1].get("type") == "RimMandrake.Ignition.RM_CompAirFixture"
          and scalls[1].get("method") == "ClearForeignStageBedsForStage"
          and scalls[1].get("args") == "current"
          and len(pauses) == 1 and pauses[0].get("pause") is True
          and saves == [{"saveName": "RM_Stage_ArchSmall_dense"}]
          and order == ["jawa/static_call", "jawa/static_call", "rimworld/pause_game", "rimworld/save_game"],
          (rc, scalls, pauses, saves, order))

    # 2. When 0 undestroyables remain, static_call still runs and no redundant re-save occurs.
    fb0 = FakeBridge([{"success": True, "state": {"programState": "Entry", "longEventPending": False}}])
    fb0.static_reply = {"success": True, "result": "0"}
    with patch.object(SM, "connect", return_value=fb0), \
         patch.object(SM, "make", return_value=0):
        rc0 = WDS.main(["--game", "ArchSmall"])
    check("no_redundant_resave_when_zero_undestroyables",
          rc0 == 0
          and any(t == "jawa/static_call" for t, _ in fb0.calls)
          and not any(t == "rimworld/save_game" for t, _ in fb0.calls),
          (rc0, fb0.calls))

    # 3. Failed static_call refuses with exit 1.
    fbf = FakeBridge([{"success": True, "state": {"programState": "Entry", "longEventPending": False}}])
    fbf.static_reply = {"success": False, "error": "Method not found"}
    with patch.object(SM, "connect", return_value=fbf), \
         patch.object(SM, "make", return_value=0):
        rcf = WDS.main(["--game", "ArchSmall"])
    check("refuses_when_despawn_undestroyables_fails", rcf == 1, rcf)

    # 4. Compiled C# unit test of RM_CompAirFixture.DespawnUndestroyablesForStage against stand-in Map.
    if IGN not in sys.path:
        sys.path.insert(0, IGN)
    from selftest_game_methods import method, run as run_cs
    fixtures_cs = open(os.path.join(IGN, "Source", "Game", "Fixtures.cs"), encoding="utf-8").read()
    sig = "public static int DespawnUndestroyablesForStage(Map map)"
    has_sig = sig in fixtures_cs
    check("fixtures_defines_despawn_undestroyables_for_stage", has_sig, sig)
    if has_sig:
        probe = r"""
using System;
using System.Collections.Generic;
using RimMandrake.Ignition;

int fails = 0;
var map = new Map();
var geyser = new Thing { Map = map, Spawned = true, def = new ThingDef { destroyable = false } };
var geyser2 = new Thing { Map = map, Spawned = true, def = new ThingDef { destroyable = false } };
var unspawned = new Thing { Map = map, Spawned = false, def = new ThingDef { destroyable = false } };
var wall = new Thing { Map = map, Spawned = true, def = new ThingDef { destroyable = true } };
var pawn = new Pawn { Map = map, Spawned = true, def = new ThingDef { destroyable = false } };
map.listerThings.AllThings.AddRange(new Thing[] { geyser, geyser2, unspawned, wall, pawn });

int removed = FixtureHost.DespawnUndestroyablesForStage(map);
if (removed != 2) { Console.WriteLine("FAIL removed=" + removed); fails++; }
if (geyser.Spawned || geyser.LastDeSpawnMode != DestroyMode.Vanish) { Console.WriteLine("FAIL geyser not vanished"); fails++; }
if (geyser2.Spawned || geyser2.LastDeSpawnMode != DestroyMode.Vanish) { Console.WriteLine("FAIL geyser2 not vanished"); fails++; }
if (!wall.Spawned) { Console.WriteLine("FAIL destroyable wall despawned"); fails++; }
if (!pawn.Spawned) { Console.WriteLine("FAIL pawn despawned"); fails++; }
if (unspawned.DeSpawnCalls != 0) { Console.WriteLine("FAIL unspawned touched"); fails++; }
if (FixtureHost.DespawnUndestroyablesForStage(null) != 0) { Console.WriteLine("FAIL null map"); fails++; }
return fails == 0 ? 0 : 1;

namespace RimMandrake.Ignition
{
    public enum DestroyMode { Vanish }
    public class ThingDef { public bool destroyable; }
    public class Thing
    {
        public Map Map;
        public bool Spawned;
        public ThingDef def;
        public int DeSpawnCalls;
        public DestroyMode LastDeSpawnMode;
        public void DeSpawn(DestroyMode mode = DestroyMode.Vanish)
        {
            Spawned = false;
            DeSpawnCalls++;
            LastDeSpawnMode = mode;
            if (Map != null) Map.listerThings.AllThings.Remove(this);
        }
    }
    public class Pawn : Thing { }
    public class ListerThings { public List<Thing> AllThings = new List<Thing>(); }
    public class Map { public ListerThings listerThings = new ListerThings(); }
    public static class FixtureHost
    {
        METHOD_BODY
    }
}
""".replace("METHOD_BODY", method(fixtures_cs, sig))
        check("despawn_undestroyables_cs_only_vanishes_spawned_non_pawn_undestroyables", run_cs(probe), "C# probe failed")

    # 5. Run 13 Station 4 Red sky: FlowWorks ghost dry pond hollows left after stage_map.make flattens mapgen water.
    # walk_dense_stage must call ClearForeignStageBedsForStage and re-save when ghost beds were cleared.
    bed_sig = "public static int ClearForeignStageBedsForStage(Map map)"
    has_bed_sig = bed_sig in fixtures_cs
    check("fixtures_defines_clear_foreign_stage_beds_for_stage", has_bed_sig, bed_sig)
    fb_bed = FakeBridge([{"success": True, "state": {"programState": "Entry", "longEventPending": False}}])
    orig_call = fb_bed.call

    def _wrapped_call(tool, args=None, check=True):
        if tool == "jawa/static_call":
            a = dict(args or {})
            fb_bed.calls.append((tool, a))
            if a.get("method") == "ClearForeignStageBedsForStage":
                return {"success": True, "result": "5"}
            return {"success": True, "result": "0"}
        return orig_call(tool, args=args, check=check)

    fb_bed.call = _wrapped_call
    with patch.object(SM, "connect", return_value=fb_bed), \
         patch.object(SM, "make", return_value=0):
        rc_bed = WDS.main(["--game", "ArchSmall"])
    bed_methods = [a.get("method") for t, a in fb_bed.calls if t == "jawa/static_call"]
    bed_saves = [a for t, a in fb_bed.calls if t == "rimworld/save_game"]
    check("walk_dense_stage_clears_foreign_stage_beds_and_resaves_when_found",
          rc_bed == 0 and "ClearForeignStageBedsForStage" in bed_methods and bed_saves == [{"saveName": "RM_Stage_ArchSmall_dense"}],
          (rc_bed, bed_methods, bed_saves))
    if has_bed_sig:
        bed_probe = r"""
using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using RimMandrake.Ignition;

int fails = 0;
var map = new Map();
var ex = new RimMandrake.FlowWorks.RM_MapComponent_Excavation();
ex.SeedGhostLake();
map.components.Add(ex);

int cleared = FixtureHost.ClearForeignStageBedsForStage(map);
if (cleared <= 0) { Console.WriteLine("FAIL cleared=" + cleared); fails++; }
if (ex.BodyCount() != 0) { Console.WriteLine("FAIL bodies remain=" + ex.BodyCount()); fails++; }
if (ex.NonZeroBeds() != 0) { Console.WriteLine("FAIL bed cells remain=" + ex.NonZeroBeds()); fails++; }
if (ex.BedCellCount() != 0) { Console.WriteLine("FAIL bedCellCount=" + ex.BedCellCount()); fails++; }
if (ex.ClimbBumps != 1) { Console.WriteLine("FAIL ClimbBumps=" + ex.ClimbBumps); fails++; }
if (map.mapDrawer.RegenCalls != 1) { Console.WriteLine("FAIL RegenCalls=" + map.mapDrawer.RegenCalls); fails++; }

// Idempotent on second call (nothing left to clear, no redundant regen)
int cleared2 = FixtureHost.ClearForeignStageBedsForStage(map);
if (cleared2 != 0) { Console.WriteLine("FAIL second call cleared=" + cleared2); fails++; }

// Safe no-op when FlowWorks is absent
var emptyMap = new Map();
if (FixtureHost.ClearForeignStageBedsForStage(emptyMap) != 0) { Console.WriteLine("FAIL emptyMap"); fails++; }
if (FixtureHost.ClearForeignStageBedsForStage(null) != 0) { Console.WriteLine("FAIL null"); fails++; }
return fails == 0 ? 0 : 1;

namespace RimMandrake.FlowWorks
{
    public class FakeStock
    {
        private List<object> bodies = new List<object>();
        private Dictionary<int, int> cellToBody = new Dictionary<int, int>();
        private Dictionary<int, object> byId = new Dictionary<int, object>();
        private bool indexDirty = true;
        public void Seed() { bodies.Add(new object()); cellToBody[148] = 1; byId[1] = bodies[0]; }
        public int Count => bodies.Count + cellToBody.Count + byId.Count;
    }
    public class RM_MapComponent_Excavation
    {
        private FakeStock stock = new FakeStock();
        private byte[] bedGrid = new byte[16];
        private byte[] bedRecord = new byte[16];
        private int bedCellCount = 3;
        private Dictionary<int, object> originalTerrain = new Dictionary<int, object>();
        private Dictionary<int, object> sunkFloor = new Dictionary<int, object>();
        private Dictionary<int, int> pondMudSince = new Dictionary<int, int>();
        private Dictionary<int, int> detachedBedCells = new Dictionary<int, int>();
        public int ClimbBumps;
        public void SeedGhostLake()
        {
            stock.Seed();
            bedGrid[1] = 2; bedGrid[2] = 2; bedGrid[3] = 2;
            bedRecord[1] = 2; bedRecord[2] = 2; bedRecord[3] = 2;
            originalTerrain[1] = "WaterShallow";
            sunkFloor[2] = "Soil";
            pondMudSince[3] = 100;
            detachedBedCells[1] = 1;
        }
        public void BumpClimbGeneration() { ClimbBumps++; }
        public int BodyCount() => stock.Count + originalTerrain.Count + sunkFloor.Count + pondMudSince.Count + detachedBedCells.Count;
        public int NonZeroBeds()
        {
            int n = 0;
            for (int i = 0; i < bedGrid.Length; i++) if (bedGrid[i] != 0 || bedRecord[i] != 0) n++;
            return n;
        }
        public int BedCellCount() => bedCellCount;
    }
}

namespace RimMandrake.Ignition
{
    public class MapDrawer { public int RegenCalls; public void RegenerateEverythingNow() { RegenCalls++; } }
    public class Map { public List<object> components = new List<object>(); public MapDrawer mapDrawer = new MapDrawer(); }
    public static class FixtureHost
    {
        METHOD_BODY
    }
}
""".replace("METHOD_BODY", method(fixtures_cs, bed_sig))
        check("clear_foreign_stage_beds_cs_wipes_ghost_lake_beds_and_regenerates_mesh", run_cs(bed_probe), "C# bed probe failed")


def check_walk_stage_declares_fires_and_smoky_sky_and_rebuilds_past_dec12():
    """walk_look_arrival_1 (2026-12-16): Ignition's walk_stage.json still pointed at the Dec 12 multi-map save
    (map 0 had 17 hostiles/lords/threats) and declared neither its intentional walk fires nor RM_SmokySky."""
    import site_watch as SW
    cfg = WS.load_config("Ignition")
    check("ignition_walk_save_bumped_past_dec12_dirty_save",
          cfg.get("save") not in (
              "IGNITION_0.2.0_WALK_REBUILT_20261212_071901",
              "IGNITION_0.2.0_WALK_REBUILT_20261216_R9",
              "IGNITION_0.2.0_WALK_REBUILT_20261216_R10",
          ),
          repr(cfg.get("save")))
    decl = cfg.get("declared") or []
    check("ignition_walk_stage_declares_fire_and_smoky_sky_only",
          SW.check_declared(decl) == []
          and any(d.get("kind") == "fire" for d in decl)
          and any(d.get("kind") == "condition" and d.get("def") == "RM_SmokySky" for d in decl)
          and all(d.get("kind") == "fire" or (d.get("kind") == "condition" and d.get("def") == "RM_SmokySky")
                  for d in decl)
          and not any(d.get("def") == "WeatherController" for d in decl)
          and not any(d.get("kind") in SW.HOSTILE_KINDS or d.get("kind") in ("lord", "threat") for d in decl),
          repr(decl))
    reading = {
        "at": 1.0, "trigger": "walk_stage capture", "tick": 604, "source": SW.CENSUS_TOOL,
        "storyteller": True, "queued": 0, "calm": False, "unread": [],
        "maps": [
            {"id": 0, "index": 0, "current": False, "hostiles": [], "hostilesTotal": 0, "lords": [], "threats": [],
             "colonists": [], "fires": 0, "fireCells": [], "conditions": []},
            {"id": 1, "index": 1, "current": True, "hostiles": [], "hostilesTotal": 0, "lords": [], "threats": [],
             "colonists": [], "fires": 64, "fireCells": ["125,105"],
             "conditions": [{"def": "RM_SmokySky", "forcedWeather": False}]},
        ],
    }
    res = SW.judge([reading], list(SW.WALK_DECLARED) + list(decl))
    check("ignition_clean_walk_reading_is_quiet_with_declared",
          res["state"] == SW.QUIET and not res["breaches"],
          repr(res))
    bad_wc = dict(reading, maps=[reading["maps"][0], dict(reading["maps"][1], conditions=[
        {"def": "RM_SmokySky", "forcedWeather": False}, {"def": "WeatherController", "forcedWeather": False}])])
    res_wc = SW.judge([bad_wc], list(SW.WALK_DECLARED) + list(decl))
    check("ignition_walk_still_breaches_on_weather_controller",
          res_wc["state"] == SW.BREACH and any("WeatherController" in str(b) for b in res_wc["breaches"]),
          repr(res_wc))


def check_walk_dense_stage_verifies_site_census():
    """walk_dense_stage must verify via jawa/site_census that both map 0 (green room) and map 1 (stage) are quiet
    before returning 0, refusing any leftover hostile, dormant, fogged, lord, threat, fire, or foreign condition."""
    import walk_dense_stage as WDS

    class CensusBridge(FakeBridge):
        def __init__(self, census_reply):
            super().__init__([{"success": True, "state": {"programState": "Entry", "longEventPending": False}}])
            self.census_reply = census_reply

        def call(self, tool, args=None, check=True):
            if tool == "jawa/site_census":
                self.calls.append((tool, dict(args or {})))
                return dict(self.census_reply)
            return super().call(tool, args, check=check)

    clean = {
        "success": True, "ticksGame": 100, "storyteller": True, "queued": 0, "calm": False, "readErrors": [],
        "maps": [
            {"id": 0, "index": 0, "current": False, "hostiles": [], "hostilesTotal": 0, "lords": [], "threats": [],
             "colonists": [], "fires": 0, "fireCells": [], "conditions": []},
            {"id": 1, "index": 1, "current": True, "hostiles": [], "hostilesTotal": 0, "lords": [], "threats": [],
             "colonists": [], "fires": 0, "fireCells": [], "conditions": []},
        ],
    }
    fb_ok = CensusBridge(clean)
    with patch.object(SM, "connect", return_value=fb_ok), patch.object(SM, "make", return_value=0):
        rc_ok = WDS.main(["--game", "ArchSmall"])
    check("walk_dense_stage_checks_site_census_and_passes_quiet",
          rc_ok == 0 and any(t == "jawa/site_census" for t, _ in fb_ok.calls),
          (rc_ok, fb_ok.calls))

    dirty = dict(clean, maps=[
        dict(clean["maps"][0], threats=[{"id": "Hive39082", "def": "Hive", "faction": "Insect", "x": 188, "z": 203,
                                         "spawner": True}]),
        clean["maps"][1],
    ])
    fb_bad = CensusBridge(dirty)
    out = io.StringIO()
    with patch.object(SM, "connect", return_value=fb_bad), patch.object(SM, "make", return_value=0), \
         redirect_stdout(out):
        rc_bad = WDS.main(["--game", "ArchSmall"])
    check("walk_dense_stage_refuses_dirty_map0_from_site_census",
          rc_bad == 1 and "Hive39082" in out.getvalue(),
          (rc_bad, out.getvalue()))

    def run(reply):
        said = io.StringIO()
        with patch.object(SM, "connect", return_value=CensusBridge(reply)), patch.object(SM, "make", return_value=0), \
             redirect_stdout(said):
            rc = WDS.main(["--game", "ArchSmall"])
        return rc, said.getvalue()

    rc1, said1 = run(dict(clean, maps=[
        clean["maps"][0],
        dict(clean["maps"][1], conditions=[{"def": "WindyGameCondition", "forcedWeather": False}]),
    ]))
    check("walk_dense_stage_refuses_dirty_stage_map1_from_site_census",
          rc1 == 1 and "WindyGameCondition" in said1, (rc1, said1))
    for name, reply in (("failed", {"success": False, "message": "census did not answer"}),
                        ("partly_unread", dict(clean, readErrors=["map 1 conditions: NullReferenceException"]))):
        rc2, said2 = run(reply)
        check("walk_dense_stage_could_not_look_on_%s_census" % name,
              rc2 == 2 and "COULD NOT LOOK:" in said2, (rc2, said2))


def check_walk_turn_north_declares_and_releases_calm_before_early_save():
    """walk_turn_north must declare its intentional fires and RM_SmokySky for scene.open, and dense.run's early-look
    save hook must release calm before rimworld/save_game (so WeatherController is not saved into IGNITION_0.1.0_WALK)
    and reassert calm (clear=False) afterward even if save_game raises."""
    import site_watch as SW
    import walk_turn_north as WTN
    decl = getattr(WTN, "DECLARED", None)
    check("walk_turn_north_declares_fire_and_smoky_sky",
          isinstance(decl, (list, tuple)) and SW.check_declared(decl) == []
          and any(d.get("kind") == "fire" for d in decl)
          and any(d.get("kind") == "condition" and d.get("def") == "RM_SmokySky" for d in decl),
          repr(decl))

    # Exercise dense._keep_early_look (or dense.run's keep helper) with both success and failing save_game.
    calls = []

    class FakeS:
        def __init__(self, fail_save=False):
            self.fail_save = fail_save

        def raw(self, tool, **kw):
            calls.append((tool, dict(kw)))
            if tool == "rimworld/save_game" and self.fail_save:
                raise RuntimeError("disk full")
            return {"success": True}

    kept = {}
    ok_fn = getattr(dense, "save_early_look", None)
    check("dense_exposes_save_early_look_helper", callable(ok_fn), repr(ok_fn))
    if callable(ok_fn):
        ok_fn(FakeS(False), {"tick": 600, "save": "IGNITION_0.1.0_WALK"}, 600, kept, has_calm=True)
        check("early_look_releases_calm_saves_then_reasserts_without_clear",
              calls == [
                  ("jawa/quiet_site", {"action": "release"}),
                  ("rimworld/save_game", {"saveName": "IGNITION_0.1.0_WALK"}),
                  ("jawa/quiet_site", {"action": "reassert", "clear": False}),
              ] and kept == {"save": "IGNITION_0.1.0_WALK", "tick": 600},
              (calls, kept))
        calls.clear()
        kept_err = {}
        ok_fn(FakeS(True), {"tick": 600, "save": "IGNITION_0.1.0_WALK"}, 600, kept_err, has_calm=True)
        check("early_look_reasserts_calm_even_if_save_fails",
              calls == [
                  ("jawa/quiet_site", {"action": "release"}),
                  ("rimworld/save_game", {"saveName": "IGNITION_0.1.0_WALK"}),
                  ("jawa/quiet_site", {"action": "reassert", "clear": False}),
              ] and "disk full" in str(kept_err.get("error")),
              (calls, kept_err))


    import scene
    with tempfile.TemporaryDirectory(prefix="ign_early_look_") as folder:
        s = FakeS()
        s.run_dir = folder
        clock = SimpleNamespace(log=[], rate={"ticks": 600, "seconds": 1})

        def collect(session, members, margin=None, at_tick=None):
            if at_tick:
                at_tick(WTN.EARLY_LOOK["tick"])
            return {}, clock

        calls.clear()
        with (patch.object(dense, "member_modules", return_value=[]),
              patch.object(dense, "_contract_of", return_value=("walk fixture", [])),
              patch.object(dense.K, "standard_contract", return_value={}),
              patch.object(dense, "collect_all", side_effect=collect),
              patch.object(dense, "finish"),
              patch.object(dense, "PROGRESS", dense.PROGRESS),
              patch.object(scene, "plant", return_value=None),
              patch.object(scene, "open", return_value=nullcontext(s)),
              patch.object(scene, "judge", return_value={"outcome": "SUCCESS"})):
            try:
                dense.run(WTN)
            except SystemExit as e:
                rc = e.code
            else:
                rc = None
        saved = json.loads(Path(folder, "readings.json").read_text(encoding="utf-8"))
        check("walk_run_saves_early_look_through_collection_hook",
              rc == 0 and calls == [
                  ("jawa/quiet_site", {"action": "release"}),
                  ("rimworld/save_game", {"saveName": WTN.EARLY_LOOK["save"]}),
                  ("jawa/quiet_site", {"action": "reassert", "clear": False}),
              ] and saved["early_look"] == WTN.EARLY_LOOK, (rc, calls, saved["early_look"]))


def main():
    check_walk_stage_config()
    check_walk_dense_stage_module()
    check_despawn_undestroyables()
    check_stays_green_stale_save_still_refused()
    check_walk_stage_declares_fires_and_smoky_sky_and_rebuilds_past_dec12()
    check_walk_dense_stage_verifies_site_census()
    check_walk_turn_north_declares_and_releases_calm_before_early_save()
    bad = [n for n, ok in RESULTS if not ok]
    print("selftest_walk_dense_stage: %s (%d of %d)" % (
        "FAIL" if bad else "PASS", len(RESULTS) - len(bad), len(RESULTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
