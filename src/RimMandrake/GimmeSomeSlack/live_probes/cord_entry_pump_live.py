"""Live check of Gimme Some Slack's cord-entry contract on FlowWorks' pump (item
RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE; his FlowWorks walk of 2026-11-29, pasted_image_10: a cord ran
straight up into the pump's south flange).

Kind A (deterministic). Needs a game on a list with Gimme Some Slack and FlowWorks (tier `flowworks`), the bridge held.

CLAIM   a power cord meets a declared pipe device (RM_LiquidPump, CordEntryMode.Corners) at a corner of its footprint, never
        on a cell-edge midpoint (a pipe port): both when the conduit run goes on UNDER the pump (the walk's case) and when
        the pump is fed by a conduit beside it.
STAGE   on a cleared, unroofed soil rect at the scene origin: a charged battery, a straight conduit run east from it,
        pump U built over a cell of that run, a one-cell branch north to pump B beside its end, and the CONTROL: a vanilla
        Heater (no declaration) over a cell of the same run.
READ    the rect census (GimmeSomeSlackProbe "rect:", stride 1): every polyline end within 0.6 cell of a device footprint;
        its entry point = where it crosses into the footprint (the last vertex outside before the first inside one, or
        the end itself). The node list: device stubs in the device's neighbour cells. The declared defs
        (CordEntryRegistry.CornerDefs).
        INSIDE the footprint (owner, walk of 0.3.0 station 47, 2026-12-01: "NO change at all"; the first fix moved only the
        edge crossing, and the cord then ran along the cell's edge and up a pipe arm to the middle): the least distance from
        the part of each polyline inside the footprint to a pipe arm (the 0.3 cell inward of each port midpoint).
SUCCESS each pump has >= 1 entry, every entry <= 0.2 cell from a footprint corner and >= 0.35 from every port midpoint,
        no cord inside its footprint nearer than 0.1 cell to a pipe arm, and no device stub beside it; RM_LiquidPump is in
        CornerDefs.
CONTROL the Heater has >= 1 entry < 0.2 from a port midpoint (a device stub on its face) AND a cord inside its footprint
        nearer than 0.1 to an arm line: both readings can see the fault; if either cannot, the run is APPARATUS FAULT,
        never a pass.
FORBID  an exception from GimmeSomeSlack in the warning log during the run.
END     the rect is destroyed.

    python.exe src/RimMandrake/GimmeSomeSlack/live_probes/cord_entry_pump_live.py [--fresh-map] [--out <json>] [--origin X,Z]
exit 0 SUCCESS, 1 MOD FAILURE, 3 APPARATUS FAULT or COULD NOT LOOK.
"""
import argparse
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.dirname(HERE)
sys.path.insert(0, MOD)
import validation as V  # noqa: E402

REGISTRY = "RimMandrake.GimmeSomeSlack.CordEntryRegistry"


def ports(fp):
    x0, z0, w, h = fp
    o = [(x0 + i + 0.5, z0) for i in range(w)] + [(x0 + i + 0.5, z0 + h) for i in range(w)]
    o += [(x0, z0 + j + 0.5) for j in range(h)] + [(x0 + w, z0 + j + 0.5) for j in range(h)]
    return o


def corners(fp):
    x0, z0, w, h = fp
    return [(x0 + i, z0 + j) for i in range(w + 1) for j in range(h + 1) if i in (0, w) or j in (0, h)]


def outside(fp, p):
    x0, z0, w, h = fp
    return max(x0 - p[0], p[0] - (x0 + w), z0 - p[1], p[1] - (z0 + h))


def entries(polys, fp):
    """Entry points of every polyline that ends within 0.6 cell of the footprint."""
    out = []
    for poly in polys or []:
        if not poly or len(poly) < 2:
            continue
        for walk in (list(poly), list(reversed(poly))):
            end = walk[-1]
            if outside(fp, end) > 0.6:
                continue
            first_in = next((i for i, p in enumerate(walk) if outside(fp, p) <= 0), None)
            if first_in is None:
                out.append(tuple(end))
            elif first_in > 0:
                out.append(tuple(walk[first_in - 1]))
    return out


ARM_DEPTH, ARM_GAP = 0.3, 0.1


def seg_dist(a, b, c, d):
    """Least distance between segments ab and cd (sampled: both are short)."""
    best = 9.0
    for i in range(13):
        p = (a[0] + (b[0] - a[0]) * i / 12.0, a[1] + (b[1] - a[1]) * i / 12.0)
        for j in range(13):
            q = (c[0] + (d[0] - c[0]) * j / 12.0, c[1] + (d[1] - c[1]) * j / 12.0)
            best = min(best, math.hypot(p[0] - q[0], p[1] - q[1]))
    return best


def arm_gap(polys, fp):
    """Least distance from cord INSIDE the footprint to a pipe arm; None when no cord is inside it."""
    x0, z0, w, h = fp
    cx, cz = x0 + w / 2.0, z0 + h / 2.0
    arms = []
    for p in ports(fp):
        dx, dz = (0, 0)
        if p[1] == z0: dz = 1
        elif p[1] == z0 + h: dz = -1
        elif p[0] == x0: dx = 1
        else: dx = -1
        arms.append((p, (p[0] + dx * ARM_DEPTH, p[1] + dz * ARM_DEPTH)))
    best, at = None, None
    for poly in polys or []:
        for i in range(1, len(poly or [])):
            a, b = poly[i - 1], poly[i]
            if outside(fp, a) > 0 or outside(fp, b) > 0:
                continue
            for c, d in arms:
                g = seg_dist(a, b, c, d)
                if best is None or g < best:
                    best, at = g, [round(a[0], 3), round(a[1], 3)]
    return (None if best is None else round(best, 3)), at


def judge(ent, fp):
    d = []
    for e in ent:
        pg = min(math.hypot(e[0] - p[0], e[1] - p[1]) for p in ports(fp))
        cg = min(math.hypot(e[0] - c[0], e[1] - c[1]) for c in corners(fp))
        d.append({"at": [round(e[0], 3), round(e[1], 3)], "port": round(pg, 3), "corner": round(cg, 3)})
    return d


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--origin", default="150,150")
    ap.add_argument("--fresh-map", action="store_true", help="start a quicktest map first (the game at its main menu)")
    ap.add_argument("--standing", action="store_true", help="load GSS_STAND_cord_entry_pump (the stage built once on the calm "
                    "site) instead of building it (northstar/standing.py); the default origin only")
    ap.add_argument("--make-standing", action="store_true", help="build the stage on the map in hand (the calm site) and save it "
                    "as GSS_STAND_cord_entry_pump")
    a = ap.parse_args(argv)
    if a.standing or a.make_standing:
        os.environ["GSS_STANDING"] = "use" if a.standing else "make"
    X0, Z0 = (int(v) for v in a.origin.split(","))
    B = V.Bridge()
    rec = {"item": "RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE", "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "origin": [X0, Z0]}
    site = (X0 - 2, Z0 - 2, 24, 10)
    bat = (X0, Z0 + 2)
    run = [(x, Z0 + 2) for x in range(X0 + 1, X0 + 17)]
    pump_u, pump_b, heater = (X0 + 5, Z0 + 2), (X0 + 9, Z0 + 4), (X0 + 13, Z0 + 2)
    branch = [(X0 + 9, Z0 + 3)]
    if a.fresh_map:
        B.call("rimworld/start_debug_game_ready", readiness="mapData", pauseIfNeeded=True, timeoutMs=280000)
        from await_lifecycle import await_lifecycle  # noqa: E402
        lc = await_lifecycle(B.call, "map_ready", 180, poll_s=2.0)
        rec["fresh_map"] = {"ok": lc.ok, "why": lc.reason}
        if not lc.ok:
            rec["outcome"] = "COULD NOT LOOK"
            rec["why"] = "no fresh map: %s" % lc.reason
            return finish(rec, a.out, 3)
    rm = B.call("jawa/running_mods", assembly="RimMandrakeGimmeSomeSlack", details=False)
    rec["running"] = sorted(p.lower() for p in rm.get("packageIds") or [])
    need = {"mandrake.rm.gimmesomeslack", "mandrake.rm.flowworks"}
    if not need <= set(rec["running"]):
        rec["outcome"] = "COULD NOT LOOK"
        rec["why"] = "the list lacks %s" % sorted(need - set(rec["running"]))
        return finish(rec, a.out, 3)
    lg0 = B.call("rimbridge/list_logs", limit=500, minimumLevel="warning")
    seq0 = max([x.get("Sequence", 0) for x in lg0.get("logs") or []] or [0])
    sc = B.call("jawa/static_call", type=REGISTRY, method="CornerDefs", args="")
    rec["cornerDefs"] = sc
    sys.path.insert(0, os.path.join(MOD, "northstar"))
    import standing
    if standing.mode() and (X0, Z0) != (150, 150):
        rec["outcome"] = "COULD NOT LOOK"
        rec["why"] = "the standing save holds the stage at the default origin 150,150 only"
        return finish(rec, a.out, 3)
    cleanup = False
    try:
        def stage():
            nonlocal cleanup
            cleanup = True
            B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % site, categories="All")
            B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % site)
            B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % site)
            B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % site)
            built = {}
            built["battery"] = B.call("jawa/build_batch", ops="Battery:%d,%d,0" % bat, faction="player")
            built["conduit"] = B.call("jawa/build_batch", ops=V.ops("PowerConduit", run + branch), faction="player", wipeExisting=False)
            built["pump_u"] = B.call("jawa/build_batch", ops="RM_LiquidPump:%d,%d" % pump_u, faction="player", wipeExisting=False)
            built["pump_b"] = B.call("jawa/build_batch", ops="RM_LiquidPump:%d,%d" % pump_b, faction="player", wipeExisting=False)
            built["heater"] = B.call("jawa/build_batch", ops="Heater:%d,%d" % heater, faction="player", wipeExisting=False)
            rec["built"] = {k: {"survived": v.get("survived"), "failed": v.get("failed")} for k, v in built.items()}
            lt = B.call("jawa/list_things", defName="Battery", limit=20)
            for t in lt.get("things") or []:
                pos = t.get("position") or t.get("pos") or {}
                if (pos.get("x"), pos.get("z")) == bat or len(lt.get("things") or []) == 1:
                    B.call("jawa/battery_set", thing=t.get("id") or t.get("thingId"), mode="setPct", value=1.0)
            B.call("jawa/map_commit")
        srows = []
        rec["standing"] = standing.stand(B, V, srows, "cord_entry_pump", stage)
        if not rec["standing"]:
            rec["outcome"] = "COULD NOT LOOK"
            rec["why"] = "the standing save cannot stand in for the build: %s" % srows
            return finish(rec, a.out, 3)
        cleanup = True
        B.call("rimworld/jump_camera_to_cell", x=X0 + 8, z=Z0 + 3)
        B.ticks(2)
        B.probe("rebuild")
        B.ticks(2)
        time.sleep(1.0)
        rc = B.probe("rect:%d,%d,%d,%d,200000" % site)
        rec["rect_ok"] = bool(rc.get("success"))
        rec["stride"] = rc.get("polyStride")
        polys = rc.get("polylines") or []
        nodes = rc.get("nodes") or []
        rec["polylines"] = len(polys)
        devs = {"pump_u": (pump_u[0], pump_u[1], 1, 1), "pump_b": (pump_b[0], pump_b[1], 1, 1), "heater": (heater[0], heater[1], 1, 1)}
        res = {}
        for k, fp in devs.items():
            near = [n for n in nodes if n.get("t") == "stub_device" and outside(fp, (n["c"][0] + 0.5, n["c"][1] + 0.5)) <= 1.0]
            gap, gap_at = arm_gap(polys, fp)
            res[k] = {"entries": judge(entries(polys, fp), fp), "deviceStubs": len(near), "armGap": gap, "armGapAt": gap_at,
                      "polys": [[[round(q[0], 3), round(q[1], 3)] for q in poly] for poly in polys
                                if poly and min(outside(fp, q) for q in poly) <= 0.6],
                      "nodes": [n for n in nodes if outside(fp, (n["c"][0] + 0.5, n["c"][1] + 0.5)) <= 1.5]}
        rec["devices"] = res
    finally:
        if cleanup:
            B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % site, categories="All")
        lg1 = B.call("rimbridge/list_logs", limit=500, minimumLevel="warning")
        rec["newGssErrors"] = [x.get("Message", "")[:200] for x in lg1.get("logs") or [] if x.get("Sequence", 0) > seq0
                               and "GimmeSomeSlack" in (x.get("Message", "") + x.get("StackTrace", ""))
                               and (x.get("Level") or "").lower() in ("error", "exception")]
    if not rec.get("rect_ok") or str(rec.get("stride")) != "1":
        rec["outcome"] = "COULD NOT LOOK"
        rec["why"] = "rect census failed or stride != 1"
        return finish(rec, a.out, 3)
    ctl = rec["devices"]["heater"]["entries"]
    if not any(e["port"] < 0.2 for e in ctl):
        rec["outcome"] = "APPARATUS FAULT"
        rec["why"] = "the control (an undeclared Heater over conduit) shows no entry on a port midpoint: the reading cannot see the fault"
        return finish(rec, a.out, 3)
    hg = rec["devices"]["heater"]["armGap"]
    if hg is None or hg >= ARM_GAP:
        rec["outcome"] = "APPARATUS FAULT"
        rec["why"] = "the control (an undeclared Heater over conduit) shows no cord on an arm line inside its footprint (gap %s): the inside reading cannot see the fault" % hg
        return finish(rec, a.out, 3)
    bad = []
    for k in ("pump_u", "pump_b"):
        d = rec["devices"][k]
        if not d["entries"]:
            bad.append("%s: no cord entry read" % k)
        for e in d["entries"]:
            if e["corner"] > 0.2 or e["port"] < 0.35:
                bad.append("%s: entry %s is %.2f from a corner, %.2f from a port" % (k, e["at"], e["corner"], e["port"]))
        if d["armGap"] is None:
            bad.append("%s: no cord read inside its footprint" % k)
        elif d["armGap"] < ARM_GAP:
            bad.append("%s: a cord inside its footprint lies %.2f cell from a pipe arm, at %s" % (k, d["armGap"], d["armGapAt"]))
        if d["deviceStubs"]:
            bad.append("%s: %d device stubs beside it" % (k, d["deviceStubs"]))
    if "RM_LiquidPump" not in json.dumps(rec.get("cornerDefs")):
        bad.append("RM_LiquidPump is not in CordEntryRegistry.CornerDefs")
    if rec["newGssErrors"]:
        bad.append("GimmeSomeSlack errors in the log: %s" % rec["newGssErrors"][:3])
    rec["faults"] = bad
    rec["outcome"] = "MOD FAILURE" if bad else "SUCCESS"
    return finish(rec, a.out, 1 if bad else 0)


def finish(rec, out, rc):
    s = json.dumps(rec, indent=1, sort_keys=True)
    if out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(s)
    print(s[-3000:])
    print("OUTCOME %s" % rec.get("outcome"))
    return rc


if __name__ == "__main__":
    sys.exit(main())
