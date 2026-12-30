"""Live check: a cord under an impassable building with no power wears no wall plate (RIMMANDRAKE_GIMME_SOME_SLACK_DRAWS_A_WALL_PLATE_WHERE_A;
the user, ArchBig, 2026-12-29: "What is that dark black thing coming out of a hole in the center of this image at S10?").

Kind A (deterministic). Needs a game on a list with Gimme Some Slack and FlowWorks (tier `gimmesomeslack_flowworks`), the bridge held.

CLAIM   a wall plate stands only on a real wall and a rock hole only on rock; under a tank or a vent a cord goes out of sight,
        and it follows its conduits all the way under (the shots: no cut end shows beside the tank's art).
STAGE   on a cleared, unroofed soil rect at the scene origin, six runs, each from its own battery:
        tank_across   north under a 2x2 liquid tank and on to a heater        tank_end     north, ending under a tank that is built AFTER the
        tank_along    east under the length of a tank and on to a heater                   cords were laid (the one-cell patch, not the scan)
        vent          north under a vent and on                               wall, rock   the controls: through steel wall, through granite
READ    the rect census (GimmeSomeSlackProbe "rect:"): the stub nodes beside each building, by kind.
SUCCESS tanks and vent: `stub_cover` only, 2 (1 where the run ends). CONTROL wall: 2 `stub_wall`; rock: 2 `stub_rock`; else APPARATUS FAULT.
FORBID  a GimmeSomeSlack error in the log during the run.
END     the stage stays on the map (pass --clear to destroy it).

    python.exe src/RimMandrake/GimmeSomeSlack/live_probes/cord_under_tank_live.py --out <json> --shots <Windows folder> [--fresh-map] [--clear]
exit 0 SUCCESS, 1 MOD FAILURE, 3 APPARATUS FAULT or COULD NOT LOOK.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import validation as V  # noqa: E402

X, Z = 150, 150
SITE = (X - 3, Z - 3, 40, 24)
TANK = "RM_LiquidTank"
# name: (battery cell, conduit cells, [(def, cell)], heater cell or None, buried cells, stub kind wanted, count wanted)
COL = {"tank_across": X + 2, "tank_end": X + 9, "wall": X + 16, "rock": X + 23, "vent": X + 30}


def up(x, n):
    return [(x, Z + 2 + k) for k in range(n)]


def footprint(x, z):
    """RM_LiquidTank is 2x2; its art is one cell high, in the middle."""
    return [(x + i, z + j) for i in (0, 1) for j in (0, 1)]


def stations():
    b = Z + 6
    s = {}
    for name, x in COL.items():
        over = {"tank_across": [(TANK, (x, b))], "tank_end": [(TANK, (x, b))], "wall": [("Wall", (x + d, b)) for d in range(-2, 3)],
                "rock": [("Granite", (x + d, b)) for d in range(-2, 3)], "vent": [("Vent", (x, b))]}[name]
        ends = name == "tank_end"
        s[name] = {"battery": (x, Z), "run": up(x, 5 if ends else 9), "over": over, "heater": None if ends else (x, Z + 11),
                   "body": footprint(x, b) if name.startswith("tank") else [(x, b)], "want": {"wall": "stub_wall", "rock": "stub_rock"}.get(name, "stub_cover"), "n": 1 if ends else 2}
    s["tank_along"] = {"battery": (X + 1, Z + 15), "run": [(X + 2 + k, Z + 15) for k in range(10)], "over": [(TANK, (X + 6, Z + 15))],
                       "heater": (X + 12, Z + 15), "body": footprint(X + 6, Z + 15), "want": "stub_cover", "n": 2}
    return s


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--shots")
    ap.add_argument("--fresh-map", action="store_true")
    ap.add_argument("--clear", action="store_true")
    a = ap.parse_args(argv)
    B = V.Bridge()
    rec = {"item": "RIMMANDRAKE_GIMME_SOME_SLACK_DRAWS_A_WALL_PLATE_WHERE_A", "started": time.strftime("%Y-%m-%dT%H:%M:%S")}

    def finish(outcome, why, rc):
        rec["outcome"], rec["why"] = outcome, why
        s = json.dumps(rec, indent=1, sort_keys=True, default=str)
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f:
                f.write(s)
        print(s[-3500:])
        print("OUTCOME %s" % outcome)
        return rc

    if a.fresh_map:
        B.call("rimworld/start_debug_game_ready", readiness="mapData", pauseIfNeeded=True, timeoutMs=280000)
        from await_lifecycle import await_lifecycle  # noqa: E402
        lc = await_lifecycle(B.call, "map_ready", 180, poll_s=2.0)
        if not lc.ok:
            return finish("COULD NOT LOOK", "no fresh map: %s" % lc.reason, 3)
    rm = B.call("jawa/running_mods", assembly="RimMandrakeGimmeSomeSlack", details=False)
    rec["running"] = sorted(p.lower() for p in rm.get("packageIds") or [])
    rec["assembly"] = {k: v for k, v in rm.items() if k != "packageIds"}
    lack = {"mandrake.rm.gimmesomeslack", "mandrake.rm.flowworks"} - set(rec["running"])
    if lack:
        return finish("COULD NOT LOOK", "the list lacks %s" % sorted(lack), 3)
    seq0 = max([x.get("Sequence", 0) for x in B.call("rimbridge/list_logs", limit=500, minimumLevel="warning").get("logs") or []] or [0])
    r4 = "%d,%d,%d,%d" % SITE
    B.call("jawa/destroy_batch", rects=r4, categories="All")
    B.call("jawa/set_terrain_batch", ops="Concrete:" + r4)
    B.call("jawa/set_fog", action="unfog", rect=r4)
    B.call("jawa/set_roof_batch", ops="None:" + r4)
    S = stations()
    built = rec["built"] = {}

    def build(key, defname, cells, stuff=None):
        kw = {"stuff": stuff} if stuff else {}
        r = B.call("jawa/build_batch", ops=V.ops(defname, cells), faction="player", wipeExisting=False, **kw)
        built[key] = {"survived": r.get("survived"), "failed": r.get("failed"), "error": r.get("error") or r.get("message")}

    def settle(*, rebuild):
        B.call("jawa/map_commit")
        B.ticks(2)
        if rebuild:
            B.probe("rebuild")
            B.ticks(2)
        time.sleep(1.0)  # wait-for: the frames that redraw the map sections after the rebuild; the shots read them

    for n, s in S.items():
        build(n + ".battery", "Battery", [s["battery"]])
        build(n + ".run", "PowerConduit", s["run"])
        if s["heater"]:
            build(n + ".heater", "Heater", [s["heater"]])
        if n != "tank_end":
            for d in sorted({d for d, _ in s["over"]}):
                build(n + "." + d, d, [c for q, c in s["over"] if q == d], "Steel" if d == "Wall" else None)
    B.call("rimworld/jump_camera_to_cell", x=X + 12, z=Z + 7)
    settle(rebuild=True)
    build("tank_end." + TANK, TANK, [S["tank_end"]["over"][0][1]])
    # Keep the late placement on the incremental path so a missed update stays visible.
    settle(rebuild=False)
    rc = B.probe("rect:%s,200000" % r4)
    if not rc.get("success") or not rc.get("nodes"):
        return finish("COULD NOT LOOK", "the rect census gave no nodes: %s" % str(rc)[:300], 3)
    res = rec["stations"] = {}
    for n, s in S.items():
        near = [q["t"] for q in rc["nodes"] if str(q.get("t")).startswith("stub_")
                and min(abs(q["c"][0] - x) + abs(q["c"][1] - z) for x, z in s["body"]) <= 1]
        res[n] = {"stubs": near, "want": [s["want"]] * s["n"], "ok": near == [s["want"]] * s["n"]}
    rec["snapshot"] = {k: v for k, v in (B.probe("census") or {}).items() if "ismatch" in k or "napshot" in k}
    if a.shots:
        rec["shots"] = {}
        for n, rect in {"tank_across_and_end": (X, Z - 1, 13, 14), "wall_and_rock": (X + 13, Z - 1, 14, 14), "vent": (X + 27, Z - 1, 7, 14),
                        "tank_along": (X, Z + 13, 14, 5), "all": SITE}.items():
            r = B.call("rimworld/screenshot_cell_rect", x=rect[0], z=rect[1], width=rect[2], height=rect[3], paddingCells=0, suppressMessage=True,
                       includeTargets=False, fileName="cord_under_%s_%d" % (n, time.time_ns() // 1000000), outputDirectory=a.shots,
                       **({} if n == "all" else {"rootSize": 9.0}))
            rec["shots"][n] = r.get("path") or r.get("message")
    if a.clear:
        B.call("jawa/destroy_batch", rects=r4, categories="All")
    logs = B.call("rimbridge/list_logs", limit=500, minimumLevel="warning").get("logs") or []
    rec["gssErrors"] = [x.get("Message", "")[:200] for x in logs if x.get("Sequence", 0) > seq0 and "GimmeSomeSlack" in (x.get("Message", "") + x.get("StackTrace", ""))
                        and (x.get("Level") or "").lower() in ("error", "exception")]
    if not (res["wall"]["ok"] and res["rock"]["ok"]):
        return finish("APPARATUS FAULT", "a control does not wear its plate or hole: wall %s, rock %s" % (res["wall"], res["rock"]), 3)
    bad = ["%s: %s" % (n, r) for n, r in res.items() if not r["ok"]] + rec["gssErrors"]
    return finish("MOD FAILURE" if bad else "SUCCESS", "; ".join(bad), 1 if bad else 0)


if __name__ == "__main__":
    sys.exit(main())
