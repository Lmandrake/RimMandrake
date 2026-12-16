#!/usr/bin/env python3
"""selftest_gss_span_raster.py: the overhead wires as the look of 2026-12-15 saw them, read offline on the pixel grid.

A fresh judge (3 passes) looked at live captures of the spans and fallen wires of the four looks on build 866040c11a and read NOT
READY with 31 defects (D:\\ClaudeWork\\rimmandrake\\scratch\\gss_span_width_20261215\\look\\walk_look.md). Their causes, each read here
from LookDump.cs (`selftest_gimmesomeslack.py --look-dump`: the production geometry, and the walk build's layout kept verbatim as
the planted arm, which must read what the judges saw):

 1. dashes: two wires of a span within about a pixel of each other rasterise into one line whose gap opens and shuts from column to
    column ("pale dashes ... blink between frames"). Each frame (rest, sway_f0, sway_f2) is drawn at the close look (34.2 px per
    cell) and at play zoom (19.2 px per cell) with no anti-aliasing beyond the cable's own alpha (a pixel draws when its centre is
    inside a ribbon, at the alpha of the texture row it samples, box-filtered over the pixel's footprint). Across the span's inner
    80%, each pixel column (row, for a north-south span) is split into its wire runs (alpha over 0.5); a dash is a column whose run
    count differs from its neighbour's. blink counts the columns whose run count differs between sway_f0 and sway_f2. Works 0;
    fails 6 (three dashes; the planted arm reads 13 to 177).
 2. crossing: a wire drawn over another insulator than the two it ties to ("a flat bar laid along the crossarm over the other
    insulators"). Read on the art, not on the layout's own rule: a wire sample whose ribbon covers an opaque pixel of the mast PNG
    within 0.12 cell of another insulator's tip column, from 0.30 under its tip to its tip. Works 0; fails 1.
 2b. clearance: a wire that passes above another insulator than its own two stands clear of that insulator's art top by a
    visible gap, in pixels at play zoom (live look of the fix, Steve3 2026-12-15: the Futuristic upper wire left the tall centre
    insulator level and lay on the side insulator's cap, 0.5 px above it). Works 1.5 px (MinStrandGap); fails 0.5 px.
 3. fused: the longest stretch (cells along the span) where two wires' centres are closer than one wire width ("a span thickens
    into a black bar for about a cell before the mast"). Works 0; fails 0.5.
 4. fallen over the mast: a fallen wire's points drawn overhead (before FallenHangSplit) under the crossarm and over the mast's body
    (MastBodyTable, measured from the art: tools/mast_body_table.py --check runs first) ("the middle wire runs straight down the
    middle of the mast's face", "the fallen wires cross sideways over the front of the pole shaft"). Works 0; fails 3. A point drawn
    at the ground queue still shows wherever the mast's art is clear, so drawing it under the mast hides only what the mast covers.
 5. cut end: the frayed tip's drawn band (its height times the band share measured here from its PNG in the drawn crop) as a share
    of the fallen wire's width ("an orange blob about twice as wide as the thin black wire"). Works 1.0; fails 1.8. And the tip art
    is the look's own cable family: no look draws the extension cord's orange end. The dead cut end (drawn by the ground layer) reads
    the same, against the walk build's floor-cord dead decal at the floor cord's size ("cut wire ends tipped with orange blobs" on the
    dead ends of the fix's fourth look).
 6. Futuristic colour: the cable texels' mean colour (alpha over 200): saturation works 0.06, fails 0.19 (the teal source); value
    works 0.72, fails 0.46 ("a saturated teal, another colour from the pale steel masts").
 The judges' "coarse pixel staircases" are not read here: RimWorld samples the cable trilinear with 2x anisotropic filtering
(ModContentLoader), which this raster's box filter matches, and on it the walk build's Scrapper edge moves 0.38 px per column, as
the capture's does; a per-column reading cannot see the defect, so the live look decides it.
The planted arm must read FAIL on each reading the judges named for that look (JUDGED, at either zoom); its other readings print
for reference. Readings decide by two_readings.decide; an UNDECIDED reading names its look: the live captures of the eight stations and a fresh
judge (walk_look.py judge). Exit 0 all hold, 1 any fails, 2 could not look.

    python3 src/RimMandrake/GimmeSomeSlack/selftest_gss_span_raster.py [--dump look_dump.json]
"""
import colorsys
import json
import math
import os
import re
import subprocess
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import two_readings as TR  # noqa: E402

TEX = os.path.join(HERE, "Textures", "RimMandrake", "GimmeSomeSlack")
STY = os.path.join(TEX, "Aerial", "Styles")
LOOK = "the live captures of the eight span and fallen stations (gss_span_width_capture.py) and a fresh judge (walk_look.py judge)"
ZOOMS = {"close": 34.2, "play": 920 / 48.0}
LINES = {"dashes": (0, 6), "blink": (0, 6), "crossing": (0, 1), "fused": (0.0, 0.5), "fallen_over_mast": (0, 3),
         "fray_band": (1.0, 1.8), "steel_sat": (0.06, 0.19), "steel_val": (0.72, 0.46),
         "clearance": (1.5, 0.5)}
# The readings the judges of 2026-12-15 named for each look (named by 2 or 3 of 3 passes, walk_look.md): the planted arm must FAIL these.
# the dead cut end the walk build drew: the floor cord's dead decal of the look's floor style (CordMaterials FrayDead), at CordBuilder.FrayScale
OLD_DEAD_FRAY = {"Scrapper": "EndFrayed_Dead", "Industrial": "Styles/StarWars/EndFrayed_Dead", "Modern": "Styles/ExtCord/EndFrayed_Dead",
                 "Futuristic": "Styles/Cybertek/EndFrayed_Dead"}
JUDGED = {"Scrapper": {"dashes", "crossing", "fallen_over_mast", "fray_band"},
          "Industrial": {"dashes", "crossing", "fallen_over_mast", "fray_band"},
          "Modern": {"fused", "crossing", "fallen_over_mast", "fray_band"},
          "Futuristic": {"dashes", "crossing", "fallen_over_mast", "steel_sat", "steel_val"}}


def tips_from_table():
    t = open(os.path.join(HERE, "Source", "Aerial", "PoleGeometryTable.cs"), encoding="utf-8").read()
    body = t[t.index("Insulators()"):]
    out = {}
    for key, vecs in re.findall(r'd\["(\w+)/RM_AerialMast"\] = new\[\] \{ (.*?) \};', body):
        out[key] = [(float(x), float(z)) for x, z in re.findall(r"Vector2\((-?[\d.]+)f, (-?[\d.]+)f\)", vecs)]
    return out


def mast_alpha(look):
    im = Image.open(os.path.join(STY, look, "AerialMast.png")).convert("RGBA")
    return im.split()[3], im.size


def ribbon_quads(strand):
    """[(p0l, p0r, p1r, p1l, hw0, hw1, c0, c1)] for each segment: the ribbon edges as SpanMesh writes them (normals from prev/next)."""
    pts = strand["pts"]
    n = len(pts)
    edges = []
    for i in range(n):
        a = pts[max(0, i - 1)]
        b = pts[min(n - 1, i + 1)]
        tx, tz = b[0] - a[0], b[1] - a[1]
        tl = math.hypot(tx, tz) or 1.0
        nx, nz = -tz / tl, tx / tl
        x, z, hw = pts[i]
        edges.append(((x + nx * hw, z + nz * hw), (x - nx * hw, z - nz * hw), (x, z), hw, (nx, nz)))
    return edges


def raster(strands, ppc, x0, z1, w, h, profile):
    """alpha image (list of rows) of the strands: a pixel draws when its centre is inside a segment's quad; its alpha is the texture
    profile's mean over the pixel's footprint across the ribbon."""
    img = [[0.0] * w for _ in range(h)]
    np_ = len(profile)
    for s in strands:
        e = ribbon_quads(s)
        for i in range(len(e) - 1):
            (l0, r0, c0, hw0, n0), (l1, r1, c1, hw1, n1) = e[i], e[i + 1]
            poly = [l0, l1, r1, r0]
            xs = [p[0] for p in poly]
            zs = [p[1] for p in poly]
            px0, px1 = int(math.floor((min(xs) - x0) * ppc)), int(math.ceil((max(xs) - x0) * ppc))
            py0, py1 = int(math.floor((z1 - max(zs)) * ppc)), int(math.ceil((z1 - min(zs)) * ppc))
            for py in range(max(0, py0), min(h, py1 + 1)):
                for px in range(max(0, px0), min(w, px1 + 1)):
                    X = x0 + (px + 0.5) / ppc
                    Z = z1 - (py + 0.5) / ppc
                    if not inside(poly, X, Z):
                        continue
                    # across-ribbon coordinate: signed distance from the segment's centre line over the half width
                    dx, dz = c1[0] - c0[0], c1[1] - c0[1]
                    L = math.hypot(dx, dz) or 1.0
                    t = max(0.0, min(1.0, ((X - c0[0]) * dx + (Z - c0[1]) * dz) / (L * L)))
                    hw = hw0 + (hw1 - hw0) * t
                    d = (-(X - c0[0]) * dz + (Z - c0[1]) * dx) / L
                    v = 0.5 + 0.5 * d / max(1e-9, hw)
                    foot = 0.5 / (ppc * 2 * max(1e-9, hw))   # half a pixel, as a share of the ribbon's width
                    a0, a1 = max(0, int((v - foot) * np_)), min(np_ - 1, int((v + foot) * np_))
                    a = sum(profile[a0:a1 + 1]) / (a1 - a0 + 1)
                    img[py][px] = 1 - (1 - img[py][px]) * (1 - a)
    return img


def inside(poly, x, z):
    sign = 0
    for i in range(len(poly)):
        ax, az = poly[i]
        bx, bz = poly[(i + 1) % len(poly)]
        c = (bx - ax) * (z - az) - (bz - az) * (x - ax)
        if abs(c) < 1e-15:
            continue
        s = 1 if c > 0 else -1
        if sign == 0:
            sign = s
        elif s != sign:
            return False
    return True


def frame_box(span):
    a, b = span["a"], span["b"]
    x0, x1 = min(a[0], b[0]) - 1.0, max(a[0], b[0]) + 1.0
    z0, z1 = min(a[1], b[1]) + 1.5, max(a[1], b[1]) + 4.0
    return x0, x1, z0, z1


def runs_along(img, span, ppc, x0, z1):
    """The run count per scan line across the span's inner 80% (columns for a span mostly east-west, rows otherwise)."""
    a, b = span["a"], span["b"]
    horiz = abs(b[0] - a[0]) >= abs(b[1] - a[1])
    out = []
    if horiz:
        lo, hi = sorted((a[0], b[0]))
        c0, c1 = int((lo + 0.1 * (hi - lo) - x0) * ppc), int((lo + 0.9 * (hi - lo) - x0) * ppc)
        for c in range(c0, c1):
            col = [img[r][c] > 0.5 for r in range(len(img))]
            out.append(count_runs(col))
    else:
        lo, hi = sorted((a[1], b[1]))
        # a north-south span's wires hang down the screen from z + insulator height; scan rows over its inner length
        r0, r1 = int((z1 - (hi + 3.2 - 0.1 * (hi - lo))) * ppc), int((z1 - (lo + 3.2 + 0.1 * (hi - lo))) * ppc)
        for r in range(max(0, r0), min(len(img), r1)):
            out.append(count_runs([v > 0.5 for v in img[r]]))
    return out


def count_runs(bits):
    n, prev = 0, False
    for b in bits:
        if b and not prev:
            n += 1
        prev = b
    return n


def span_readings(span, arm, profile, ppc):
    x0, x1, z0, z1 = frame_box(span)
    # a north-south span's wires hang from z + 3.2 down past the lower mast's z: frame from its lowest wire
    if abs(span["b"][0] - span["a"][0]) < abs(span["b"][1] - span["a"][1]):
        z0 = min(span["a"][1], span["b"][1]) + 2.0
    w, h = int((x1 - x0) * ppc) + 1, int((z1 - z0) * ppc) + 1
    imgs = {f: raster(span["arms"][arm][f], ppc, x0, z1, w, h, profile) for f in ("rest", "sway_f0", "sway_f2")}
    runs = {f: runs_along(imgs[f], span, ppc, x0, z1) for f in imgs}
    dashes = max(sum(1 for i in range(1, len(r)) if r[i] != r[i - 1]) for r in runs.values())
    blink = sum(1 for p, q in zip(runs["sway_f0"], runs["sway_f2"]) if p != q)
    return dashes, blink, imgs["rest"], (x0, z1)


def fused(span, arm, width):
    """The longest stretch (cells, along x for an east-west span) where two strands' centres are under one width apart."""
    strands = span["arms"][arm]["rest"]
    if len(strands) < 2:
        return 0.0
    a, b = span["a"], span["b"]
    horiz = abs(b[0] - a[0]) >= abs(b[1] - a[1])
    k = 0 if horiz else 1
    lo, hi = sorted((a[k], b[k]))

    def at(s, q):
        p = s["pts"]
        for i in range(1, len(p)):
            if (p[i - 1][k] - q) * (p[i][k] - q) <= 0 and p[i][k] != p[i - 1][k]:
                t = (q - p[i - 1][k]) / (p[i][k] - p[i - 1][k])
                return (p[i - 1][0] + (p[i][0] - p[i - 1][0]) * t, p[i - 1][1] + (p[i][1] - p[i - 1][1]) * t)
        return None

    best = run = 0.0
    q = lo - 1.0
    while q <= hi + 1.0:
        ps = [at(s, q) for s in strands]
        ps = [p for p in ps if p]
        close = any(math.hypot(ps[i][0] - ps[j][0], ps[i][1] - ps[j][1]) < width
                    for i in range(len(ps)) for j in range(i + 1, len(ps)))
        run = run + 0.01 if close else 0.0
        best = max(best, run)
        q += 0.01
    return best


def crossings(span, arm, look, tips, alpha_size):
    """Wires drawn over another insulator's opaque art than their own two (read on the PNG)."""
    alpha, (aw, ah) = alpha_size
    n = 0
    for s in span["arms"][arm]["rest"]:
        pts = densify(s["pts"], 0.01)
        for end, own in ((span["a"], s["insA"]), (span["b"], s["insB"])):
            hit = set()
            for (x, z, hw) in pts:
                dx, dz = x - end[0], z - end[1]
                for j, (tx, tz) in enumerate(tips):
                    if j == own:
                        continue
                    for off in (-hw, 0.0, hw):
                        px, pz = dx, dz + off
                        if abs(px - tx) < 0.12 and tz - 0.30 <= pz <= tz:
                            c, r = int(px * 128 + aw / 2), int((3.5 - pz) * 128)
                            if 0 <= c < aw and 0 <= r < ah and alpha.getpixel((c, r)) > 128:
                                hit.add(j)
            n += len(hit)
    return n


def clearance(span, arm, tips):
    """The least gap (px at play zoom) between a wire's lower edge and the art top of another insulator it passes above, within
    that insulator's column (0.09 cell either side); 99 when no wire passes above another."""
    best = 99.0
    for s in span["arms"][arm]["rest"]:
        pts = densify(s["pts"], 0.01)
        for end, own in ((span["a"], s["insA"]), (span["b"], s["insB"])):
            for (x, z, hw) in pts:
                dx, dz = x - end[0], z - end[1]
                for j, (tx, tz) in enumerate(tips):
                    if j != own and abs(dx - tx) < 0.09 and dz - hw > tz - 0.12:
                        best = min(best, (dz - hw - tz) * ZOOMS["play"])
    return best


def densify(pts, step):
    """The strand's points with more between them, no two further apart than step (cells); each point keeps all its components."""
    out = [pts[0]]
    for p, q in zip(pts, pts[1:]):
        n = max(1, int(math.ceil(math.hypot(q[0] - p[0], q[1] - p[1]) / step)))
        out += [[p[k] + (q[k] - p[k]) * i / n for k in range(len(p))] for i in range(1, n + 1)]
    return out


def body_covers(body, dx, dz, hw):
    if dz >= body["top"]:
        return False
    rows = body["rows"]
    best, l, r = 9.0, 0.0, 0.0
    for i in range(0, len(rows) - 2, 3):
        d = abs(rows[i] - dz)
        if d < best:
            best, l, r = d, rows[i + 1], rows[i + 2]
    if best > 0.05 or (l == 0 and r == 0):
        return False
    return l - hw < dx < r + hw


def fallen_readings(look, v):
    over = {"planted": 0, "production": 0}
    hw = v["fallenWidth"] / 2
    for f in v["fallen"]:
        bx, bz = f["base"]
        for seed in f["seeds"]:
            for arm in ("planted", "production"):
                for lay in seed[arm]:
                    pts = lay["pts"]
                    for i in range(1, lay["split"]):
                        if body_covers(v["body"], pts[i][0] - bx, pts[i][1] - bz, hw):
                            over[arm] += 1
    return over


def fray_band(rel):
    im = Image.open(os.path.join(TEX, rel + ".png")).convert("RGBA")
    a = im.split()[3]
    w, h = im.size
    x0 = int(0.56 * w)
    rows = [y for y in range(h) if any(a.getpixel((x, y)) > 128 for x in range(x0, w))]
    return (rows[-1] - rows[0] + 1) / h


def decide(name, value):
    works, fails = LINES[name]
    v, why = TR.decide(value, works, fails, LOOK, name)
    return v, why


def main(argv):
    if not os.path.isdir(STY) or not os.path.exists(os.path.join(STY, "Modern", "AerialMast.png")):
        print("COULD NOT LOOK: the mast art is missing (a slim clone holds no media: scratch_clone.py shape . --full)")
        return 2
    r = subprocess.run([sys.executable, os.path.join(HERE, "tools", "mast_body_table.py"), "--check"], capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode:
        return r.returncode
    if "--dump" in argv:
        data = json.load(open(argv[argv.index("--dump") + 1]))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            dump = os.path.join(tmp, "look.json")
            r = subprocess.run([sys.executable, os.path.join(HERE, "selftest_gimmesomeslack.py"), "--no-export", "--look-dump", dump],
                               capture_output=True, text=True)
            if not os.path.exists(dump):
                print("COULD NOT LOOK: SelfTest --look-dump wrote nothing (rc %d)\n%s" % (r.returncode, (r.stdout + r.stderr)[-2000:]))
                return 2
            data = json.load(open(dump))
    tips = tips_from_table()
    fails, undecided = [], []

    def note(label, name, value, planted=None, judged=False):
        v, why = decide(name, value)
        pv = decide(name, planted)[0] if planted is not None else None
        line = "%s %s: %s %.3g" % (v, label, name, value) + ("" if planted is None else " (planted %.3g reads %s)" % (planted, pv))
        print(line)
        if v == TR.FAIL:
            fails.append(label + " " + name)
        elif v == TR.UNDECIDED:
            undecided.append(label + " " + name)
            print("     " + why)
        if judged and pv != TR.FAIL:
            print("FAIL %s: the planted arm reads %s on %s, so the instrument cannot see what the judges saw" % (label, pv, name))
            fails.append(label + " " + name + " planted")

    for look, v in data["looks"].items():
        cab = v["cable"]
        if "missing" in cab:
            print("COULD NOT LOOK: %s cable art %s" % (look, cab["missing"]))
            return 2
        prod_profile, src_profile = cab["profile"], cab["srcProfile"]
        art = mast_alpha(look)
        J = JUDGED[look]
        for span in v["spans"]:
            ew = span["name"] == "ew"
            worst_pd = 0
            for zoom, ppc in ZOOMS.items():
                pd, pb, pimg, _o = span_readings(span, "planted", src_profile, ppc)
                d, b, img, (x0, z1) = span_readings(span, "production", prod_profile, ppc)
                label = "%s %s %s" % (look, span["name"], zoom)
                worst_pd = max(worst_pd, pd)
                note(label, "dashes", d, pd)
                note(label, "blink", b, pb)
            if ew and "dashes" in J and decide("dashes", worst_pd)[0] != TR.FAIL:
                print("FAIL %s ew: the planted arm reads %d dashes at its worst zoom, so the instrument cannot see what the judges saw"
                      % (look, worst_pd))
                fails.append(look + " ew dashes planted")
            pc, cc = crossings(span, "planted", look, tips[look], art), crossings(span, "production", look, tips[look], art)
            lab = "%s %s" % (look, span["name"])
            note(lab, "crossing", cc, pc, ew and "crossing" in J)
            note(lab, "clearance", clearance(span, "production", tips[look]), clearance(span, "planted", tips[look]))
            note(lab, "fused", fused(span, "production", v["width"]), fused(span, "planted", v["width"]), ew and "fused" in J)
        over = fallen_readings(look, v)
        note(look + " fallen", "fallen_over_mast", over["production"], over["planted"], "fallen_over_mast" in J)
        fr = v["fray"]
        band = fray_band(fr["tex"])
        if abs(band - fr["band"]) > 0.02:
            print("FAIL %s fray: FrayBandFrac %.3f, the PNG %s measures %.3f" % (look, fr["band"], fr["tex"], band))
            fails.append(look + " fray band table")
        note(look + " fray", "fray_band", fr["height"] * band / v["fallenWidth"], data["frayScaleOld"] * band / v["fallenWidth"],
             "fray_band" in J)
        # the dead cut end (the ground layer's tip): the walk build drew the floor cord's dead decal at the floor cord's size
        fd = v["frayDead"]
        dband = fray_band(fd["tex"])
        if abs(dband - fd["band"]) > 0.02:
            print("FAIL %s dead fray: FrayBandFrac %.3f, the PNG %s measures %.3f" % (look, fd["band"], fd["tex"], dband))
            fails.append(look + " dead fray band table")
        old_dead = OLD_DEAD_FRAY[look]
        note(look + " dead fray", "fray_band", fd["height"] * dband / v["fallenWidth"],
             data["frayScaleOld"] * fray_band(old_dead) / v["fallenWidth"], "fray_band" in J)
        if "ExtCord" in fd["tex"] or "Live" in fd["tex"]:
            print("FAIL %s dead fray: the dead tip is %s, not the look's own dead end" % (look, fd["tex"]))
            fails.append(look + " dead fray family")
        if "ExtCord" in fr["tex"]:
            print("FAIL %s fray: the tip is the extension cord's (%s)" % (look, fr["tex"]))
            fails.append(look + " fray family")
        if look == "Futuristic":
            hsv = colorsys.rgb_to_hsv(*[c / 255.0 for c in cab["rgb"]["mean"]])
            src = colorsys.rgb_to_hsv(*[c / 255.0 for c in cab["srcRgb"]["mean"]])
            note("Futuristic cable", "steel_sat", hsv[1], src[1], True)
            note("Futuristic cable", "steel_val", hsv[2], src[2], True)
    for u in undecided:
        print("UNDECIDED (the look decides): " + u)
    print("%s: %d fail(s), %d undecided" % ("FAIL" if fails else "PASS", len(fails), len(undecided)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
