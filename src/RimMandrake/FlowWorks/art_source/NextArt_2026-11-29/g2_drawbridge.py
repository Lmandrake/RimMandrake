#!/usr/bin/env python3
"""Group 2: the east-west drawbridge (walk 5, station 31), its two shores and its four looks.

His words: "E/W drawbridge looks great, but it cannot change look yet." / "The drawbridge graphic itself has a pair of
planks to the left that are disconnected from the rest of the wooden planks connecting it to the ground. I don't really
understand anything on the ground to the west of the drawbridge itself: the thin wooden planks are just flooring (so just
let the player make flooring) and the larger planks don't seem to have any meaning at all, nor are they connected." /
"On the distant shore, the ground is shown as bare grey with photo-realistic pegs. Just the pegs should be shown,
allowing the player to make whatever flooring they desire there." He praised the look and the lowering animation.

What the pieces are (RM_DrawbridgeArt.PrintDrawbridgeEnd, Drawbridge/frame_geometry.py): the thin planks are the hinge
bank's threshold PAD (a timber deck tile under the hinge square); the larger planks are the GATE leaves, drawn edge-on on
the door square 1.5 cells behind the hinge; the far bank's grey is the FOOTING under the two mooring posts.

The scenes are frame_geometry.py's drawing (the C# DrawbridgeFrameMath copy), with:
  shore "now"   : as it ships (pad, gate leaves, footing);
  shore "clean" : no pad, no gate leaves, no footing: the hinge frame, the winch, the leaf, the lines and the two pegs only,
                  on the player's own ground.
  look None     : the material's (Timber) pictures, as it ships; look <Look>: the look's installed pictures
                  (RM_DrawbridgeLeafUp_Face_<Look>, RM_DrawbridgeGate_Open_<Look>, RM_DrawbridgeWinch_Timber_<Look>, the
                  look's timber bollard), which exist but never draw today because the material's picture outranks the look.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import common as C

sys.path.insert(0, str(C.FW / "art_source/Drawbridge"))
import frame_geometry as FG  # noqa: E402

HERE = Path(__file__).resolve().parent
OPT = HERE / "g2_options"
T = C.TEX
D, S = "Things/Building/FlowWorks/Drawbridge/", "Things/Building/FlowWorks/SuspensionBridge/"
PX = 128
GROUND = (128, 104, 74, 255)
MOAT = (24, 40, 86, 255)
_c = {}


def tex(p):
    if p not in _c:
        _c[p] = Image.open(T / (p + ".png")).convert("RGBA")
    return _c[p]


class Cv:
    def __init__(s, W, H):
        s.W, s.H = W, H
        s.im = Image.new("RGBA", (int(W * PX), int(H * PX)), GROUND)

    def p(s, x, z):
        return (x * PX, (s.H - z) * PX)

    def rect(s, x0, z0, x1, z1, col):
        ImageDraw.Draw(s.im).rectangle([*s.p(x0, z1), *s.p(x1, z0)], fill=col)

    def quad(s, t, box, pts, shade=1.0):
        src = t.crop(box)
        if shade != 1.0:
            a = np.asarray(src).astype(float).copy(); a[..., :3] *= shade; src = Image.fromarray(a.astype("uint8"), "RGBA")
        q = [s.p(*a) for a in pts]
        x0 = int(min(a[0] for a in q)) - 1; y0 = int(min(a[1] for a in q)) - 1
        x1 = int(max(a[0] for a in q)) + 2; y1 = int(max(a[1] for a in q)) + 2
        if x1 - x0 < 3 or y1 - y0 < 3:
            return
        m, b = [], []
        for (x, y), (a, c) in zip([(a - x0, e - y0) for a, e in q], [(0, 0), (src.width, 0), (src.width, src.height), (0, src.height)]):
            m += [[x, y, 1, 0, 0, 0, -a * x, -a * y], [0, 0, 0, x, y, 1, -c * x, -c * y]]
            b += [a, c]
        try:
            co = np.linalg.solve(np.array(m, float), np.array(b, float)).tolist()
        except np.linalg.LinAlgError:
            return
        lay = src.transform((x1 - x0, y1 - y0), Image.PERSPECTIVE, co, Image.BICUBIC)
        s.im.alpha_composite(lay, (max(x0, 0), max(y0, 0)), (max(-x0, 0), max(-y0, 0)))

    def plane(s, t, box, cx, cz, w, h, ang=0):
        r = math.radians(ang); c, sn = math.cos(r), math.sin(r)
        f = lambda x, z: (cx + x * c + z * sn, cz - x * sn + z * c)
        s.quad(t, box, [f(-w / 2, h / 2), f(w / 2, h / 2), f(w / 2, -h / 2), f(-w / 2, -h / 2)])

    def line(s, a, b, t, w):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        if d < 1e-4:
            return
        tile = w * t.width / t.height
        n = max(1, round(d / tile))
        r = math.atan2(b[0] - a[0], b[1] - a[1])
        rt = t.transpose(Image.ROTATE_90)
        for i in range(n):
            k = (i + .5) / n
            s.plane(rt, (0, 0, rt.width, rt.height), a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, w, d / n + .01, math.degrees(r))


def paths(look):
    """The pictures one drawbridge draws: the Timber material's (as it ships), or the look's installed ones."""
    if look is None:
        return dict(face=D + "RM_DrawbridgeLeafUp_Timber_Face", gate_s=D + "RM_DrawbridgeGate_Timber_Open_south",
                    gate_e=D + "RM_DrawbridgeGate_Timber_Open_east", winch=D + "RM_DrawbridgeWinch_Timber_east",
                    moor=S + "RM_SuspensionAnchor_Timber_north", pad=S + "RM_SuspensionDeck_Timber")
    LB = "RimMandrake/FlowWorks/SuspensionBridge/" + look + "/"
    return dict(face=D + f"RM_DrawbridgeLeafUp_Face_{look}", gate_s=D + f"RM_DrawbridgeGate_Open_{look}_south",
                gate_e=D + f"RM_DrawbridgeGate_Open_{look}_east", winch=D + f"RM_DrawbridgeWinch_Timber_{look}_east",
                moor=LB + "RM_SuspensionAnchor_Timber_north", pad=S + "RM_SuspensionDeck_Timber")


def scene(look, shore, deg, w=1, L=4):
    """One E-W drawbridge (hinge on the west bank) over a moat, frame_geometry.draw's order, at 128 px per cell."""
    d = "E"
    ww, hh = L + 5.2, w + 4.6 + L * .25
    cv = Cv(ww, hh)
    lip = (2.4, w / 2 + 1.6)
    cv.rect(lip[0], 0, lip[0] + L, hh, MOAT)
    O = lambda q: (q[0] + lip[0], q[1] + lip[1])
    P = paths(look)
    ang = 90
    if shore == "now":
        pad = tex(P["pad"])
        for lane in range(w):
            cv.plane(pad, (26, 0, 230, 256), *O(FG.xy(d, -.5, lane - (w - 1) / 2)), 1, 1, ang)
        foot = tex(S + "RM_SuspensionAnchor_Steel_north")
        a, b = O(FG.xy(d, L + .08, -w / 2)), O(FG.xy(d, L + .44, w / 2))
        x0, x1 = sorted((a[0], b[0])); z0, z1 = sorted((a[1], b[1]))
        cv.rect(x0 - .03, z0 - .03, x1 + .03, z1 + .03, (20, 18, 16, 255))
        cv.quad(foot, (60, 120, 190, 190), [(x0, z1), (x1, z1), (x1, z0), (x0, z0)], .55)
    mt, mb, mw, mh = tex(P["moor"]), (54, 104, 108, 190), .21, .335
    for s in sorted((-1, 1), key=lambda s: -FG.ring(d, w, L, s)[1]):
        c = O(FG.peg_foot(FG.ring(d, w, L, s), mh * 0.35))
        cv.plane(mt, mb, c[0], c[1] + mh / 2, mw, mh)
    wc = O(FG.xy(d, -.5, w / 2 + .5))
    cv.plane(tex(P["winch"]), (0, 0, 384, 384), *wc, 1.5, 1.5)
    ge = tex(P["gate_e"])
    if shore == "now":
        shut = deg > 0
        for lane in range(w):
            c = O(FG.xy(d, -1.5, lane - (w - 1) / 2))
            cv.plane(ge, (100, 90, 156, 330), c[0], c[1], .24 * (1.0 if shut else .4), 1.0)
    ft = tex(P["face"])
    for lane in range(w):
        v0 = lane - w / 2
        for i in range(L):
            sl = 0 if i == 0 else 3 if i == L - 1 else 1 + (i - 1) % 2
            box = (31, 1024 - 256 * (sl + 1), 241, 1024 - 256 * sl)
            p = lambda al, v: O(FG.leaf_pt(d, al, v, deg))
            amt = min(1, deg / FG.HOLD[d]) * .42
            cv.quad(ft, box, [p(i + 1, v0), p(i + 1, v0 + 1), p(i, v0 + 1), p(i, v0)], 1 - amt * (1 - (i + .5) / L))
    # the leaf's thickness: timber brown (frame_geometry's timber), steel greys on the steel looks
    tip, side = {None: ((168, 120, 74), (92, 60, 34)), "Scrapper": ((150, 110, 76), (88, 62, 42)),
                 "Industrial": ((112, 116, 120), (60, 63, 66)), "Modern": ((168, 172, 176), (104, 108, 112)),
                 "Futuristic": ((226, 230, 234), (150, 160, 170))}[look]
    if deg > 1:
        th = .16
        q = [O(FG.leaf_pt(d, L, v, deg, b)) for v, b in ((-w / 2, 0), (w / 2, 0), (w / 2, th), (-w / 2, th))]
        ImageDraw.Draw(cv.im).polygon([cv.p(*a) for a in q], fill=(*tip, 255), outline=(20, 16, 12, 255))
        vv = -w / 2 if FG.xy(d, 0, -1)[1] < 0 else w / 2
        q = [O(FG.leaf_pt(d, al, vv, deg, b)) for al, b in ((0, 0), (L, 0), (L, th), (0, th))]
        ImageDraw.Draw(cv.im).polygon([cv.p(*a) for a in q], fill=(*side, 255), outline=(20, 16, 12, 255))
    ps = sorted([O(q) for q in FG.posts(d, w)], key=lambda q: -q[1])
    fs = tex(P["gate_s"])
    pw = .34
    for k, q in enumerate(ps):
        if k == 1:
            z0, z1 = ps[1][1] + FG.POST_H - .12, ps[0][1] + FG.POST_H - .10
            cv.rect(q[0] - .16, z0, q[0] + .16, z1, (20, 16, 12, 255))
            n = max(1, round((z1 - z0) / .5))
            for i in range(n):
                cv.plane(fs, (64, 88, 190, 112), q[0], z0 + (z1 - z0) * (i + .5) / n, (z1 - z0) / n, .27, 90)
        cv.plane(ge, (94, 10, 162, 374), q[0], q[1] + FG.POST_H / 2, pw, FG.POST_H)
    # rope on timber (as the game: RM_DrawbridgeArt.LineMat), the galvanised steel cable on the steel looks
    rope = tex("Things/Building/FlowWorks/Rivers/RM_FerryRope").crop((0, 26, 256, 38)) if look in (None, "Scrapper") \
        else tex("RimMandrake/FlowWorks/SuspensionBridge/Cables/RM_Cable_Galv")
    winch_picture = P["winch"].rsplit("/", 1)[-1].removeprefix("RM_DrawbridgeWinch_").removesuffix("_east")
    drum = FG.drum_anchor(winch_picture, d, wc, O(FG.sheave(d, w, 1)))
    for s in (-1, 1):
        h = FG.hitch(d, w, L, s, deg)
        if h:
            cv.line(O(h[0]), O(h[1]), rope, .075)
        pth = [O(q) for q in FG.near_line(d, w, L, s, deg, 1, (0, 0))[:-1]] + [drum]
        for a, b in zip(pth, pth[1:]):
            cv.line(a, b, rope, .075)
    # crop to the drawn content: x 0.2..9.2, z 0.2..5.2 (cells from the bottom-left): 9 x 5 cells
    return cv.im.crop((int(.2 * PX), int((hh - 5.2) * PX), int(9.2 * PX), int((hh - .2) * PX)))


def human_on(im: Image.Image, at=(1.0, 2.4)):
    sys.path.insert(0, str(C.REPO / "src/RimMandrake/Utils/art"))
    import scale_panel
    hum, m, off = scale_panel.human_sprite(PX)
    x, y = at[0] * PX, im.height - at[1] * PX
    im.alpha_composite(hum, (int(x - m / 2), int(y - m / 2 - off)))
    return im


def option(look, shore):
    """Lowered (top) over raised (bottom), a vanilla human on the hinge bank."""
    a = human_on(scene(look, shore, 0))
    b = human_on(scene(look, shore, FG.HOLD["E"]))
    out = Image.new("RGBA", (a.width, a.height * 2))
    out.paste(a, (0, 0))
    out.paste(b, (0, a.height))
    return out


def build():
    OPT.mkdir(exist_ok=True)
    made = {}
    for look, shore, name, what in [
            (None, "now", "drawbridge_Timber_now", "what ships: timber, with the threshold pad, the gate leaves and the grey footing"),
            (None, "clean", "drawbridge_Timber_A_clean_shores", "the same timber drawbridge; no pad, no gate leaves, no footing: "
                                                                 "frame, winch, leaf, lines and the two pegs on your own ground"),
            ("Scrapper", "clean", "drawbridge_Scrapper_clean", "Scrapper look's installed pictures, clean shores"),
            ("Industrial", "clean", "drawbridge_Industrial_clean", "Industrial look's installed pictures, clean shores"),
            ("Modern", "clean", "drawbridge_Modern_clean", "Modern look's installed pictures, clean shores"),
            ("Futuristic", "clean", "drawbridge_Futuristic_clean", "Futuristic look's installed pictures, clean shores")]:
        im = option(look, shore)
        im.save(OPT / f"{name}.png")
        made[name] = what
        print(name, im.size, round(im.width / PX, 2), round(im.height / PX, 2))
    (OPT / "made.json").write_text(json.dumps(made, indent=1) + "\n")


WALK = Path("/mnt/d/ClaudeWork/rimmandrake/walks/flowworks_arrival_5")
OWNER = ("E/W drawbridge looks great, but it cannot change look yet. ... The drawbridge graphic itself has a pair of planks "
         "to the left that are disconnected from the rest of the wooden planks connecting it to the ground. I don't really "
         "understand anything on the ground to the west of the drawbridge itself: the thin wooden planks are just flooring "
         "(so just let the player make flooring) and the larger planks don't seem to have any meaning at all, nor are they "
         "connected. ... On the distant shore, the ground is shown as bare grey with photo-realistic pegs. Just the pegs "
         "should be shown, allowing the player to make whatever flooring they desire there. ... this particular "
         "instantiation looks great, and the lowering animation was AMAZING, well done! ... The Winch looks great though.")
EXTRA = ("Each picture is one east-west drawbridge over a moat (blue), 9 x 5 cells, at 128 px per cell, a vanilla human on "
         "the hinge bank for scale: TOP the leaf lowered, BOTTOM the leaf raised. The scenes are drawn offline by the C# "
         "frame math's Python copy (Drawbridge/frame_geometry.py). 'clean' shores = no threshold pad, no gate leaves, no "
         "grey footing: the hinge frame, the winch, the leaf, the hauling lines and the two pegs only. The look pictures "
         "(Scrapper, Industrial, Modern, Futuristic) are the installed look art, never seen in game: judge them as "
         "drawbridge looks. The ground here is a flat stand-in colour, not a game terrain.")


def judge_all():
    import judge as J
    made = json.loads((OPT / "made.json").read_text())
    refs = [("his walk picture at station 31, close: the shipped timber drawbridge, raised", WALK / "pasted_image_6.png"),
            ("his walk screenshot at station 31: the shipped drawbridge, both shores", WALK / "screenshot12.png"),
            ("what ships today", OPT / "drawbridge_Timber_now.png")]
    cands = [n for n in made if not n.endswith("_now")]
    J.judge("g2_drawbridge", "the FlowWorks east-west drawbridge: shores cleaned, and its four looks", OWNER,
            [(n, made[n], [OPT / f"{n}.png"]) for n in cands], refs, EXTRA)


if __name__ == "__main__":
    if sys.argv[1:2] == ["judge"]:
        judge_all()
    else:
        build()
