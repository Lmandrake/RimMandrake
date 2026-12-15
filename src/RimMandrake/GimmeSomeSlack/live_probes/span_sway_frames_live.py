#!/usr/bin/env python3
"""Gimme Some Slack: a standing power span's sway, read live frame by frame (RIMMANDRAKE_GIMME_SOME_SLACK_REGRESSION_HE_SAW_2026_12_15).

His words, 7:23 AM PST 2026-12-15, on the walk save with Ignition loaded: "Augh! The beautiful power line swaying you
used to have is stuttery too!" The offline instrument is Source/SelfTest/SpanSwayFrameChecks.cs; this reads the game.

On the running game (any list; Ignition loaded or not, the probe says which), on open soil at AX0, AZ0 of
validation_aerial.py: two Industrial masts 10 cells apart east-west, linked; wire sway Always (CPU); clear weather; speed
1. Then:
  wind    - the probe `ignitionwind` read as fast as the bridge answers for about 4 s of game time: Ignition's wind at the
            map centre, the tick, the last span's lean (a stepped wind shows as runs of equal values, changing every 15
            ticks);
  frames  - jawa/frame_burst: N consecutive rendered frames around the span at speed 1, each with its frameCount, real
            delta time and tick;
  reading - per consecutive pair of frames, the mean absolute change of the pixels in the crop. held: the share of pairs
            with no change; jump: the largest change over the median change. fps from the frames' delta times.

    python3 src/RimMandrake/GimmeSomeSlack/live_probes/span_sway_frames_live.py --out-win 'D:\\...\\before' --label before

Writes <out>/span_sway_live.json beside the frames; prints one JSON line. Exit 0 when the frames and readings were taken,
2 when they could not be (the line says why).
"""
import argparse
import json
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import validation as V  # noqa: E402
import validation_aerial as VA  # noqa: E402


def wsl_path(win):
    """D:\\x\\y -> /mnt/d/x/y (this script may run in WSL against a Windows game)."""
    if len(win) > 2 and win[1] == ":":
        return "/mnt/%s/%s" % (win[0].lower(), win[3:].replace("\\", "/"))
    return win


def pixel_changes(files):
    from PIL import Image, ImageChops, ImageStat
    imgs = [Image.open(f).convert("L") for f in files]
    out = []
    for a, b in zip(imgs, imgs[1:]):
        out.append(ImageStat.Stat(ImageChops.difference(a, b)).mean[0])
    return out


def analyse(out_dir):
    """The readings of a capture: pixel change per consecutive pair, fps, ticks, Ignition's wind steps."""
    res = json.load(open(os.path.join(out_dir, "span_sway_live.json")))
    ch = pixel_changes([os.path.join(out_dir, f) for f in res["files"]])
    med = statistics.median(ch) if ch else float("nan")
    frames = (res.get("burst") or {}).get("frames") or []
    dts = [f.get("deltaTime") for f in frames if f.get("deltaTime")]
    winds = res.get("wind") or []
    tw = [(w.get("ticksGame"), w.get("vx"), w.get("vz")) for w in winds if w.get("ticksGame") is not None]
    steps = [t for (t, x, z), (t0, x0, z0) in zip(tw[1:], tw) if (x, z) != (x0, z0)]
    res["reading"] = {
        "pairs": len(ch),
        "held_share": sum(1 for c in ch if c < 1e-6) / len(ch) if ch else None,
        "median_change": med,
        "max_change": max(ch) if ch else None,
        "jump_over_median": (max(ch) / med) if ch and med > 0 else None,
        "fps": (len(dts) / sum(dts)) if dts else None,
        "frames_with_no_tick": sum(1 for f in frames if f.get("ticksThisFrame") == 0),
        "consecutive": (res.get("burst") or {}).get("consecutive"),
        "ignition_wind_available": any(w.get("available") for w in winds),
        "wind_reads": len(winds),
        "wind_ticks_read": len({t for t, _x, _z in tw}),
        "wind_change_ticks": steps[:40],
        "changes": ch,
    }
    with open(os.path.join(out_dir, "span_sway_live.json"), "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({k: v for k, v in res["reading"].items() if k != "changes"}))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-win", required=True, help="absolute Windows folder for the frames")
    ap.add_argument("--label", default="")
    ap.add_argument("--frames", type=int, default=120)
    ap.add_argument("--no-stage", action="store_true", help="read the span already staged")
    ap.add_argument("--analyse", action="store_true", help="read the frames already captured in --out-win (WSL or Windows)")
    a = ap.parse_args(argv)
    if a.analyse:
        return analyse(a.out_win if os.name == "nt" else wsl_path(a.out_win))
    B = VA.A()
    res = {"label": a.label, "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    p1, p2 = (VA.AX0 + 2, VA.AZ0), (VA.AX0 + 12, VA.AZ0)
    if not a.no_stage:
        site = (VA.AX0 - 2, VA.AZ0 - 6, 18, 12)
        B.ap("defaults")
        B.ap("set:autoLink=false")
        B.ap("set:wireWorkIsJob=false")
        B.ap("set:sway=CPU")
        B.call("jawa/weather_set", weather="Clear", lockWeather=True)
        B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % site, categories="All")
        B.call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % site)
        B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % site)
        B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % site)
        B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [p1, p2]), faction="player")
        B.call("jawa/map_commit")
        B.ticks(4)
        ab = VA.anchors_by_pos(B.ap("census"))
        if p1 not in ab or p2 not in ab:
            print(json.dumps({"error": "masts not staged", "anchors": sorted(ab)}))
            return 2
        B.ap("link:%d,%d" % (ab[p1]["id"], ab[p2]["id"]))
        B.ticks(6)
    V.frame_fit(B, (p1[0] - 1, p1[1] - 2, 13, 6))
    B.call("rimworld/set_time_speed", speed=1)
    time.sleep(1.0)  # wait-for: speed 1 to settle into steady frames before the wind reads and the burst
    winds = []
    t_end = time.time() + 4.0
    while time.time() < t_end:
        r = B.ap("ignitionwind")
        winds.append({k: r.get(k) for k in ("ticksGame", "available", "vx", "vz", "calm", "lastSpanLean", "swayClock", "vanillaWind")})
    res["wind"] = winds
    fb = B.call("jawa/frame_burst", folder=a.out_win, frames=a.frames, w=900, h=420, timeoutMs=60000)
    B.call("rimworld/set_time_speed", speed=0)
    res["burst"] = {k: fb.get(k) for k in ("success", "folder", "consecutive", "crop", "screen", "frames")}
    res["files"] = [os.path.basename(f.replace("\\", "/")) for f in (fb.get("files") or [])]
    out_dir = a.out_win if os.name == "nt" else wsl_path(a.out_win)
    if not fb.get("success") or len(res["files"]) < 3:
        res["error"] = "frame_burst gave %d files: %s" % (len(res["files"]), fb.get("message") or fb.get("error"))
        print(json.dumps(res)[:2000])
        return 2
    with open(os.path.join(out_dir, "span_sway_live.json"), "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({"captured": len(res["files"]), "wind_reads": len(winds), "out": out_dir}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
