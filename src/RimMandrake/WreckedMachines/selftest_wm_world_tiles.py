#!/usr/bin/env python3
"""The world-map scenes of WreckedMachines find their tiles on a whole world, offline with a fake bridge.

The dangers (WreckedMachines range rehearsal, 2026-12-12):
- validation._tiles read one page of jawa/world_mutators_get (5000 of 119904 tiles, 3 ruin tiles), so
  sc_ruin_holds_wrecks read UNMEASURED "no unused ruin tile left in this world" on a world with about 70 of them.
- the caravan's away map of sc_caravan_wreck_home lay on the first free tile in world order, a world away from home, and
  the caravan had not come home after 10 days. validation._near_tiles walks the engine's neighbour rings from home.
Exit 0 both hold; 1 one fails.
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import rmpaths  # noqa: E402

spec = importlib.util.spec_from_file_location("wm_validation_tiles", os.path.join(HERE, "validation.py"))
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)

FAILS = []


def ok(cond, what):
    print("%s  %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


class World(object):
    """A line of N tiles, each with neighbours i-1 and i+1; a ruin every RUIN_EVERY tiles from FIRST_RUIN; every tile land
    and settleable but those in `water`."""

    def __init__(self, n=120000, first_ruin=6000, ruin_every=1500, water=()):
        self.n, self.first, self.every, self.water = n, first_ruin, ruin_every, set(water)
        self.calls = []
        self.generated_tile = None
        self.current_tile = None

    def ruin(self, i):
        return i >= self.first and (i - self.first) % self.every == 0

    def __call__(self, tool, **a):
        self.calls.append(tool)
        if tool == "jawa/world_mutators_get":
            ids = self._ids(a)
            if a.get("onlyWithMutators"):
                ids = [i for i in ids if self.ruin(i)]
            limit = int(a.get("limit") or 100)
            rows = [{"tile": i, "mutators": [{"def": V.RUINS_MUTATOR}] if self.ruin(i) else []} for i in ids[:limit]]
            return {"tiles": rows, "count": len(rows), "limitHit": len(ids) > limit}
        if tool == "jawa/tile_settleable":
            return {"tiles": [{"tile": int(i), "settleable": int(i) not in self.water} for i in a["tiles"].split(",") if i]}
        if tool == "jawa/world_tile_get":
            return {"tiles": [{"tile": i, "waterCovered": i in self.water} for i in self._ids(a)]}
        if tool == "jawa/world_neighbors":
            local = rmpaths.rm_str("scratch", "world_neighbors", os.path.basename(a["path"].replace("\\", "/")))
            os.makedirs(os.path.dirname(local), exist_ok=True)
            with open(local, "w", encoding="utf-8") as f:
                f.write("tile,n0,n1\n")
                for i in range(self.n):
                    f.write("%d,%d,%d\n" % (i, i - 1 if i else -1, i + 1 if i + 1 < self.n else -1))
            return {"success": True}
        if tool == "jawa/world_tile_map_generate":
            self.generated_tile = a["tile"]
            return {"success": True}
        if tool == "jawa/set_current_map":
            if a["mapId"] == -1:
                return {"success": False, "details": {"loadedMaps": [{"mapId": 1, "tile": self.generated_tile}]}}
            assert a["mapId"] == 1
            self.current_tile = self.generated_tile
            return {"success": True}
        if tool == "jawa/map_info":
            return {"tile": self.current_tile}
        raise AssertionError("unexpected tool " + tool)

    def _ids(self, a):
        if a.get("tiles"):
            return [int(x) for x in a["tiles"].split(",") if x]
        lo, hi = (int(x) for x in a["range"].split("-"))
        return list(range(lo, min(hi, self.n - 1) + 1))


class T(object):
    def __init__(self, world):
        self.bridge_call = world

    def _guard(self):
        return True


def t_ruins_past_the_first_page():
    w = World()
    t = T(w)
    ruins = V._tiles(t, True)
    ok(len(ruins) >= V.RUIN_MAPS * 2 and all(w.ruin(i) for i in ruins),
       "ruin tiles past the first page of the world are found (%d found, want >= %d)" % (len(ruins), V.RUIN_MAPS * 2))
    ok(all(not w.ruin(i) for i in V._tiles(t, False)), "ruin-free tiles hold no ruin")


def t_near_tiles_nearest_first():
    w = World(n=2000, first_ruin=1010, ruin_every=7, water={1001, 999})
    t = T(w)
    near = V._near_tiles(t, 1000, False)
    ok(near[:4] == [998, 1002, 997, 1003], "the nearest land tiles without a ruin come first, water left out: %s" % near[:6])
    ok(all(abs(i - 1000) <= V.NEAR_RINGS for i in near), "no tile lies beyond NEAR_RINGS rings")
    ok(V._near_tiles(t, 1000, True) == [1010], "with ruin=True only the ruin tile within the rings: %s" % V._near_tiles(t, 1000, True))

    V._gen_map(t, ruin=False, near=1000)
    ok(w.generated_tile == 998, "the away map generates on the nearest eligible tile: %s (want 998)" % w.generated_tile)


def main():
    t_ruins_past_the_first_page()
    t_near_tiles_nearest_first()
    print("%s: %d fault(s)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
