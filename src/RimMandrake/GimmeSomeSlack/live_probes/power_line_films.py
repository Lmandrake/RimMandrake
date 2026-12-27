#!/usr/bin/env python3
"""Gimme Some Slack: films of overhead power lines in the wind, a gale that breaks one, and the frame cost of sixty spans.

His words, 2026-12-27: "in the gale force wind they are barely bouncing and bounce together, which is weird. Somewhere along
the lines we lost the beautiful independent bouncing power lines... too stiff!" and "REALLY high winds should actually
sometimes break the power lines". The offline instruments are Source/SelfTest/SpanMotionChecks.cs and GaleRuleChecks.cs; this
films the game. It needs Ignition on the list (its wind dial is the switch he used) and a map in play.

    python.exe power_line_films.py --out-win 'D:\\...\\now' films             his three masts, wind from the west, at each strength
    python.exe power_line_films.py --out-win 'D:\\...\\now' snap              one live span strains and snaps (by the debug menu)
    python.exe power_line_films.py --out-win 'D:\\...\\now' gale --minutes 3  a gale over 24 spans at speed 3: what the rule itself takes
    python.exe power_line_films.py --out-win 'D:\\...\\now' cost              what one drawing pass of sixty spans takes in a gale, and with sway off
    python.exe power_line_films.py --out-win 'D:\\...\\now' card              the information card's words for each mast

Each film is a folder of consecutive frames (jawa/frame_burst) beside film.json (each frame's tick and real time). Exit 0 when
what was asked was taken, 2 when it could not be (the line says why).
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import validation as V  # noqa: E402
import validation_aerial as VA  # noqa: E402

X, Z = VA.AX0 + 10, VA.AZ0
HIS_MASTS = [(X, Z + 9), (X, Z), (X - 6, Z - 7)]            # his picture: a span down the screen, then one slanting to the south-west
SITE = (X - 22, Z - 22, 46, 46)
WINDS = [("calm", 0.0), ("light", 1.5), ("breeze", 3.0), ("storm", 9.0), ("gale", 18.0)]      # Ignition's own words and strengths
DIAL = "RimMandrake.Ignition.RM_WindDebugActions"


def wsl_path(win):
    return "/mnt/%s/%s" % (win[0].lower(), win[3:].replace("\\", "/")) if os.name != "nt" and win[1:2] == ":" else win


def dial(B, strength, frm=270):
    r = B.call("jawa/static_call", type=DIAL, method="DialNow", args="%s %s" % (strength, frm))
    if not r.get("success"):
        raise RuntimeError("the wind could not be dialled: %s" % r)
    return r.get("result")


def look(B, rect):
    """The camera close on the rect: all the way in, then out until the rect fits."""
    B.call("rimworld/set_camera_zoom", rootSize=11)
    V.frame_fit(B, rect, pad=0)


def stage(B, masts, links, battery=None):
    """Bare soil, the masts, their wires (and a charged battery beside one, so the line is live)."""
    B.ap("defaults")
    B.ap("set:autoLink=false")
    B.ap("set:wireWorkIsJob=false")
    B.ap("set:sway=CPU")
    B.call("jawa/weather_set", weather="Clear", lockWeather=True)
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % SITE, categories="All")
    B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % SITE)
    B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % SITE)
    B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % SITE)
    B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", masts), faction="player")
    if battery:
        B.call("jawa/build_batch", ops="Battery:%d,%d,0" % battery, faction="player")
    B.call("jawa/map_commit")
    B.ticks(6)
    ab = VA.anchors_by_pos(B.ap("census"))
    lost = [m for m in masts if m not in ab]
    if lost:
        raise RuntimeError("masts not staged: %s" % lost)
    for a, b in links:
        B.ap("link:%d,%d" % (ab[a]["id"], ab[b]["id"]))
    if battery:
        for t in B.call("jawa/list_things", defName="Battery", rect="%d,%d,%d,%d" % SITE, limit=4).get("things") or []:
            r = B.call("jawa/battery_set", thing=t["id"], mode="setPct", value=1.0)
            if not (r.get("storedEnergyAfter") or 0) > 0:
                raise RuntimeError("the battery was not charged, so the line is dead and throws no sparks: %s" % str(r)[:300])
    B.ticks(6)
    return ab


def film(B, out, name, frames, w, h, fps, speed=1):
    B.call("jawa/clear_ui", all=True)
    B.call("jawa/static_call", type="UnityEngine.Application", method="set_targetFrameRate", args=str(fps))
    B.call("rimworld/set_time_speed", speed=speed)
    time.sleep(1.5)  # wait-for: the speed to settle into steady frames before the burst
    folder = out + "\\" + name
    fb = B.call("jawa/frame_burst", folder=folder, frames=frames, w=w, h=h, timeoutMs=120000)
    B.call("rimworld/set_time_speed", speed=0)
    if not fb.get("success"):
        raise RuntimeError("frame_burst: %s" % (fb.get("message") or fb.get("error") or fb))
    fr = fb.get("frames") or []
    sec = sum(f.get("deltaTime") or 0 for f in fr)
    rec = {"name": name, "frames": len(fr), "seconds": round(sec, 2), "fps": round(len(fr) / sec, 1) if sec else None, "ticks": (fr[-1]["ticksGame"] - fr[0]["ticksGame"]) if fr else None,
           "screen": fb.get("screen"), "crop": fb.get("crop"), "probe": B.ap("ignitionwind")}
    with open(os.path.join(wsl_path(folder), "film.json"), "w") as f:
        json.dump(dict(rec, each=fr), f)
    print(json.dumps(rec))
    return rec


def films(B, a):
    stage(B, HIS_MASTS, list(zip(HIS_MASTS, HIS_MASTS[1:])))
    look(B, (X - 7, Z - 8, 9, 20))
    for name, s in WINDS:
        if a.only and name not in a.only.split(","):
            continue
        dial(B, s)
        B.ticks(600)            # ten seconds: the followed wind has arrived
        film(B, a.out_win, name, a.frames, a.w, a.h, a.fps)


def snap(B, a):
    masts = HIS_MASTS
    ab = stage(B, masts, list(zip(masts, masts[1:])), battery=(X + 1, Z + 9))
    look(B, (X - 7, Z - 4, 9, 20))            # the pole the wire goes at stands well inside the picture
    dial(B, 18.0)
    B.ticks(600)
    r = B.call("rimworld/execute_debug_action", path="Actions\\T: Snap a power line (click its mast)", x=masts[0][0], z=masts[0][1])   # his way: the debug menu
    g = B.ap("gale")
    print(json.dumps({"debug_action": r.get("success") or r, "gale": g}, default=str)[:900])
    if sorted((g.get("strainA"), g.get("strainB"))) != sorted((ab[masts[0]]["id"], ab[masts[1]]["id"])):
        raise RuntimeError("the debug action began no strain on the first span")
    for i in range(3):
        film(B, a.out_win, "snap_%d" % i, a.frames, a.w, a.h, a.fps)
    g, c = B.ap("gale"), B.ap("census")
    print(json.dumps({"gale": g, "fallenCords": c.get("fallenCords"), "letters": B.call("rimworld/list_messages", limit=3)}, default=str)[:1500])


def grid(n):
    """n spans of nine cells in rows across the site, wind across them."""
    masts, links, x0, z0 = [], [], SITE[0] + 2, SITE[1] + 2
    row = 0
    while len(links) < n:
        line = [(x0 + (row % 2) * 2 + 10 * i, z0 + row * 3) for i in range(5)]
        line = [p for p in line if p[0] < SITE[0] + SITE[2] - 1]
        masts += line
        links += list(zip(line, line[1:]))
        row += 1
        if z0 + row * 3 >= SITE[1] + SITE[3]:
            break
    return masts, links[:n]


def cost(B, a):
    masts, links = grid(60)
    stage(B, masts, links)
    look(B, SITE)
    dial(B, 18.0, 180)
    B.ticks(600)
    out = {}
    for name, mode in (("sway", "CPU"), ("off", "Off")):
        B.ap("set:sway=" + mode)
        B.ap("drawcost:200")                                       # the first passes pay for the compiler
        out[name] = [B.ap("drawcost:300").get("ms") for _ in range(5)]
    B.ap("set:sway=CPU")
    c = B.ap("census")
    out["spans"] = {"linked": len(links), "spanDraws": c.get("spanDraws"), "swayDraws": c.get("swayDraws")}
    print(json.dumps(out))
    with open(os.path.join(wsl_path(a.out_win), "cost.json"), "w") as f:
        json.dump(out, f, indent=1)


def gale(B, a):
    masts, links = grid(24)
    stage(B, masts, links)
    look(B, SITE)
    reads = []
    for name, s, minutes in (("storm", 9.0, a.minutes / 3.0), ("gale", 18.0, a.minutes)):
        dial(B, s, 180)
        t0 = time.time()
        B.call("rimworld/set_time_speed", speed=3)
        while time.time() - t0 < minutes * 60:
            time.sleep(5)  # wait-for: the minutes of gale asked for on the command line
        B.call("rimworld/set_time_speed", speed=0)
        g = B.ap("gale")
        g.pop("words", None)
        reads.append(dict(g, wind_word=name, tick=B.ap("ignitionwind").get("ticksGame"), fallen=B.ap("census").get("fallenCords")))
        print(json.dumps(reads[-1]))
    with open(os.path.join(wsl_path(a.out_win), "gale.json"), "w") as f:
        json.dump(reads, f, indent=1)


def card(B, a):
    # long across the wind; short; one behind a wall to its west
    masts = [(X - 14, Z + 8), (X - 14, Z - 8), (X, Z + 2), (X, Z - 2), (X + 12, Z + 8), (X + 12, Z - 8)]
    ab = stage(B, masts, [(masts[0], masts[1]), (masts[2], masts[3]), (masts[4], masts[5])])
    B.call("jawa/build_batch", ops=";".join("Wall:%d,%d,0" % (X + 9, z) for z in range(Z - 9, Z + 10)), faction="player", stuff="Steel")
    B.call("jawa/map_commit")
    dial(B, 18.0)
    B.ticks(60)
    g = B.ap("gale")
    print(json.dumps({"words": {w["id"]: w["words"] for w in g.get("words") or []}, "ids": {str(m): ab[m]["id"] for m in masts}}))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["films", "snap", "gale", "cost", "card"])
    ap.add_argument("--out-win", required=True, help="absolute Windows folder for the frames")
    ap.add_argument("--only", help="films: these winds only, comma-separated")
    ap.add_argument("--frames", type=int, default=240)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--w", type=int, default=480)
    ap.add_argument("--h", type=int, default=1000)
    ap.add_argument("--later", type=int, default=0, help="let this many ticks pass first (a fresh map starts at dawn: 9000 is full day)")
    ap.add_argument("--minutes", type=float, default=3.0)
    a = ap.parse_args(argv)
    os.makedirs(wsl_path(a.out_win), exist_ok=True)
    B = VA.A()
    try:
        if a.later:
            B.ticks(a.later)
        {"films": films, "snap": snap, "gale": gale, "cost": cost, "card": card}[a.what](B, a)
    except RuntimeError as e:
        print(json.dumps({"error": str(e)}))
        return 2
    finally:
        B.call("jawa/static_call", type="UnityEngine.Application", method="set_targetFrameRate", args="60")
    return 0


if __name__ == "__main__":
    sys.exit(main())
