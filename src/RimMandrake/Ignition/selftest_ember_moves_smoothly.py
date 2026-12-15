#!/usr/bin/env python3
"""selftest_ember_moves_smoothly.py -- T_EMBER_MOVES_SMOOTHLY: a drawn ember drifts smoothly and reads as a warm ember.

The danger (the user's look at Ignition in a live game, 2026-12-15, S20261215T152105Z-5756): "I can already see the
cinders look bad. They are jerky little glowing dots with white tails that lurch and stutter forward. Bad design."
Measured cause: RM_EmberKernel.Step moves the shared wind drift of every flight once per IgnitionMath.StepTicks (10)
ticks, and the draw read the whole game tick (Find.TickManager.TicksGame) through PositionOf: an ember stood still for
ten ticks and then jumped the step's drift (1.75 cells at wind 24), and every frame inside one tick drew the same point.
The white came from the untinted additive glow pictures: a white-yellow core summed over sand, and a grey smoke streamer.

The check drives the real kernel (Source/Kernel/*.cs) frame by frame through RM_EmberLook.Of, the function
RM_IgnitionDraw.EmberGlow draws from, and renders the drawn sprites with the mod's pictures (make_ember_textures.py).
Readings, each decided by two_readings.decide against its works and fails reading:
  still frames   share of consecutive frame pairs inside one game tick (speed 1, 144 frames a second) whose drawn
                 ember did not move. works 0.0 (a control: every frame moves); fails: the planted old draw.
  lurch          share of an ember's drawn path covered in its largest tenth of frames (speed 1 at 144 fps, and
                 speed 3 at 60 fps). works 0.10 (a control: steady motion covers a tenth in a tenth of the frames);
                 fails: the planted old draw.
  near white     share of drawn ember pixels (ember opacity >= 0.5) whose every channel is >= 200, over pale sand.
                 works 0.0 (a control: no white); fails: the planted old look (untinted pictures).
The plant: the same kernel with RM_EmberLook drawing the whole tick through PositionOf (no carried drift) and untinted
pictures; the check must read it red, else the instrument is blind.

    python3 src/RimMandrake/Ignition/selftest_ember_moves_smoothly.py [--strips <dir>] [--plant]
(--plant checks the planted old draw as if shipped: it must read RED.)
Exit 0 green, 1 red, 2 unmeasured (SDK unavailable, probe failed or empty, or plant invalid).
"""
from __future__ import annotations

import argparse
import glob
import math
import os
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
from make_ember_textures import head as head_texture, streak as streak_texture  # noqa: E402
from selftest_game_methods import find_dotnet  # noqa: E402
import selftest_game_methods  # noqa: E402
import two_readings  # noqa: E402

LOOK = "a fresh judge's look at the old and new frame strips (selftest_ember_moves_smoothly.py --strips)"
PX = 48            # pixels per cell for the strips (a middle zoom)
SAND = (186, 160, 120)

PROBE = r"""
using System;
using System.Collections.Generic;
using System.Globalization;
using RimMandrake.Ignition;
using RimMandrake.Ignition.SelfTest;

var inv = CultureInfo.InvariantCulture;
string F(double v) => v.ToString("0.#####", inv);
// mode speed fps frames
string[] a = Environment.GetCommandLineArgs();
double ticksPerFrame = double.Parse(a[1], inv) * 60.0 / double.Parse(a[2], inv);
int frames = int.Parse(a[3], inv);
double windStrength = double.Parse(a[4], inv);
var wind = new WindSample(windStrength, 20.0);
var map = new FakeMap(200, FuelKind.Bare, 1.0);
var edge = new RM_FireEdgeKernel();
var k = new RM_EmberKernel(7UL, 1.0);
var rng = new Random(11);
long serial = 1;
int stepped = 0;
double t0 = 60.0;
for (int fr = 0; fr < frames; fr++)
{
    double tf = t0 + fr * ticksPerFrame;
    int whole = (int)Math.Floor(tf);
    while (stepped + 10 <= whole)
    {
        stepped += 10;
        k.Step(map, edge, stepped, wind, wind);
        // three burning cells shed embers at every step, as Step's sources do: launched on the step tick
        for (int s = 0; s < 3; s++)
            for (int n = 0; n < 2; n++)
            {
                double heat = 0.6 + rng.NextDouble() * 1.1;
                int life = (int)Math.Round(RM_EmberKernel.FlightSeconds(heat) * 60.0 * (0.8 + 0.4 * rng.NextDouble()));
                k.AddFlight(new EmberFlight
                {
                    Serial = serial++, Source = new Cell2(100 + s, 100 + (s % 2)), LaunchedTick = stepped,
                    LandsTick = stepped + Math.Max(12, life), Heat = heat,
                    ScatterX = rng.NextDouble() * 1.76 - 0.88, ScatterY = rng.NextDouble() * 1.76 - 0.88,
                    WindXAtLaunch = k.WindX, WindYAtLaunch = k.WindY, Roll = 0.999, Cause = "probe", ActorId = "",
                });
            }
    }
    if (tf < 100.0) continue;   // let the air fill with embers of every age first
    foreach (EmberFlight fl in k.Flights.Values)
    {
        EmberSprite sp = RM_EmberLook.Of(k, fl, tf);
        if (!sp.Visible) continue;
        RM_EmberLook.Colour(sp.Glow, out double r, out double g, out double b);
        Console.WriteLine(string.Join(",", fr, F(tf), fl.Serial, F(sp.X), F(sp.Z), F(sp.TrailX), F(sp.TrailZ), F(sp.Size), F(sp.Glow), F(r), F(g), F(b)));
    }
}
"""

# The plant: the old draw. The whole game tick and the kernel's stepped position (no drift carried between steps), and
# the pictures untinted (the old Color.white materials).
PLANT = [
    ("            var s = new EmberSprite();",
     "            tick = Math.Floor(tick); var s = new EmberSprite();"),
    ("EmberPosition p = kernel.DrawPositionOf(flight, tick);",
     "EmberPosition p = kernel.PositionOf(flight, tick);"),
    ("EmberPosition q = kernel.DrawTrailOf(flight, tick, TrailTicks);",
     "EmberPosition q = kernel.PositionOf(flight, Math.Max(flight.LaunchedTick, tick - TrailTicks));"),
    ("            double t = IgnitionMath.Clamp(glow, 0.0, 1.0);",
     "            r = 1.0; g = 1.0; b = 1.0; return;\n            double t = IgnitionMath.Clamp(glow, 0.0, 1.0);"),
]


def unmeasured(reason: str):
    print("UNMEASURED: " + reason, file=sys.stderr)
    raise SystemExit(2)


def run_probe(kernel_dir: str, speed: float, fps: float, frames: int, wind: float, plant: bool):
    sources = sorted(glob.glob(os.path.join(kernel_dir, "*.cs")))
    fake = os.path.join(HERE, "Source", "SelfTest", "FakeWorld.cs")
    with tempfile.TemporaryDirectory(prefix="ember_smooth_") as td:
        if plant:
            look = os.path.join(kernel_dir, "RM_EmberLook.cs")
            text = open(look, encoding="utf-8").read()
            for old, new in PLANT:
                if old not in text:
                    unmeasured("the plant does not apply (RM_EmberLook.cs changed): %r" % old)
                text = text.replace(old, new, 1)
            planted = os.path.join(td, "RM_EmberLook.cs")
            open(planted, "w", encoding="utf-8").write(text)
            sources = [s for s in sources if os.path.basename(s) != "RM_EmberLook.cs"] + [planted]
        body = PROBE.replace('Environment.GetCommandLineArgs();',
                             'new[] { "", "%s", "%s", "%d", "%s" };' % (speed, fps, frames, wind))
        out = capture(body, sources + [fake])
    rows = []
    for line in out.splitlines():
        f = line.split(",")
        if len(f) != 12:
            continue
        rows.append(dict(frame=int(f[0]), tick=float(f[1]), serial=int(f[2]), x=float(f[3]), z=float(f[4]),
                         tx=float(f[5]), tz=float(f[6]), size=float(f[7]), glow=float(f[8]),
                         r=float(f[9]), g=float(f[10]), b=float(f[11])))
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


_TEX = {}


def textures():
    if not _TEX:
        _TEX["head"] = head_texture()
        _TEX["streak"] = streak_texture()
    return _TEX["head"], _TEX["streak"]


def render(rows, frame: int, box, old: bool):
    """One frame over pale sand at PX pixels a cell: the tinted pictures on the alpha shader (the new draw), or for the
    old draw the untinted pictures summed (the old additive glow). Returns the image and the ember opacity per pixel."""
    x0, z0, x1, z1 = box
    w, h = int((x1 - x0) * PX), int((z1 - z0) * PX)
    img = Image.new("RGB", (w, h), SAND)
    cover = Image.new("L", (w, h), 0)
    head, streak = textures()
    for r in rows:
        if r["frame"] != frame:
            continue
        glow = r["glow"]
        a_head = min(1.0, glow * 1.8)
        tint = (r["r"], r["g"], r["b"])
        size = 0.24 if old else r["size"]
        trail = [(r["tx"], r["tz"], r["x"], r["z"], (0.14 if old else size * 0.7), 1.0 if old else 0.45)]
        for (tx, tz, hx, hz, width, share) in trail:
            length = max(math.hypot(hx - tx, hz - tz), 0.06)
            ang = math.degrees(math.atan2(hz - tz, hx - tx))
            pic = streak.resize((max(2, int(length * PX)), max(2, int(width * PX))), Image.BILINEAR).rotate(ang, expand=True, resample=Image.BILINEAR)
            cx, cz = (hx + tx) / 2.0, (hz + tz) / 2.0
            paste(img, cover, pic, cx, cz, box, tint, (1.0 if old else a_head) * share, old)
        if not old:   # the halo (RM_IgnitionDraw: HaloScale 2.6, HaloShare 0.22); it counts as no ember pixel
            hs = max(2, int(size * 2.6 * PX))
            paste(img, None, head.resize((hs, hs), Image.BILINEAR), r["x"], r["z"], box, tint, a_head * 0.22, old)
        pic = head.resize((max(2, int(size * PX)), max(2, int(size * PX))), Image.BILINEAR)
        paste(img, cover, pic, r["x"], r["z"], box, tint, 1.0 if old else a_head, old)
    return img, cover


def paste(img, cover, pic, cx, cz, box, tint, alpha, additive):
    x0, z0, x1, z1 = box
    px0 = int((cx - x0) * PX - pic.width / 2)
    py0 = int((z1 - cz) * PX - pic.height / 2)
    ip, sp = img.load(), pic.load()
    cp = cover.load() if cover is not None else None
    for j in range(pic.height):
        for i in range(pic.width):
            x, y = px0 + i, py0 + j
            if not (0 <= x < img.width and 0 <= y < img.height):
                continue
            pr, pg, pb, pa = sp[i, j]
            a = pa / 255.0 * alpha
            if a <= 0.0:
                continue
            c = (pr * tint[0], pg * tint[1], pb * tint[2])
            bg = ip[x, y]
            if additive:
                ip[x, y] = tuple(min(255, int(bg[k] + c[k] * a)) for k in range(3))
            else:
                ip[x, y] = tuple(int(bg[k] * (1 - a) + c[k] * a) for k in range(3))
            if cp is not None:
                cp[x, y] = min(255, cp[x, y] + int(a * 255))


def box_of(rows):
    xs = sorted(r["x"] for r in rows)
    zs = sorted(r["z"] for r in rows)
    mx, mz = xs[len(xs) // 2], zs[len(zs) // 2]
    return (mx - 4.0, mz - 2.5, mx + 4.0, mz + 2.5)


def near_white_share(rows, old: bool, frames) -> float:
    box = box_of(rows)
    ember = white = 0
    for fr in frames:
        img, cover = render(rows, fr, box, old)
        ip, cp = img.load(), cover.load()
        for y in range(img.height):
            for x in range(img.width):
                if cp[x, y] >= 128:
                    ember += 1
                    if min(ip[x, y]) >= 200:
                        white += 1
    return white / ember if ember else float("nan")


def strip(rows, frames, old: bool, path: str, label: str):
    from PIL import ImageDraw
    box = box_of(rows)
    tiles = [render(rows, fr, box, old)[0] for fr in frames]
    w, h = tiles[0].size
    cols = 6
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
    ap.add_argument("--strips", help="write old and new frame strips into this folder")
    ap.add_argument("--plant", action="store_true", help="check the planted old draw itself: must read RED")
    args = ap.parse_args()
    if find_dotnet() is None:
        print("UNMEASURED: dotnet SDK required to drive the ember kernel")
        return 2
    kernel = os.path.join(HERE, "Source", "Kernel")
    runs = {}
    for name, speed, fps, frames, wind in (("s1", 1, 144, 300, 24.0), ("s3", 3, 60, 120, 24.0), ("s1_calm", 1, 144, 300, 4.0)):
        runs[(name, False)] = run_probe(kernel, speed, fps, frames, wind, plant=False)
        runs[(name, True)] = run_probe(kernel, speed, fps, frames, wind, plant=True)
        if args.plant:
            runs[(name, False)] = runs[(name, True)]

    for name in ("s1", "s1_calm"):
        new, old = still_share(runs[(name, False)]), still_share(runs[(name, True)])
        print("reading  still frames inside one tick (%s): new %.3f  planted old %.3f" % (name, new, old))
        if not old >= 0.5:
            print("UNMEASURED: the planted old draw did not read still (%.3f): the instrument is blind" % old)
            return 2
        decide(new, 0.0, old, "still share (%s)" % name)
    for name in ("s1", "s3"):
        new, old = lurch_share(runs[(name, False)]), lurch_share(runs[(name, True)])
        print("reading  lurch, path share in the largest tenth of frames (%s): new %.3f  planted old %.3f" % (name, new, old))
        if not old > 0.25:
            print("UNMEASURED: the planted old draw did not lurch (%.3f): the instrument is blind" % old)
            return 2
        decide(new, 0.10, old, "lurch share (%s)" % name)
    frames = sorted({r["frame"] for r in runs[("s1", False)]})[:: 40][:6]
    nw_new = near_white_share(runs[("s1", False)], args.plant, frames)
    nw_old = near_white_share(runs[("s1", True)], True, frames)
    print("reading  near-white share of ember pixels over sand: new %.4f  planted old %.4f" % (nw_new, nw_old))
    if not nw_old > 0.02:
        print("UNMEASURED: the planted old look drew no white (%.4f): the instrument is blind" % nw_old)
        return 2
    decide(nw_new, 0.0, nw_old, "near-white share")

    if args.strips:
        os.makedirs(args.strips, exist_ok=True)
        for name, label, count in (("s1", "speed 1, 144 frames a second (each tile one frame; 2.4 frames a tick)", 18),
                                   ("s3", "speed 3, 60 frames a second (each tile one frame; 3 ticks a frame)", 12)):
            fr0 = sorted({r["frame"] for r in runs[(name, False)]})[30]
            seq = list(range(fr0, fr0 + count))
            strip(runs[(name, True)], seq, True, os.path.join(args.strips, "embers_old_%s.png" % name), "OLD (whole-tick draw, untinted additive head and tail; its grey smoke streamer not drawn here) " + label)
            strip(runs[(name, False)], seq, False, os.path.join(args.strips, "embers_new_%s.png" % name), "NEW " + label)
        print("strips written to %s" % args.strips)
    red = [v for v in VERDICTS if v != "PASS"]
    print("%s: %d of %d reading(s) not PASS" % ("RED" if red else "GREEN", len(red), len(VERDICTS)))
    return 1 if red else 0


if __name__ == "__main__":
    sys.exit(main())
