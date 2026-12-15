#!/usr/bin/env python3
"""selftest_ember_reads_as_fire.py -- T_EMBER_READS_AS_FIRE: an ember in flight looks like a bit of fire with a motion streamer.

The danger (the user's look at the Incoming fire station of the Ignition 0.2.0 walk, 2026-12-12): "I see the embers
flying out of the fire. They read as green, and look more like little grass seeds being thrown around. They need to look
a lot more like bits of fire with smoke streamers or something to indicate motion." The ember was a vanilla mote picture
(Things/Mote/MicroSparks) drawn as three unrotated dots, so it had no direction and took whatever colour that picture has.

The user's look of 2026-12-15 ("jerky little glowing dots with white tails that lurch and stutter forward") replaced the
grey smoke streamer and the white-yellow additive glow: an ember is now a tinted head with a faint halo and a short warm
trail (RM_EmberLook); its motion and drawn colour are read by selftest_ember_moves_smoothly.py.

Each check names what it guards:
  own art     RM_IgnitionDraw.EmberGlow draws the mod's own two pictures (RM_EmberHead, RM_EmberStreak) and no vanilla
              mote picture; each picture exists in the mod. Guards: a colour that is not ours to set.
  never green no visible pixel of the head or the tail has a hue outside red-to-yellow (0-60 degrees). Guards: "read as
              green".
  fire colour the head's body and the tail are orange. Guards: a bit of fire that reads as a dim dot.
  streamer    the draw takes each ember from RM_EmberLook.Of, turns the trail along the path (an angle from the
              head-minus-tail vector) with the bright end at the head. Guards: an ember that shows no motion, a tail
              pointing the wrong way.
Exit 0 green, 1 red.

    python3 src/RimMandrake/Ignition/selftest_ember_reads_as_fire.py [--root <tree>]
"""
from __future__ import annotations

import argparse
import colorsys
import os
import re
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from selftest_game_methods import method, run  # noqa: E402

FAILS: list[str] = []
PICTURES = ("RM_EmberHead", "RM_EmberStreak")
VISIBLE = 40   # alpha above which a pixel counts as seen


def check(ok: bool, what: str) -> None:
    print("%s  %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def draw_source(mod: str) -> str:
    src = open(os.path.join(mod, "Source", "Game", "Comps.cs"), encoding="utf-8").read()
    a = src.index("public static class RM_IgnitionDraw")
    b = src.index("public static void Column(", a)
    return src[a:b]


def pixels(mod: str, name: str):
    path = os.path.join(mod, "Textures", "Things", "Mote", name + ".png")
    if not os.path.exists(path):
        return None
    with Image.open(path) as image:
        rgba = image.convert("RGBA")
    visible = []
    brightness = [0, 0]
    for x in range(rgba.width):
        for y in range(rgba.height):
            r, g, b, a = rgba.getpixel((x, y))
            if a < VISIBLE:
                continue
            visible.append((r, g, b, a))
            brightness[int(x >= rgba.width / 2)] += a * (r + g + b)
    if name == "RM_EmberStreak":
        left, right = brightness
        check(right > left, f"streamer: bright end faces the head (+x), left={left} right={right}")
    return visible


def strip_comments(src: str) -> str:
    return re.sub(r"//[^\n]*|/\*.*?\*/", "", src, flags=re.S)


def check_source(mod: str) -> None:
    body = draw_source(mod)
    check("MicroSparks" not in body, "own art: EmberGlow draws no vanilla MicroSparks picture")
    check(all(('"Things/Mote/%s"' % n) in body for n in PICTURES), "own art: EmberGlow draws %s" % ", ".join(PICTURES))
    check(re.search(r"Mathf\.Atan2\(", body) is not None and "Quaternion.AngleAxis(" in body,
          "streamer: each streak is turned along the path (Atan2 of head minus tail -> AngleAxis)")
    check("TailPicture" in body and "HeadPicture" in body,
          "streamer: a trail is drawn apart from the head")
    # Danger guarded: the glow shader (ShaderDatabase.MoteGlow) has no GPU-instancing variant, and an instanced draw of it
    # showed each ember red and green (live look, Steve2, 2026-12-12). Vanilla draws a mote with one DrawMesh each.
    check("DrawMeshInstanced" not in body and "enableInstancing" not in body,
          "own colours: EmberGlow draws no instanced mesh")
    check("Graphics.DrawMesh(" in body, "own colours: EmberGlow draws each ember with Graphics.DrawMesh")
    # Danger guarded: a tail drawn between two PositionOf points shows the scatter only and points any way under a gale
    # (live look, ArchBig, 2026-12-12); the trail is the drawn path flown (RM_EmberKernel.DrawTrailOf, kernel case
    # embers/trail_follows_the_path_flown_wind_drift_included), and the draw passes the trail before the head.
    glow = strip_comments(method(body, "public static void EmberGlow("))
    look = strip_comments(open(os.path.join(mod, "Source", "Kernel", "RM_EmberLook.cs"), encoding="utf-8").read())
    check("RM_EmberLook.Of(" in glow and "DrawTrailOf(" in look and "DrawPositionOf(" in look,
          "streamer: EmberGlow draws RM_EmberLook.Of, whose head and trail are the drawn path (DrawPositionOf, DrawTrailOf)")
    check(re.search(r"\bAddStreak\(\s*glowMatrices\[TailPicture\]\s*,\s*\w+\s*,\s*trail\s*,\s*head\s*,", glow) is not None,
          "streamer: EmberGlow passes the trail before the head to AddStreak so the trail runs behind the head")
    comp = strip_comments(open(os.path.join(mod, "Source", "Game", "RM_IgnitionMapComponent.cs"), encoding="utf-8").read())
    check(re.search(r"\bRM_IgnitionDraw\.EmberGlow\([^;]*RM_IgnitionDraw\.DrawTick\(\)\s*\)", comp) is not None,
          "smooth: RM_IgnitionMapComponent draws embers at the fractional tick (RM_IgnitionDraw.DrawTick)")


STREAK_PROBE = r"""
using System;
using System.Collections.Generic;
using System.Numerics;

var north = Draw.Streak(Vector3.Zero, new Vector3(0f, 0f, 2f));
AssertNear(new Vector3(0f, 0f, 2f), north.Point(0.5f), "bright end at head");
AssertNear(Vector3.Zero, north.Point(-0.5f), "dim end behind head");
var diag = Draw.Streak(Vector3.Zero, new Vector3(1.5f, 0f, 2f));
AssertNear(new Vector3(1.5f, 0f, 2f), diag.Point(0.5f), "diagonal bright end at head");
AssertNear(Vector3.Zero, diag.Point(-0.5f), "diagonal dim end behind head");
var launch = Draw.Streak(Vector3.Zero, Vector3.Zero);
AssertNear(Vector3.Zero, launch.Point(0.5f), "head at launch");
AssertNear(new Vector3(0f, 0f, -0.06f), launch.Point(-0.5f), "tail at launch");

static void AssertNear(Vector3 expected, Vector3 actual, string reading)
{
    if (Vector3.Distance(expected, actual) > 0.0001f)
        throw new Exception($"{reading}: expected {expected}, got {actual}");
}

static class Draw
{
    public static Matrix4x4 Streak(Vector3 tail, Vector3 head)
    {
        var matrices = new List<Drawn>();
        AddStreak(matrices, 0, new V(tail), new V(head), 0.26f, 0f);
        return matrices[0].Matrix;
    }
    const float TailMinLength = 0.06f;
    ADD_STREAK
}

record struct Drawn(int Level, Matrix4x4 Matrix);

struct V
{
    internal Vector3 value;
    public V(Vector3 value) { this.value = value; }
    public V(float x, float y, float z) : this(new Vector3(x, y, z)) { }
    public float x => value.X;
    public float z => value.Z;
    public float y { set => this.value.Y = value; }
    public static V operator -(V a, V b) => new V(a.value - b.value);
    public static V operator *(V a, float scale) => new V(a.value * scale);
    public static V up => new V(Vector3.UnitY);
}

record struct Matrix4x4(V Centre, System.Numerics.Quaternion Rotation, V Scale)
{
    public static Matrix4x4 TRS(V centre, System.Numerics.Quaternion rotation, V scale) =>
        new Matrix4x4(centre, rotation, scale);
    public Vector3 Point(float x) => Centre.value + Vector3.Transform(Vector3.UnitX * x * Scale.x, Rotation);
}

static class Quaternion
{
    public static System.Numerics.Quaternion identity => System.Numerics.Quaternion.Identity;
    public static System.Numerics.Quaternion AngleAxis(float degrees, V axis) =>
        System.Numerics.Quaternion.CreateFromAxisAngle(axis.value, degrees * MathF.PI / 180f);
}

static class Mathf
{
    public const float Rad2Deg = 180f / MathF.PI;
    public static float Atan2(float y, float x) => MathF.Atan2(y, x);
    public static float Max(float a, float b) => MathF.Max(a, b);
    public static float Sqrt(float x) => MathF.Sqrt(x);
}
"""


def check_streak(mod):
    source = method(draw_source(mod), "private static void AddStreak(")
    probe = STREAK_PROBE.replace("ADD_STREAK", source.replace("Vector3", "V"))
    check(run(probe), "streamer: launch, northbound, and diagonal streak endpoints")


def check_pictures(mod: str) -> None:
    head, tail = (pixels(mod, n) for n in PICTURES)
    for n, px in zip(PICTURES, (head, tail)):
        check(px is not None and len(px) > 100, "own art: Textures/Things/Mote/%s.png exists with visible pixels" % n)
    if not (head and tail):
        return

    def hue(p):
        return colorsys.rgb_to_hsv(p[0] / 255.0, p[1] / 255.0, p[2] / 255.0)[0] * 360.0

    def sat(p):
        return colorsys.rgb_to_hsv(p[0] / 255.0, p[1] / 255.0, p[2] / 255.0)[1]

    for label, px in (("head", head), ("tail", tail)):
        bad = [p for p in px if sat(p) > 0.12 and not (0.0 <= hue(p) <= 60.0)]
        check(not bad, "never green: no visible %s pixel has a hue outside 0-60 degrees (%d of %d do)" % (label, len(bad), len(px)))
    orange = [p for p in head if 15 <= hue(p) <= 35 and sat(p) > 0.8 and p[0] > 200]
    check(len(orange) > len(head) * 0.15, "fire colour: at least 15%% of the head is orange (%d of %d)" % (len(orange), len(head)))
    orange_t = [p for p in tail if 10 <= hue(p) <= 40 and sat(p) > 0.7 and p[0] > 180]
    check(len(orange_t) > len(tail) * 0.2, "fire colour: at least 20%% of the tail is orange (%d of %d)" % (len(orange_t), len(tail)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.join(HERE, "..", "..", ".."))
    a = ap.parse_args()
    mod = os.path.join(os.path.abspath(a.root), "src", "RimMandrake", "Ignition")
    check_source(mod)
    check_streak(mod)
    check_pictures(mod)
    print("%s: %d check(s) failed" % ("RED" if FAILS else "GREEN", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
