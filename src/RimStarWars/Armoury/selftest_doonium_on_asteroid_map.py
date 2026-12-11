"""selftest_doonium_on_asteroid_map.py -- chain doonium_on_asteroid_map (RIMMANDRAKE_PROVE_DOONIUM_PHRIKITE_ON_THEIR_OWN_MAPS_FOREST_SAYS_ZERO,
ASTEROID_DESERT_ORES_1 A2), driven offline on a hand-made bridge. Readings: doonium ore cells > 0 on a fresh AsteroidBasic
doonium asteroid with vacstone > 0 is PASS; ore 0 with vacstone > 0 is FAIL; no vacstone, a wrong map, an old companion
with no preciousResource= or a census that cannot count is UNMEASURED. The chain asks only a FREE Orbit tile, puts the
doonium in the parent before generation, and always drops the map and returns home."""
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


class FakeT:
    """The TestContext surface the chain uses. Row verdicts as modcheck sets them: RowDone ends a row with no verdict,
    an ExpectationFailed whose text starts UNMEASURED is UNMEASURED, any other is FAIL."""

    def __init__(self, v, ore=7, rock=900, gen=None, old_companion=False, taken=(0,), pool=("MineableGold", "RSW_MineableDoonium")):
        self.v, self.ore, self.rock, self.gen, self.old = v, ore, rock, gen, old_companion
        self.taken, self.pool = set(taken), list(pool)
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
        if tool == "jawa/get_defs":
            return {"success": True, "foundCount": 1, "defs": [{"fields": {"preciousResources": self.pool}}]}
        if tool == "jawa/map_info":
            return {"success": True, "mapId": 0}
        if tool == "jawa/world_layers":
            return {"success": True, "layers": [{"def": "Surface", "tilesCount": 10000}, {"def": "Orbit", "tilesCount": 600}]}
        if tool == "jawa/world_tile_map_generate":
            if kw.get("dryRun"):
                d = {"success": True, "dryRun": True, "parentCreated": kw["tile"] not in self.taken,
                     "wasAlreadyGenerated": False}
                if not self.old:
                    d["preciousResource"] = kw.get("preciousResource")
                return d
            if self.gen is not None:
                return self.gen
            return {"success": True, "mapGenerator": "AsteroidBasic", "preciousResource": kw.get("preciousResource"),
                    "mapId": 41, "mapIndex": 1, "wasAlreadyGenerated": False}
        if tool == "jawa/set_current_map":
            self.current = kw["mapId"]
            return {"success": True}
        if tool == "jawa/list_things":
            n = {"Vacstone": self.rock, "RSW_MineableDoonium": self.ore}.get(kw["defName"])
            if n is None:
                return {"success": True, "scanned": 0}
            return {"success": True, "scanned": 5000, "countMatched": n}
        if tool == "jawa/map_drop":
            return {"success": True}
        return {}


def run(v, **kw):
    t = FakeT(v, **kw)
    v.doonium_on_asteroid_map(t)
    return t


def main():
    spec = importlib.util.spec_from_file_location("arm_v", os.path.join(HERE, "validation.py"))
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    row = "doonium_ore_on_generated_asteroid"

    t = run(v)
    check("doonium ore on a fresh doonium asteroid PASSes", t.rows.get(row) == "PASS", t.rows)
    check("the draw pool row PASSes when the pool carries doonium", t.rows.get("doonium_in_asteroid_draw_pool") == "PASS", t.rows)
    gens = [kw for tool, kw in t.calls if tool == "jawa/world_tile_map_generate" and not kw.get("dryRun")]
    check("one asteroid generated, on Orbit, AsteroidBasic, doonium precious",
          len(gens) == 1 and gens[0].get("layer") == "Orbit" and gens[0].get("suggestedMapParent") == "AsteroidBasic"
          and gens[0].get("preciousResource") == "RSW_MineableDoonium", gens)
    check("a tile with a standing parent is never used", gens and gens[0]["tile"] not in (0,), gens)
    drops = [kw for tool, kw in t.calls if tool == "jawa/map_drop"]
    check("the asteroid map is dropped, home is current", drops == [{"mapIndex": 1, "notifyPlayer": False}] and t.current == 0,
          (drops, t.current))

    t = run(v, taken=set(range(600)) - {1})
    gens = [kw for tool, kw in t.calls if tool == "jawa/world_tile_map_generate" and not kw.get("dryRun")]
    check("finds the only free Orbit tile between stride positions",
          t.rows.get(row) == "PASS" and [g["tile"] for g in gens] == [1], (t.rows, gens))

    t = run(v, ore=0)
    check("ore 0 on a seen asteroid is FAIL", isinstance(t.rows.get(row), tuple) and t.rows[row][0] == "FAIL", t.rows)
    check("a FAIL still drops the map", any(tool == "jawa/map_drop" for tool, _ in t.calls), t.calls[-3:])
    t = run(v, pool=("MineableGold",))
    check("a draw pool without doonium is FAIL", t.rows.get("doonium_in_asteroid_draw_pool", ("",))[0] == "FAIL", t.rows)
    for name, kw in (("no vacstone (no asteroid seen)", {"rock": 0}),
                     ("a census that cannot count", {"rock": None}),
                     ("a map of another generator", {"gen": {"success": True, "mapGenerator": "Asteroid",
                                                             "preciousResource": "RSW_MineableDoonium", "mapId": 9, "mapIndex": 1}}),
                     ("a map whose precious resource is gold", {"gen": {"success": True, "mapGenerator": "AsteroidBasic",
                                                                        "preciousResource": "MineableGold", "mapId": 9, "mapIndex": 1}}),
                     ("an old companion with no preciousResource=", {"old_companion": True}),
                     ("no free Orbit tile", {"taken": set(range(600))})):
        t = run(v, **kw)
        got = t.rows.get(row)
        check("%s is UNMEASURED" % name, isinstance(got, tuple) and got[0] == "UNMEASURED", got)
        check("%s: no ore count is reported as a verdict" % name, got != "PASS", got)
    t = run(v, gen={"success": True, "mapGenerator": "AsteroidBasic", "preciousResource": "MineableGold", "mapId": 9, "mapIndex": 1})
    check("a wrong map is dropped too", any(tool == "jawa/map_drop" for tool, _ in t.calls), t.calls[-3:])
    check("pure reading: PASS needs both counts > 0",
          [v.doonium_reading({"success": True, "mapGenerator": "AsteroidBasic", "preciousResource": "RSW_MineableDoonium"}, r, o)[0]
           for r, o in ((5, 3), (5, 0), (0, 3), (None, 3))] == ["PASS", "FAIL", "UNMEASURED", "UNMEASURED"])
    t = run(v, gen={"success": True, "mapGenerator": "AsteroidBasic", "preciousResource": "RSW_MineableDoonium",
                    "wasAlreadyGenerated": True, "mapId": 9, "mapIndex": 0})
    check("a reused map is UNMEASURED", t.rows.get("doonium_ore_on_generated_asteroid", ("",))[0] == "UNMEASURED", t.rows)
    check("a map this run did not make is never dropped", not any(tool == "jawa/map_drop" for tool, _ in t.calls), t.calls[-3:])
    print("RESULT: %s" % ("PASS" if not FAILS else "FAIL %d" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
