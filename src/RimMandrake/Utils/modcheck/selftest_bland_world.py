"""Offline selftest for modcheck.bland_world against rimdrive.fake.FakeWorld. Every check has a negative control.
Run: python3 selftest_bland_world.py"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.dirname(_HERE))

import bland_world as BW                               # noqa: E402
from rimdrive.fake import FakeWorld, pawn_row, hediff  # noqa: E402

_results = []


def check(name, cond, detail=""):
    _results.append((name, bool(cond)))
    print("%s %s%s" % ("ok  " if cond else "FAIL", name, ("  -- " + detail) if (detail and not cond) else ""))


class S(object):                       # the Session surface bland_world uses
    def __init__(self, w):
        self.w = w

    def call(self, tool, **p):
        return self.w.call(tool, **p)


def dirty():
    w = FakeWorld(pawns=[
        pawn_row("Col1", hediffs=[hediff("Gunshot", "Shoulder")]),
        pawn_row("Col2"), pawn_row("Col3"),
        pawn_row("Raider1", kind="Tribal_Warrior", faction="TribeRough", is_player=False, hostile=True),
        pawn_row("Wolf1", kind="Wolf_Timber", faction=None, is_player=False, intelligence="Animal"),
    ])
    w.add_fire(10, 10)
    w.corpses = [{"id": "Corpse1", "def": "Corpse_Human", "x": 50, "z": 60}]
    w.queue = [{"defName": "RaidEnemy", "fireTick": 99999, "ticksUntilFire": 90000, "index": 0}]
    w.needs["Col2"] = {"Food": 0.05, "Rest": 1.0, "Joy": 1.0, "Mood": 0.5}
    return w


# 1. the world a hazard job leaves behind is NOT bland (the verifier can fail)
s = S(dirty())
probs = BW.assert_world(s)
check("assert_world flags hostiles/wildlife/fire/corpse/queued incident/injury on a dirty world",
      all(any(k in p for p in probs) for k in ("hostiles", "wildlife", "fires", "corpses", "incidents", "Col1")), str(probs))

# 2. reset leaves it provably bland, and says what it did
rep = BW.reset(s)
check("reset() makes the dirty world bland and reads it back", rep["bland"], str(rep["problems"]))
check("reset() actually removed the corpse and the queued incident",
      rep["steps"]["corpses_destroyed"] == 1 and rep["steps"]["incident_queue_cleared"] == 1, str(rep["steps"]))
check("reset() healed the injury and refilled hunger",
      not s.w.pawns["Col1"]["health"]["hediffs"] and s.w.needs["Col2"]["Food"] >= 0.95)

# 3. negative control: a corpse the destroy cannot reach stays reported, never claimed gone
w2 = dirty()
w2._t_jawa_destroy_batch = lambda **k: {"success": False, "message": "refused"}
rep2 = BW.reset(S(w2))
check("control: when destroy_batch refuses, reset() reports the corpse instead of claiming bland",
      (not rep2["bland"]) and any("corpses" in p for p in rep2["problems"]), str(rep2["problems"]))

# 4. feeding touches only LOW colonists
w3 = FakeWorld(pawns=[pawn_row("Col1"), pawn_row("Col2")])
w3.needs["Col1"] = {"Food": 0.9, "Rest": 0.5, "Joy": 0.5, "Mood": 0.5}
w3.needs["Col2"] = {"Food": 0.1, "Rest": 0.5, "Joy": 0.5, "Mood": 0.5}
fed = BW.feed_colonists(S(w3))
check("feed_colonists tops up only the hungry colonist", fed == ["Col2"] and w3.needs["Col1"]["Food"] == 0.9
      and w3.needs["Col2"]["Food"] >= 0.95 and w3.needs["Col2"]["Rest"] == 0.5, str((fed, w3.needs)))

# 5. tile candidate filter keeps the hint first and drops wet/hilly tiles
rows = [{"tile": "1", "hilliness": "Flat", "biome": "Desert", "swampiness": "0", "elevation": "10", "temperature": "20"},
        {"tile": "2", "hilliness": "Mountainous", "biome": "Desert", "swampiness": "0", "elevation": "10", "temperature": "20"},
        {"tile": "4375", "hilliness": "Flat", "biome": "AridShrubland", "swampiness": "0", "elevation": "10", "temperature": "20"},
        {"tile": "3", "hilliness": "Flat", "biome": "Desert", "swampiness": "0.4", "elevation": "10", "temperature": "20"}]
check("candidates(): dry flat tiles only, hint tile first", BW.candidates(rows) == [4375, 1], str(BW.candidates(rows)))

# 6. the naming prompt is not a modal surprise, a real modal still is
import detectors as D                                  # noqa: E402
snap = {"windows": [{"type": "RimWorld.Dialog_NamePlayerSettlement", "forcePause": True, "isDebug": False}]}
check("modal_open ignores the colony-naming prompt", D.modal_open(snap, None, None, {"suppressed": set()}) == [])
snap["windows"].append({"type": "RimWorld.Dialog_MessageBox", "forcePause": True, "isDebug": False})
check("control: modal_open still fires on any other force-pause dialog",
      len(D.modal_open(snap, None, None, {"suppressed": set()})) == 1)

# 7. rimbridge_client drops the late reply of a request that timed out, and still raises on a true desync
import rimbridge_client as RB                          # noqa: E402


class FakeBridge(RB.RimBridge):
    def __init__(self, msgs):
        super().__init__()
        self.msgs = list(msgs)

    def _recv_raw(self):
        return self.msgs.pop(0)


b = FakeBridge([{"type": "response", "id": "late"}, {"type": "response", "id": "want", "result": 1}])
b.abandoned = {"late"}
check("stale reply of an abandoned request is dropped", b._recv_response("want")["id"] == "want" and not b.abandoned)
b2 = FakeBridge([{"type": "response", "id": "stranger"}])
try:
    b2._recv_response("want")
    ok = False
except RB.RimBridgeError:
    ok = True
check("control: an unknown id is still a desync error", ok)

# retile / restore_tile (Miasma/TheRot/... suites declare suite.biome): applied, read back, restored, with controls
w3 = dirty()
s3 = S(w3)
rec = BW.retile(s3, "RM_Miasma", temperature=-5)
check("retile moves the map biome and tile temperature and says what it was",
      w3.map_biome == "RM_Miasma" and rec["biome"] == "FakeBland" and w3.tile_overrides[4375]["temperature"] == -5, str(rec))
check("reset() restores a pending retile (a crashed suite cannot leak its biome)",
      BW.reset(s3)["steps"].get("tile_restored") == "ok" and w3.map_biome == "FakeBland")
w4 = dirty()
w4._t_jawa_world_tile_set = lambda **k: {"success": True}      # claims success, changes nothing
try:
    BW.retile(S(w4), "RM_Miasma")
    ok = False
except BW.BlandWorldError:
    ok = True
check("control: a retile that does not read back raises (UNMEASURED, never trusted)", ok)
# BLUEDESERT_FLORA_PLANT_REFUSAL_1: a temperature retile must null the tile's lazy min/max caches, or cold-only plants
# keep being judged against the old warm climate; the restore resets them again; a reset that does not verify raises.
w5 = dirty()
rec5 = BW.retile(S(w5), "RM_BlueDesert", temperature=-5)
check("a temperature retile resets the tile's temperature caches (none left stale)",
      w5.cache_resets == [4375] and not w5.stale_temp_cache, str(getattr(w5, "cache_resets", None)))
check("restore_tile resets the caches again after putting the temperature back",
      BW.restore_tile(S(w5), rec5) == [] and w5.cache_resets == [4375, 4375] and not w5.stale_temp_cache)
w6 = dirty()
BW.retile(S(w6), "RM_Miasma")
check("control: a biome-only retile leaves the temperature caches alone", not getattr(w6, "cache_resets", None))
BW.restore_tile(S(w6), None)
w7 = dirty()
w7._t_jawa_world_tile_cache_reset = lambda **k: {"success": False, "verifiedNull": False, "message": "no field"}
try:
    BW.retile(S(w7), "RM_BlueDesert", temperature=-5)
    ok = False
except BW.BlandWorldError:
    ok = True
check("control: a cache reset that does not verify null raises (UNMEASURED, never trusted)", ok)
BW._PENDING = None

# paint_pond / restore_pond (BELT_WATER_HARNESS_1): painted, read back, restored; controls for a lying paint and a stale pending pond
class TerrainSession(object):
    """Just the terrain tools, over a dict grid (FakeWorld has none). lie=True claims success and paints nothing."""
    def __init__(self, lie=False):
        self.grid, self.lie, self.calls = {}, lie, []

    def _cells(self, ops):
        out = []
        for tok in ops.split(";"):
            name, _, coord = tok.rpartition(":") if ":" in tok else ("", "", tok)
            n = [int(v) for v in coord.split(",")]
            w, h = (n[2], n[3]) if len(n) > 3 else (1, 1)
            out += [(name, (n[0] + i, n[1] + j)) for i in range(w) for j in range(h)]
        return out

    def call(self, tool, **p):
        self.calls.append(tool)
        if tool == "jawa/map_info":
            return {"success": True, "sizeX": 250, "sizeZ": 250}
        if tool == "jawa/get_terrain_batch":
            ops = ";".join("%s:%d,%d,1,1" % (self.grid.get(c, "Soil"), c[0], c[1]) for _n, c in self._cells(p["rects"]))
            return {"success": True, "ops": ops}
        if tool == "jawa/set_terrain_batch":
            if not self.lie:
                for name, c in self._cells(p["ops"]):
                    self.grid[c] = name
            return {"success": True, "cellsChanged": 1, "cellsFailedVerify": 0}
        return {"success": True}


ts = TerrainSession()
rec = BW.paint_pond(ts)
check("paint_pond paints and reads back a w x h pond near the centre",
      rec["painted"] == 81 and sum(1 for t in ts.grid.values() if t == "WaterShallow") == 81 and rec["x"] == 139, str(rec))
check("restore_pond puts the original terrain back and proves it",
      BW.restore_pond(ts) == [] and all(t == "Soil" for t in ts.grid.values()) and BW._PENDING_POND is None)
BW.paint_pond(ts)
check("a painted pond stays pending until restored (reset() and the runner restore it after a crashed suite)",
      BW._PENDING_POND is not None and BW.restore_pond(ts) == [])
tl = TerrainSession(lie=True)
try:
    BW.paint_pond(tl)
    ok = False
except BW.BlandWorldError:
    ok = True
check("control: a paint that does not read back raises (UNMEASURED, never trusted)", ok)
BW._PENDING_POND = None

# TESTENV_HIVES_HARDEN_RIVER_MAP_SQUATTERS: reset() (river_site.py's last step) also clears hives / spawners
class HiveWorld(FakeWorld):
    def __init__(self, **kw):
        FakeWorld.__init__(self, **kw)
        self.structs = [{"id": "Hive1", "def": "Hive", "dormant": True}, {"id": "GlowPod1", "def": "GlowPod"}]

    def _t_jawa_quiet_site(self, action="status", clearThreats=False, **_):
        if action == "apply" and clearThreats:
            self.structs = []
        return {"success": True, "threats": list(self.structs), "removed": [], "errors": [],
                "threatsAfter": len(self.structs), "kept": 0, "lettersUnsentAfter": 0}


hw = HiveWorld(pawns=[pawn_row("Col1"), pawn_row("Col2"), pawn_row("Col3")])
rep = BW.reset(S(hw))
check("reset() clears the dormant hive + glow pod (river_site map squatters)", not hw.structs and rep["bland"],
      "%s %s" % (hw.structs, rep["problems"]))
hw2 = HiveWorld(pawns=[pawn_row("Col1")])
hw2._t_jawa_quiet_site = lambda **kw: {"success": True, "threats": [1], "threatsAfter": 1, "lettersUnsentAfter": 0}
rep = BW.reset(S(hw2))
check("control: a hive that survives the clear makes reset() NOT bland", not rep["bland"], str(rep["problems"]))

bad = [n for n, c in _results if not c]
print("%d/%d passed" % (len(_results) - len(bad), len(_results)))
sys.exit(1 if bad else 0)
