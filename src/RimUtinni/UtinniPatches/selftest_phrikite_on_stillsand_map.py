"""selftest_phrikite_on_stillsand_map.py -- chain phrikite_on_stillsand_map (RIMMANDRAKE_PROVE_DOONIUM_PHRIKITE_ON_THEIR_OWN_MAPS_FOREST_SAYS_ZERO,
ASTEROID_DESERT_ORES_1 A3), driven offline on a hand-made bridge. Readings: a fresh RM_Stillsand map whose probe reads
allowed=True enabled=True cells>0 is PASS; cells=0 (or allowed=False) there is FAIL; a map of another biome, a reused map,
the setting off or a probe that did not read the map is UNMEASURED. The tile pick takes a native Stillsand tile first and
sets the biome only when it must; only free, dry, hilly tiles; the map is always dropped and home made current."""
import contextlib
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.abspath(os.path.join(HERE, "..", "..", "RimMandrake", "Utils"))
if UTILS not in sys.path:
    sys.path.insert(0, UTILS)
FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


TILES = [{"tile": 0, "biome": "TemperateForest", "hilliness": "Flat", "waterCovered": False},
         {"tile": 1, "biome": "Ocean", "hilliness": "Flat", "waterCovered": True},
         {"tile": 2, "biome": "AridShrubland", "hilliness": "LargeHills", "waterCovered": False},
         {"tile": 3, "biome": "TemperateForest", "hilliness": "SmallHills", "waterCovered": False},
         {"tile": 4, "biome": "RM_Stillsand", "hilliness": "Flat", "waterCovered": False}]


class FakeT:
    def __init__(self, v, probe="allowed=True enabled=True biome=RM_Stillsand cells=14", tiles=TILES, taken=(), gen=None, occupancy_failed=False):
        self.v, self.probe, self.tiles, self.taken, self.gen = v, probe, tiles, set(taken), gen
        self.occupancy_failed = occupancy_failed
        self.session, self.upstream_failed, self.calls, self.rows, self.current = object(), False, [], {}, 0

    def _guard(self):
        return not self.upstream_failed

    def screenshot(self, *a, **k):
        return None

    @contextlib.contextmanager
    def component(self, name, **kw):
        try:
            yield
            self.rows[name] = "PASS"
        except self.v.RowDone:
            self.rows[name] = "ROWDONE"
        except self.v.ExpectationFailed as e:
            self.rows[name] = ("UNMEASURED" if str(e).startswith("UNMEASURED") else "FAIL", str(e))
            self.upstream_failed = True

    def bridge_call(self, tool, **kw):
        self.calls.append((tool, kw))
        if tool == "jawa/map_info":
            return {"success": True, "mapId": 0}
        if tool == "jawa/world_tile_get":
            a, b = (int(x) for x in kw["range"].split("-"))
            return {"success": True, "tiles": [w for w in self.tiles if a <= w["tile"] <= b]}
        if tool == "jawa/world_objects_get":
            if self.occupancy_failed:
                return {"success": False, "message": "world objects unavailable"}
            want = set(int(x) for x in kw["tiles"].split(","))
            return {"success": True, "objects": [{"tile": x} for x in sorted(want & self.taken)]}
        if tool == "jawa/world_tile_map_generate":
            if self.gen is not None:
                return self.gen
            native = [w for w in self.tiles if w["tile"] == kw["tile"]][0]["biome"]
            return {"success": True, "biome": kw.get("biome") or native, "wasAlreadyGenerated": False,
                    "mapId": 77, "mapIndex": 2}
        if tool == "jawa/set_current_map":
            self.current = kw["mapId"]
            return {"success": True}
        if tool == "jawa/static_call":
            return {"success": True, "result": self.probe}
        if tool == "jawa/map_drop":
            return {"success": True}
        return {}


def run(v, **kw):
    t = FakeT(v, **kw)
    v.phrikite_on_stillsand_map(t)
    return t


def gen_call(t):
    return [kw for tool, kw in t.calls if tool == "jawa/world_tile_map_generate"]


def main():
    spec = importlib.util.spec_from_file_location("up_v", os.path.join(HERE, "validation.py"))
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    row = "phrikite_lumps_on_generated_stillsand"

    t = run(v, tiles=TILES + [{"tile": 5, "biome": "RM_Stillsand", "hilliness": "SmallHills", "waterCovered": False}])
    check("phrikite cells on a fresh Stillsand map PASS", t.rows.get(row) == "PASS", t.rows)
    g = gen_call(t)
    check("a native hilly Stillsand tile is used with no biome write", g and g[0]["tile"] == 5 and "biome" not in g[0], g)
    check("the map is dropped and home is current",
          [kw for tool, kw in t.calls if tool == "jawa/map_drop"] == [{"mapIndex": 2, "notifyPlayer": False}] and t.current == 0)
    t = run(v)
    g = gen_call(t)
    check("no native hilly Stillsand tile: the rockiest free land tile gets the biome write",
          g and g[0]["tile"] == 2 and g[0].get("biome") == "RM_Stillsand", g)
    t = run(v, occupancy_failed=True)
    check("a failed occupancy lookup leaves the tile unverified and does not generate",
          t.rows.get(row, ("",))[0] == "UNMEASURED" and not gen_call(t), t.rows)

    t = run(v, taken=(2,))
    g = gen_call(t)
    check("a tile with a world object is never used", g and g[0]["tile"] == 3, g)
    t = run(v, probe="allowed=True enabled=True biome=RM_Stillsand cells=0")
    check("cells=0 on a fresh Stillsand map is FAIL", t.rows.get(row, ("",))[0] == "FAIL", t.rows)
    check("a FAIL still drops the map", any(tool == "jawa/map_drop" for tool, _ in t.calls))
    t = run(v, probe="allowed=False enabled=True biome=RM_Stillsand cells=0")
    check("the GenStep refusing its own biome is FAIL", t.rows.get(row, ("",))[0] == "FAIL", t.rows)
    for name, kw in (("the setting off", {"probe": "allowed=True enabled=False biome=RM_Stillsand cells=0"}),
                     ("a probe of another map", {"probe": "allowed=False enabled=True biome=TemperateForest cells=0"}),
                     ("a probe with no answer", {"probe": "no map"}),
                     ("a reused map", {"gen": {"success": True, "biome": "RM_Stillsand", "wasAlreadyGenerated": True,
                                               "mapId": 3, "mapIndex": 1}}),
                     ("a map of another biome", {"gen": {"success": True, "biome": "AridShrubland", "wasAlreadyGenerated": False,
                                                         "mapId": 3, "mapIndex": 1}}),
                     ("a refused generation", {"gen": {"success": False, "message": "x"}}),
                     ("no free hilly land", {"tiles": TILES[:2]})):
        t = run(v, **kw)
        got = t.rows.get(row)
        check("%s is UNMEASURED" % name, isinstance(got, tuple) and got[0] == "UNMEASURED", got)
    t = run(v, gen={"success": True, "biome": "RM_Stillsand", "wasAlreadyGenerated": True, "mapId": 3, "mapIndex": 0})
    check("a map this run did not make is never dropped", not any(tool == "jawa/map_drop" for tool, _ in t.calls), t.calls[-3:])
    print("RESULT: %s" % ("PASS" if not FAILS else "FAIL %d" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
