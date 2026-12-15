#!/usr/bin/env python3
"""selftest_gss_standing.py -- the promises of northstar/standing.py on a fake bridge (no game).

  use   loads GSS_STAND_<scene>, reads the contract's stages and skips the build
  use   a save that lacks a stage, or a refused load, writes STANDING_<scene> UNMEASURED/SITE and raises; never builds
  make  builds, frames the camera on the contract rect, then saves GSS_STAND_<scene>
  make  a build that misses what the contract names is FAIL/HARNESS and saves nothing
  unset builds and saves nothing (the old path)
  every scene that calls standing.stand(...) in scene_rows.py and validation_aerial.py, and gravship_scene.py's STAND, has a
  keeper contract, and every contract is such a scene
Run: python3 src/RimMandrake/GimmeSomeSlack/northstar/selftest_gss_standing.py   (exit 0 = every promise holds)
"""
import contextlib
import io
import os
import re
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import standing  # noqa: E402


class FakeB:
    def __init__(self, things, load_ok=True):
        self.things, self.load_ok, self.calls = dict(things), load_ok, []

    def call(self, tool, **kw):
        self.calls.append((tool, kw))
        if tool == "jawa/list_things":
            return {"success": True, "things": [{"id": i} for i in range(self.things.get(kw["defName"], 0))]}
        if tool == "rimworld/load_game_ready":
            return {"success": self.load_ok}
        return {"success": True}

    def ticks(self, n):
        self.calls.append(("ticks", n))


class FakeV:
    saved = True

    @staticmethod
    def row(rows, rid, status, cls, detail):
        rows.append({"id": rid, "status": status, "class": cls, "detail": detail})

    def _wait_saved(self, name):
        return self.saved


def full(scene):
    return {s["def"]: s.get("count", 1) for s in standing.contract(scene)["stages"]}


def tools(B):
    return [c[0] for c in B.calls]


def main():
    fails = []

    def check(name, ok, detail=""):
        print("%-4s %s %s" % ("PASS" if ok else "FAIL", name, detail))
        if not ok:
            fails.append(name)

    built = []
    B, rows = FakeB(full("switch_light")), []
    got = standing.begin(B, FakeV(), rows, "switch_light", lambda: built.append(1), m=standing.USE)
    settle = ("ticks", standing.SETTLE_TICKS)
    check("use_settles_one_aerial_sweep_after_the_load", "rimworld/load_game_ready" in tools(B)
          and settle in B.calls and tools(B).index("rimworld/load_game_ready") < B.calls.index(settle)
          and standing.SETTLE_TICKS > 250, B.calls)
    check("use_loads_and_skips_the_build", got == "loaded" and not built and "rimworld/load_game_ready" in tools(B) and not rows,
          (got, built, rows))

    lack = full("switch_light")
    lack["PowerSwitch"] = 0
    B, rows = FakeB(lack), []
    try:
        standing.begin(B, FakeV(), rows, "switch_light", lambda: built.append(1), m=standing.USE)
        raised = False
    except standing.NotStanding:
        raised = True
    check("use_without_its_stage_is_unmeasured_site", raised and not built and rows and rows[0]["status"] == "UNMEASURED"
          and rows[0]["class"] == "SITE" and "PowerSwitch" in str(rows[0]["detail"]), rows)

    B, rows = FakeB(full("switch_light"), load_ok=False), []
    check("use_refused_load_is_false_via_stand", standing.stand(B, FakeV(), rows, "switch_light", lambda: built.append(1),
                                                                 m=standing.USE) is False and rows and not built, rows)

    B, rows, order = FakeB(full("shock_floor")), [], []
    V = FakeV()
    with tempfile.TemporaryDirectory() as V.SAVES:
        path = os.path.join(V.SAVES, "GSS_STAND_shock_floor.rws")
        with open(path, "wb") as f:
            f.write(b"old")
        for refused in (True, False):
            bridge, failures = FakeB(full("shock_floor")), []

            def stale(tool, **kw):
                if tool == "rimworld/save_game":
                    return {"success": not refused}
                return FakeB.call(bridge, tool, **kw)

            bridge.call = stale
            result = standing.stand(bridge, V, failures, "shock_floor", lambda: None, m=standing.MAKE)
            check("make_rejects_" + ("refused_save" if refused else "unchanged_file"),
                  result is False and failures and failures[0]["status"] == "UNMEASURED"
                  and failures[0]["class"] == "HARNESS", (result, failures))

        def save(tool, **kw):
            if tool == "rimworld/save_game":
                with open(path, "wb") as f:
                    f.write(b"new stage")
            return FakeB.call(B, tool, **kw)

        B.call = save
        got = standing.begin(B, V, rows, "shock_floor", lambda: order.append("build"), m=standing.MAKE)
    t = tools(B)
    check("make_builds_frames_then_saves", got == "made" and order == ["build"] and "rimworld/save_game" in t
          and t.index("rimworld/frame_cell_rect") < t.index("rimworld/save_game")
          and dict(B.calls[t.index("rimworld/save_game")][1]) == {"saveName": "GSS_STAND_shock_floor"}, t)

    B, rows = FakeB({}), []
    try:
        standing.begin(B, FakeV(), rows, "shock_floor", lambda: None, m=standing.MAKE)
        raised = False
    except standing.NotStanding:
        raised = True
    check("make_short_of_the_contract_saves_nothing", raised and "rimworld/save_game" not in tools(B)
          and rows and rows[0]["status"] == "FAIL", rows)

    B, rows, order = FakeB({}), [], []
    got = standing.begin(B, FakeV(), rows, "shock_floor", lambda: order.append("build"), m="")
    check("unset_builds_and_saves_nothing", got == "built" and order == ["build"] and tools(B) == [], tools(B))

    sys.path.insert(0, os.path.dirname(HERE))
    from live_probes import cord_entry_pump_live as pump
    bridge = FakeB({}, load_ok=False)

    def pump_call(tool, **kw):
        if tool == "jawa/running_mods":
            return {"packageIds": ["mandrake.rm.gimmesomeslack", "mandrake.rm.flowworks"]}
        return FakeB.call(bridge, tool, **kw)

    bridge.call = pump_call
    with patch.object(pump.V, "Bridge", return_value=bridge), patch.dict(os.environ), contextlib.redirect_stdout(io.StringIO()):
        rc = pump.main(["--standing"])
    check("pump_refused_load_leaves_open_map_alone", rc == 3 and "rimworld/load_game_ready" in tools(bridge)
          and "jawa/destroy_batch" not in tools(bridge), tools(bridge))

    called = set()
    for f in ("scene_rows.py", os.path.join("..", "validation_aerial.py")):
        called |= set(re.findall(r'stand\(B, V, rows, "([a-z_]+)"', open(os.path.join(HERE, f), encoding="utf-8").read()))
    called |= set(re.findall(r'^STAND = "GSS_STAND_([a-z_]+)"', open(os.path.join(HERE, "gravship_scene.py"), encoding="utf-8").read(), re.M))
    called |= set(re.findall(r'standing\.stand\(B, V, srows, "([a-z_]+)"', open(os.path.join(HERE, "..", "live_probes", "cord_entry_pump_live.py"), encoding="utf-8").read()))
    import json
    declared = set(json.load(open(standing.CONTRACTS, encoding="utf-8"))["scenes"])
    check("every_standing_scene_has_a_contract_and_back", called and called == declared,
          {"no contract": sorted(called - declared), "no caller": sorted(declared - called)})
    print("selftest_gss_standing: %s" % ("FAIL " + ", ".join(fails) if fails else "PASS"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
