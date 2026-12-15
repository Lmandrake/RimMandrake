#!/usr/bin/env python3
"""selftest_ember_moves_smoothly.py -- T_EMBER_MOVES_SMOOTHLY: a drawn ember moves smoothly and reads as glowing orange.

The danger (the user's look at Ignition in a live game, 2026-12-15, S20261215T152105Z-5756): "I can already see the
cinders look bad. They are jerky little glowing dots with white tails that lurch and stutter forward. Bad design."
Then his look of 11:00 AM PST 2026-12-15 approved the mock-ups of ember_mockup.py ("Those are superb!"): orange body,
yellow-white core, smooth wander, no jump between ticks. The look is RM_EmberShow (Source/Kernel/RM_EmberShow.cs), drawn by
RM_IgnitionDraw.EmberGlow from RM_EmberShow.Frame.

The check drives the real kernel and show (Source/Kernel/*.cs) frame by frame: a lit campfire in wind (kernel sparks,
arcs and duds, the show's trickle and log pops), and reads every drawn body.
Readings, each decided by two_readings.decide against its works and fails reading:
  still frames   share of consecutive frame pairs inside one game tick (speed 1, 144 frames a second) whose drawn
                 ember did not move. works 0.0 (a control: every frame moves); fails: the planted step-tick draw.
  lurch          share of an ember's drawn path covered in its largest tenth of frames (speed 1 at 144 fps, and
                 speed 3 at 60 fps). works 0.10 (a control: steady motion covers a tenth in a tenth of the frames);
                 fails: the planted step-tick draw.
  not orange     share of drawn bodies whose colour is not orange (hue outside 15 to 40 degrees, or red under 0.9).
                 works 0.0; fails: the planted white body.
The plant: the same kernel and show with Frame drawing only on step ticks (every 10 ticks) and a white body; the check
must read it red, else the instrument is blind.

    python3 src/RimMandrake/Ignition/selftest_ember_moves_smoothly.py [--strips <dir>] [--plant]
(--plant checks the planted draw as if shipped: it must read RED.)
Exit 0 green, 1 red, 2 unmeasured (SDK unavailable, probe failed or empty, or plant invalid).
"""
from __future__ import annotations

import argparse
import colorsys
import glob
import math
import os
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
from selftest_game_methods import find_dotnet  # noqa: E402
import selftest_game_methods  # noqa: E402
import two_readings  # noqa: E402

LOOK = "a fresh judge's look at the frame strips (selftest_ember_moves_smoothly.py --strips)"
PX = 48            # pixels per cell for the strips (a middle zoom)
SAND = (186, 160, 120)

PROBE = r"""
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using RimMandrake.Ignition;
using RimMandrake.Ignition.SelfTest;

var inv = CultureInfo.InvariantCulture;
string F(double v) => v.ToString("0.#####", inv);
// speed fps frames wind
string[] a = Environment.GetCommandLineArgs();
double ticksPerFrame = double.Parse(a[1], inv) * 60.0 / double.Parse(a[2], inv);
int frames = int.Parse(a[3], inv);
double windStrength = double.Parse(a[4], inv);
var wind = new WindSample(windStrength, 20.0);
var map = new FakeMap(200, FuelKind.Bare, 1.0);
map.Fill(104, 96, 130, 120, FuelKind.Dry);
var edge = new RM_FireEdgeKernel();
var k = new RM_EmberKernel(7UL, 1.0);
var show = new RM_EmberShow(11UL);
var hearth = new Cell2(100, 100);
var air = RM_EmberShow.AirOf(wind, false);
var pieces = new List<EmberPiece>();
long seen = -1;
int stepped = 0;
for (int fr = 0; fr < frames; fr++)
{
    double tf = fr * ticksPerFrame;
    while (stepped + 10 <= tf)
    {
        stepped += 10;
        k.EmitSteady(stepped, hearth, RM_EmberKernel.HearthHeat(21.0), windStrength, true, "probe", "", 10, RM_EmberKernel.HearthSparkRate);
        int st = stepped;
        k.Step(map, edge, stepped, wind, wind, null, l => show.Landed(l, st));
        foreach (EmberFlight f in k.Flights.Values.Where(f => f.Serial > seen).ToList())
        {
            show.SeeFlight(f, air, k, c => edge.IsAvailable(map, c));
            seen = Math.Max(seen, f.Serial);
        }
        show.Trickle(stepped, 10, 100.5, 100.5, 8.5, air);
        show.Pops(stepped, 10, 100.5, 100.5, 1.6, air);
    }
    pieces.Clear();
    show.Frame(k, tf, pieces);
    if (tf < 100.0) continue;   // let the air fill with embers of every age first
    foreach (EmberPiece p in pieces)
    {
        if (p.Kind != EmberPieceKind.Body && p.Kind != EmberPieceKind.Streak && p.Kind != EmberPieceKind.Core) continue;
        Console.WriteLine(string.Join(",", fr, F(tf), p.Id, (int)p.Kind, F(p.X), F(p.Z), F(p.X2), F(p.Z2), F(p.Width), F(p.Alpha), F(p.R), F(p.G), F(p.B)));
    }
}
"""

BODY, STREAK, CORE = 3, 1, 4   # EmberPieceKind values

# The plant: the old faults. A draw that reads only the step tick (every frame inside a step draws the same point, then a
# jump), and a white body.
PLANT = [
    ("        public void Frame(RM_EmberKernel kernel, double tick, List<EmberPiece> into)\n        {",
     "        public void Frame(RM_EmberKernel kernel, double tick, List<EmberPiece> into)\n        {\n            tick = Math.Floor(tick / 10.0) * 10.0;"),
    ("            gr = (150.0 * g + 105.0 * (1 - g)) / 255.0;",
     "            r = 1.0; gr = 1.0; b = 1.0; return;"),
]


def unmeasured(reason: str):
    print("UNMEASURED: " + reason, file=sys.stderr)
    raise SystemExit(2)


def run_probe(kernel_dir: str, speed: float, fps: float, frames: int, wind: float, plant: bool):
    sources = sorted(glob.glob(os.path.join(kernel_dir, "*.cs")))
    fake = os.path.join(HERE, "Source", "SelfTest", "FakeWorld.cs")
    with tempfile.TemporaryDirectory(prefix="ember_smooth_") as td:
        if plant:
            look = os.path.join(kernel_dir, "RM_EmberShow.cs")
            text = open(look, encoding="utf-8").read()
            for old, new in PLANT:
                if old not in text:
                    unmeasured("the plant does not apply (RM_EmberShow.cs changed): %r" % old)
                text = text.replace(old, new, 1)
            planted = os.path.join(td, "RM_EmberShow.cs")
            open(planted, "w", encoding="utf-8").write(text)
            sources = [s for s in sources if os.path.basename(s) != "RM_EmberShow.cs"] + [planted]
        body = PROBE.replace('Environment.GetCommandLineArgs();',
                             'new[] { "", "%s", "%s", "%d", "%s" };' % (speed, fps, frames, wind))
        out = capture(body, sources + [fake])
    rows = []
    for line in out.splitlines():
        f = line.split(",")
        if len(f) != 13:
            continue
        rows.append(dict(frame=int(f[0]), tick=float(f[1]), serial=int(f[2]), kind=int(f[3]), x=float(f[4]), z=float(f[5]),
                         tx=float(f[6]), tz=float(f[7]), size=float(f[8]), glow=float(f[9]),
                         r=float(f[10]), g=float(f[11]), b=float(f[12])))
    if not rows:
        unmeasured("the probe drew no ember")
    return rows


def capture(body: str, sources) -> str:
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ok = selftest_game_methods.run(body, *sources)
    if not ok:
        print(buf.getvalue()[-3000:])
        unmeasured("the probe did not build or run")
    return buf.getvalue()


def by_flight(rows):
    out = {}
    for r in rows:
        if r["kind"] == BODY:
            out.setdefault(r["serial"], []).append(r)
    return out


def still_share(rows) -> float:
    """Share of consecutive frame pairs inside one whole tick whose drawn ember did not move."""
    pairs = still = 0
    for track in by_flight(rows).values():
        for a, b in zip(track, track[1:]):
            if b["frame"] != a["frame"] + 1 or math.floor(a["tick"]) != math.floor(b["tick"]):
                continue
            pairs += 1
            if math.hypot(b["x"] - a["x"], b["z"] - a["z"]) < 1e-4:
                still += 1
    return still / pairs if pairs else float("nan")


def lurch_share(rows) -> float:
    """Mean over embers with 20+ frames of the share of its drawn path covered in its largest tenth of frames."""
    shares = []
    for track in by_flight(rows).values():
        steps = [math.hypot(b["x"] - a["x"], b["z"] - a["z"]) for a, b in zip(track, track[1:]) if b["frame"] == a["frame"] + 1]
        if len(steps) < 20 or sum(steps) <= 1e-6:
            continue
        top = sorted(steps, reverse=True)[:max(1, len(steps) // 10)]
        shares.append(sum(top) / sum(steps))
    return sum(shares) / len(shares) if shares else float("nan")


def not_orange_share(rows) -> float:
    """Share of drawn bodies whose colour is not a glowing orange (hue 15 to 40 degrees, red at least 0.9)."""
    bodies = [r for r in rows if r["kind"] == BODY]
    bad = 0
    for r in bodies:
        h, _, _ = colorsys.rgb_to_hls(r["r"], r["g"], r["b"])
        if not (15.0 <= h * 360.0 <= 40.0 and r["r"] >= 0.9):
            bad += 1
    return bad / len(bodies) if bodies else float("nan")


def splat(px, w, h, cx, cy, sigma, colour, alpha):
    r = int(math.ceil(3 * sigma))
    for y in range(max(0, int(cy) - r), min(h, int(cy) + r + 2)):
        for x in range(max(0, int(cx) - r), min(w, int(cx) + r + 2)):
            a = alpha * math.exp(-((x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2) / (2 * sigma * sigma))
            if a <= 0.004:
                continue
            bg = px[x, y]
            px[x, y] = tuple(int(bg[k] * (1 - a) + colour[k] * 255 * a) for k in range(3))


def render(rows, frame: int, box):
    """One frame over pale sand at PX pixels a cell: each streak (as dots along it), body and core as gaussians."""
    x0, z0, x1, z1 = box
    w, h = int((x1 - x0) * PX), int((z1 - z0) * PX)
    img = Image.new("RGB", (w, h), SAND)
    px = img.load()
    for kind in (STREAK, BODY, CORE):
        for r in rows:
            if r["frame"] != frame or r["kind"] != kind:
                continue
            sigma = max(0.6, r["size"] / 6.0 * PX)
            col = (r["r"], r["g"], r["b"])
            if kind == STREAK:
                n = 8
                for i in range(n + 1):
                    q = i / n
                    cx = r["tx"] + (r["x"] - r["tx"]) * q
                    cz = r["tz"] + (r["z"] - r["tz"]) * q
                    splat(px, w, h, (cx - x0) * PX, (z1 - cz) * PX, sigma, col, r["glow"] * (0.15 + 0.85 * q * q) * 0.6)
            else:
                splat(px, w, h, (r["x"] - x0) * PX, (z1 - r["z"]) * PX, sigma, col, r["glow"])
    return img


def box_of(rows):
    return (96.0, 98.0, 112.0, 108.0)


def strip(rows, frames, path: str, label: str):
    from PIL import ImageDraw
    box = box_of(rows)
    tiles = [render(rows, fr, box) for fr in frames]
    w, h = tiles[0].size
    cols = 3
    rows_n = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w + (cols + 1) * 4, rows_n * h + (rows_n + 1) * 4 + 22), (30, 30, 30))
    for n, t in enumerate(tiles):
        sheet.paste(t, (4 + (n % cols) * (w + 4), 26 + (n // cols) * (h + 4)))
    ImageDraw.Draw(sheet).text((6, 6), label, fill=(235, 235, 235))
    sheet.save(path)


VERDICTS = []


def decide(reading, works, fails, what):
    verdict, why = two_readings.decide(reading, works, fails, LOOK, what)
    print("%s  %s" % (verdict, why))
    VERDICTS.append(verdict)
    return verdict


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strips", help="write frame strips into this folder")
    ap.add_argument("--plant", action="store_true", help="check the planted draw itself: must read RED")
    args = ap.parse_args()
    if find_dotnet() is None:
        print("UNMEASURED: dotnet SDK required to drive the ember kernel")
        return 2
    kernel = os.path.join(HERE, "Source", "Kernel")
    runs = {}
    for name, speed, fps, frames, wind in (("s1", 1, 144, 300, 7.0), ("s3", 3, 60, 120, 7.0), ("s1_gale", 1, 144, 300, 18.0)):
        runs[(name, False)] = run_probe(kernel, speed, fps, frames, wind, plant=False)
        runs[(name, True)] = run_probe(kernel, speed, fps, frames, wind, plant=True)
        if args.plant:
            runs[(name, False)] = runs[(name, True)]

    for name in ("s1", "s1_gale"):
        new, old = still_share(runs[(name, False)]), still_share(runs[(name, True)])
        print("reading  still frames inside one tick (%s): new %.3f  planted %.3f" % (name, new, old))
        if not old >= 0.5:
            print("UNMEASURED: the planted draw did not read still (%.3f): the instrument is blind" % old)
            return 2
        decide(new, 0.0, old, "still share (%s)" % name)
    for name in ("s1", "s3"):
        new, old = lurch_share(runs[(name, False)]), lurch_share(runs[(name, True)])
        print("reading  lurch, path share in the largest tenth of frames (%s): new %.3f  planted %.3f" % (name, new, old))
        if not old > 0.25:
            print("UNMEASURED: the planted draw did not lurch (%.3f): the instrument is blind" % old)
            return 2
        decide(new, 0.10, old, "lurch share (%s)" % name)
    no_new, no_old = not_orange_share(runs[("s1", False)]), not_orange_share(runs[("s1", True)])
    print("reading  share of drawn bodies not glowing orange: new %.4f  planted %.4f" % (no_new, no_old))
    if not no_old > 0.5:
        print("UNMEASURED: the planted white body read orange (%.4f): the instrument is blind" % no_old)
        return 2
    decide(no_new, 0.0, no_old, "not-orange share")

    if args.strips:
        os.makedirs(args.strips, exist_ok=True)
        for name, label, count in (("s1", "speed 1, 144 frames a second, gust (each tile one frame)", 9),
                                   ("s3", "speed 3, 60 frames a second, gust (each tile one frame)", 9)):
            fr0 = sorted({r["frame"] for r in runs[(name, False)]})[30]
            seq = list(range(fr0, fr0 + count))
            strip(runs[(name, False)], seq, os.path.join(args.strips, "embers_new_%s.png" % name), "NEW " + label)
        print("strips written to %s" % args.strips)
    red = [v for v in VERDICTS if v != "PASS"]
    print("%s: %d of %d reading(s) not PASS" % ("RED" if red else "GREEN", len(red), len(VERDICTS)))
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
