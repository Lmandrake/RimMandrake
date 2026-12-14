#!/usr/bin/env python3
"""selftest_ember_reads_as_fire.py -- T_EMBER_READS_AS_FIRE: an ember in flight looks like a bit of fire with a motion streamer.

The danger (the user's look at the Incoming fire station of the Ignition 0.2.0 walk, 2026-12-12): "I see the embers
flying out of the fire. They read as green, and look more like little grass seeds being thrown around. They need to look
a lot more like bits of fire with smoke streamers or something to indicate motion." The ember was a vanilla mote picture
(Things/Mote/MicroSparks) drawn as three unrotated dots, so it had no direction and took whatever colour that picture has.

Each check names what it guards:
  own art     RM_IgnitionDraw.EmberGlow draws the mod's own three pictures (RM_EmberHead, RM_EmberStreak, RM_EmberSmoke) and
              no vanilla mote picture; each picture exists in the mod. Guards: a colour that is not ours to set.
  never green no visible pixel of the head or the tail has a hue outside red-to-yellow (0-60 degrees) and the smoke's
              visible pixels are grey-brown (red channel >= green >= blue - 12, never green-led). Guards: "read as green".
  fire colour the head's brightest visible pixels are yellow-white and its body is orange; the tail has orange pixels.
              Guards: a bit of fire that reads as a dim dot.
  streamer    the draw turns each streak along the flight's path (an angle from the head-minus-tail vector) and stretches
              it over the distance flown, with a tail and a smoke streamer separate from the head. Guards: an ember that
              shows no motion.
Exit 0 green, 1 red.

    python3 src/RimMandrake/Ignition/selftest_ember_reads_as_fire.py [--root <tree>]
"""
from __future__ import annotations

import argparse
import colorsys
import os
import re
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from make_ember_textures import main as generate_textures  # noqa: E402
from selftest_fire_start_mark_visible import read_png_rgba  # noqa: E402

from selftest_game_methods import method, run  # noqa: E402

FAILS: list[str] = []
PICTURES = ("RM_EmberHead", "RM_EmberStreak", "RM_EmberSmoke")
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
    return [p for p in read_png_rgba(path) if p[3] >= VISIBLE]


def strip_comments(src: str) -> str:
    return re.sub(r"//[^\n]*|/\*.*?\*/", "", src, flags=re.S)


def check_source(mod: str) -> None:
    body = draw_source(mod)
    check("MicroSparks" not in body, "own art: EmberGlow draws no vanilla MicroSparks picture")
    check(all(('"Things/Mote/%s"' % n) in body for n in PICTURES), "own art: EmberGlow draws %s" % ", ".join(PICTURES))
    check(re.search(r"Mathf\.Atan2\(", body) is not None and "Quaternion.AngleAxis(" in body,
          "streamer: each streak is turned along the path (Atan2 of head minus tail -> AngleAxis)")
    check("TailPicture" in body and "SmokePicture" in body and "HeadPicture" in body,
          "streamer: a tail and a smoke streamer are drawn apart from the head")
    # Danger guarded: the glow shader (ShaderDatabase.MoteGlow) has no GPU-instancing variant, and an instanced draw of it
    # shows each ember red and green, not the picture's orange (live look, Steve2, 2026-12-12: dozens of red heads and green
    # tails over a burning patch, with this code's pictures all orange: no green pixel). Vanilla draws a mote with one
    # DrawMesh each. Each ember is drawn with Graphics.DrawMesh.
    check("DrawMeshInstanced" not in body and "enableInstancing" not in body,
          "own colours: EmberGlow draws no instanced mesh (the glow shader has no instancing variant)")
    check("Graphics.DrawMesh(" in body, "own colours: EmberGlow draws each ember with Graphics.DrawMesh")
    # Danger guarded: PositionOf holds the shared wind drift of every tick alike, so a tail drawn from PositionOf(t - n) to
    # PositionOf(t) shows the scatter only and points any way under a gale (live look, ArchBig, 2026-12-12: a fresh judge
    # found 33 of 79 embers with tails pointing into an east gale). The tail and the smoke take TrailPosition with the live
    # wind sampled via windAt (kernel case embers/trail_follows_the_path_flown_wind_drift_included), pass tail before head
    # to AddStreak, and RM_IgnitionMapComponent passes WindAt into EmberGlow.
    glow = strip_comments(method(body, "public static void EmberGlow("))
    m_cb = re.search(r"Func<[^,>]+,\s*WindSample>\s+(\w+)", glow)
    m_wind = m_cb and re.search(r"\bWindSample\s+(\w+)\s*=\s*" + re.escape(m_cb.group(1)) + r"\s*\(", glow)
    wind_var = m_wind.group(1) if m_wind else None
    m_head = re.search(r"\bVector3\s+(\w+)\s*=\s*DrawPoint\(\s*p\s*\)", glow)
    m_tail = wind_var and re.search(
        r"\bVector3\s+(\w+)\s*=\s*DrawPoint\(\s*embers\.TrailPosition\(\s*fl\s*,\s*t\s*,\s*TailTicks\s*,\s*"
        + re.escape(wind_var) + r"\s*\)\s*\)", glow)
    m_smoke = wind_var and re.search(
        r"\bVector3\s+(\w+)\s*=\s*DrawPoint\(\s*embers\.TrailPosition\(\s*fl\s*,\s*t\s*,\s*SmokeTicks\s*,\s*"
        + re.escape(wind_var) + r"\s*\)\s*\)", glow)
    check(bool(m_tail and m_smoke) and "PositionOf(fl, Math.Max(fl.LaunchedTick" not in glow,
          "streamer: the tail and the smoke trail the path flown using the windAt sample (TrailPosition, not two PositionOf points)")
    tail_order = bool(m_head and m_tail and re.search(
        r"\bAddStreak\(\s*glowMatrices\[TailPicture\]\s*,\s*" + re.escape(m_tail.group(1))
        + r"\s*,\s*" + re.escape(m_head.group(1)) + r"\s*,", glow))
    smoke_order = bool(m_head and m_smoke and re.search(
        r"\bAddStreak\(\s*glowMatrices\[SmokePicture\]\s*,\s*" + re.escape(m_smoke.group(1))
        + r"\s*,\s*" + re.escape(m_head.group(1)) + r"\s*,", glow))
    check(tail_order and smoke_order,
          "streamer: EmberGlow passes tail/smoke before head to AddStreak so streaks trail behind the head")
    comp = strip_comments(open(os.path.join(mod, "Source", "Game", "RM_IgnitionMapComponent.cs"), encoding="utf-8").read())
    check(re.search(r"\bRM_IgnitionDraw\.EmberGlow\([^;]*,\s*WindAt\s*\)", comp) is not None,
          "streamer: RM_IgnitionMapComponent passes WindAt to RM_IgnitionDraw.EmberGlow")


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
AssertNear(new Vector3(0f, 0f, -0.55f), launch.Point(-0.5f), "tail at launch");

static void AssertNear(Vector3 expected, Vector3 actual, string reading)
{
    if (Vector3.Distance(expected, actual) > 0.0001f)
        throw new Exception($"{reading}: expected {expected}, got {actual}");
}

static class Draw
{
    public static Matrix4x4 Streak(Vector3 tail, Vector3 head)
    {
        var matrices = new List<Matrix4x4>();
        AddStreak(matrices, new V(tail), new V(head), 0.26f, 0.55f, 0f);
        return matrices[0];
    }
    ADD_STREAK
}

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


def check_generated_smoke() -> None:
    # A blank generator output can pass the installed-art checks until the PNG is reinstalled.
    with tempfile.TemporaryDirectory() as out:
        generate_textures(out)
        with Image.open(os.path.join(out, "RM_EmberSmoke.png")) as smoke:
            alpha = smoke.getchannel("A")
            visible_columns = {
                i % smoke.width for i, a in enumerate(alpha.tobytes())
                if a >= VISIBLE and 2 <= i % smoke.width < smoke.width - 2
            }
    check(len(visible_columns) > 1, "streamer: generated smoke is visible across multiple interior columns")


def check_pictures(mod: str) -> None:
    for n in PICTURES:
        px = pixels(mod, n)
        check(px is not None and len(px) > 100, "own art: Textures/Things/Mote/%s.png exists with visible pixels" % n)
    head, tail, smoke = (pixels(mod, n) for n in PICTURES)
    if not (head and tail and smoke):
        return

    def hue(p):
        return colorsys.rgb_to_hsv(p[0] / 255.0, p[1] / 255.0, p[2] / 255.0)[0] * 360.0

    def sat(p):
        return colorsys.rgb_to_hsv(p[0] / 255.0, p[1] / 255.0, p[2] / 255.0)[1]

    for label, px in (("head", head), ("tail", tail)):
        bad = [p for p in px if sat(p) > 0.12 and not (0.0 <= hue(p) <= 60.0)]
        check(not bad, "never green: no visible %s pixel has a hue outside 0-60 degrees (%d of %d do)" % (label, len(bad), len(px)))
    bad = [p for p in smoke if not (p[0] + 2 >= p[1] and p[1] + 2 >= p[2] - 12)]
    check(not bad, "never green: the smoke is grey-brown, never green-led (%d of %d are not)" % (len(bad), len(smoke)))
    bright = sorted(head, key=lambda p: -(p[0] + p[1] + p[2]))[:max(1, len(head) // 50)]
    check(all(p[0] > 240 and p[1] > 200 for p in bright), "fire colour: the head's brightest pixels are yellow-white")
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
    check_generated_smoke()
    check_pictures(mod)
    print("%s: %d check(s) failed" % ("RED" if FAILS else "GREEN", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
