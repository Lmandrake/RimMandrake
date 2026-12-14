#!/usr/bin/env python3
# selftest-tier: default
"""T_LEVELS_AT_GLANCE (bar levels_told_apart): at play zoom, the Wrecked and the Kludged picture of each machine line differ over
enough of the machine for a player to tell them apart.

    python3 src/RimMandrake/WreckedMachines/selftest_wm_levels_at_glance.py [--mod <a WreckedMachines folder>] [--no-plant] [-v]

The danger: a Kludged picture whose patches differ from the Wrecked picture's holes only in detail that the play-zoom view
loses. The sealed live_game look LOOK-WreckedMachines-live_game-1-668060 (capture rows_11_15, 2026-12-13) saw the Wrecked and
the Kludged psychic emanator as the same small rust-brown tripod at play zoom, while every larger line read apart.

THE READING. Each level's picture (south, or the single picture of a machine that does not turn) is drawn at its def's
drawSize at GLANCE samples a cell, over each ground of GROUNDS. Each sample is about one 8 x 8 px block of the screen at play
zoom (64 px a cell), the smallest spot a player sees at a glance. A sample differs when its CIE Lab distance between the two
levels is more than SPOT_DE. The reading is the area, in cells, of the samples that differ, on the ground where it is smallest
and at the overall shade where it is smallest: the Wrecked picture is also drawn at SHADES shades between 1/k and k, k the
planted row's shade, because a whole picture lighter or darker by no more than the planted row is the difference that the
planted row says a player does not read as another level (on a mid-tone picture, mean L* about 30, a 1.35 shade alone moves
most samples past SPOT_DE: the redrawn distillery, granulator and machining bay of 2026-12-13 read their planted row at 0.875,
1.547 and 1.156 cells, above the works reading, and the check called them FAIL the wrong way round).

THE TWO READINGS (src/RimMandrake/Utils/two_readings.py), both measured in this run:
  works  the smallest reading of the other lines that the same look saw read apart at play zoom (SEEN_APART), or the
         machine's own footprint (the area of its samples) when that is smaller: no picture can differ over more than all
         of itself, so a small machine must differ over most of its body (a player tells a small thing apart by colour).
  fails  the planted row of sc_three_looks_rows on this line: the Wrecked picture against itself drawn lighter
         (RM_WreckedMachinesProof.PlantLighten), the row that a reader must call not told apart.
When `fails` is not below `works`, the two readings do not order the scale and the line is UNDECIDED (the look decides).
A line PASSES when its reading stands clearly on the works side and FAILS when it stands clearly on the fails side. A reading
between them is UNDECIDED: the look that decides it is the rows capture of sc_three_looks_rows read by a fresh judge.

Exit 0 every line PASS; 1 a line FAIL; 3 a line UNDECIDED and none FAIL; 2 COULD NOT LOOK (a def, a picture or a library cannot
be read). The planted faults at the end (on by default; --no-plant skips them) show the check able to fail: a Kludged picture
replaced by its Wrecked picture, and by the Wrecked picture drawn lighter, each read FAIL on every line.
"""
import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))

GLANCE = 8            # samples a cell: one sample is an 8 x 8 px block of the screen at play zoom (64 px a cell)
SPOT_DE = 15.0        # CIE Lab distance of one sample that a player sees differ at a glance (about three just-noticeable steps
                      # of 5; a patch against a hole stands far above it. A whole picture's shade change is taken out by
                      # SHADES, not by this distance: on mid-tone art a 1.35 shade alone stands above it)
COVER = 0.5           # a sample is part of the machine when either picture covers at least half of it (a sample mostly of
                      # ground reads as ground: the emanator's legs are one sample wide, and its whole picture, seen apart
                      # from the Wrecked one by the look, read 0.14 cells over 0.67 with a quarter, 0.14 over 0.39 with a half)
GROUNDS = {"sand": (176, 150, 112), "soil": (112, 90, 66), "rock_floor": (58, 54, 58)}   # sRGB of the scene's grounds
PLANT_LIGHTEN = 1.35  # RM_WreckedMachinesProof.PlantLighten: the planted row's shade (read from the C# when it can be)
SHADES = 33           # overall shades of the Wrecked picture tried between 1/k and k, k the planted row's shade (1 included).
                      # The reading is a least over the shades, so a coarse grid reads high: 2026-12-14, against 129 shades,
                      # 9 read a line up to 7% high, 17 to 65 at most 3%; no verdict moved from 9 to 129 (33: about 4 s a run)
LOOK = "the rows capture of sc_three_looks_rows, read by a fresh judge"
# The lines that LOOK-WreckedMachines-live_game-1-668060 (2026-12-13, captures rows_02_05 to rows_16_20) saw read apart at play
# zoom: the controls of `works`. The emanator is not one: that look saw its Wrecked and Kludged pictures as the same.
SEEN_APART = ("alloyforge", "ammopress", "assembler", "autofarmer", "autoloom", "biofuelrefinery", "cannery", "conveyoroven",
              "crematorium", "distillery", "drill", "fishfarm", "granulator", "machiningbay", "masonrysaw", "mincer",
              "neutroamine", "powercell", "smelter")


class CouldNotLook(Exception):
    pass


def plant_lighten(mod):
    p = os.path.join(mod, "Source", "RM_WreckedMachinesProof.cs")
    try:
        m = re.search(r"PlantLighten\s*=\s*([0-9.]+)f", open(p, encoding="utf-8").read())
    except OSError:
        m = None
    return float(m.group(1)) if m else PLANT_LIGHTEN


def _defs(mod):
    """({name: ThingDef element} for every ThingDef with a defName or a Name, [lines]) of the mod's Defs."""
    things, named, lines = {}, {}, []
    for dp, _dn, fn in os.walk(os.path.join(mod, "Defs")):
        for f in sorted(fn):
            if not f.endswith(".xml"):
                continue
            try:
                root = ET.parse(os.path.join(dp, f)).getroot()
            except (OSError, ET.ParseError) as e:
                raise CouldNotLook("%s: %s" % (f, e))
            for d in root:
                if d.tag == "ThingDef":
                    if d.get("Name"):
                        named[d.get("Name")] = d
                    if d.findtext("defName"):
                        things[d.findtext("defName").strip()] = d
                elif d.tag.endswith("RM_MachineLineDef"):
                    lines.append({k: (d.findtext(k) or "").strip() for k in ("key", "wrecked", "kludged")})
    return things, named, lines


def _graphic(d, named, field):
    """A graphicData field of a ThingDef, inherited through ParentName (the nearest def that sets it)."""
    seen = set()
    while d is not None and id(d) not in seen:
        seen.add(id(d))
        v = d.findtext("graphicData/" + field)
        if v is not None and v.strip():
            return v.strip()
        d = named.get(d.get("ParentName") or "")
    return None


def picture(mod, things, named, defname):
    """(path of the level's south or single picture, (drawSize x, y)) or raises CouldNotLook."""
    d = things.get(defname)
    if d is None:
        raise CouldNotLook("no ThingDef %s" % defname)
    tex, cls = _graphic(d, named, "texPath"), _graphic(d, named, "graphicClass") or "Graphic_Single"
    size = _graphic(d, named, "drawSize") or "(1,1)"
    if not tex:
        raise CouldNotLook("%s draws no texPath" % defname)
    nums = [float(x) for x in re.findall(r"-?[0-9.]+", size)]
    ds = (nums[0], nums[1] if len(nums) > 1 else nums[0])
    base = os.path.join(mod, "Textures", *tex.split("/"))
    path = base + ("_south.png" if cls == "Graphic_Multi" else ".png")
    if not os.path.isfile(path):
        raise CouldNotLook("%s: no picture %s" % (defname, os.path.relpath(path, mod)))
    return path, ds


def _lab(rgb):
    import numpy as np
    a = rgb / 255.0
    a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = a @ m.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16.0 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def sample_size(ds):
    return tuple(max(1, round(axis * GLANCE)) for axis in ds)


def glance_pair(a, b, ds_a, ds_b):
    """Render each picture at its own size on one centered grid."""
    from PIL import Image
    sizes = sample_size(ds_a), sample_size(ds_b)
    canvas_size = tuple(map(max, zip(*sizes)))
    # Opposite parities put one picture half a sample off center. Align on
    # a double-resolution grid in that case, then average back to play zoom.
    scale = 2 if any((x - y) % 2 for x, y in zip(*sizes)) else 1
    canvas_pixels = tuple(axis * scale for axis in canvas_size)
    pictures = []
    for im, size in zip((a, b), sizes):
        pixels = tuple(axis * scale for axis in size)
        rendered = im.convert("RGBA").resize(pixels, Image.BOX)
        if pixels != canvas_pixels:
            canvas = Image.new("RGBA", canvas_pixels)
            canvas.paste(rendered, tuple((outer - inner) // 2 for outer, inner in zip(canvas_pixels, pixels)))
            rendered = canvas
        pictures.append(rendered.resize(canvas_size, Image.BOX) if scale == 2 else rendered)
    return pictures


def lighter(im, k):
    """The planted row's picture: the Wrecked picture with its colour times k (the shader's colour on the texture)."""
    import numpy as np
    from PIL import Image
    a = np.asarray(im.convert("RGBA"), dtype=float)
    a[..., :3] = np.clip(a[..., :3] * k, 0, 255)
    return Image.fromarray(a.round().astype("uint8"), "RGBA")


def footprint(a, ds):
    """Cells of the machine: its glance samples that the picture covers."""
    import numpy as np
    from PIL import Image
    g = a.convert("RGBA").resize(sample_size(ds), Image.BOX)
    return float((np.asarray(g)[..., 3] >= COVER * 255).sum()) / (GLANCE * GLANCE)


def _over(g, rgb, k=1.0):
    """Lab of the glance picture g, its colour times k, drawn over a ground of sRGB rgb."""
    import numpy as np
    a = np.asarray(g, dtype=float)
    col, al = np.clip(a[..., :3] * k, 0, 255), a[..., 3:] / 255.0
    return _lab(col * al + np.array(rgb, dtype=float) * (1 - al))


def reading(a, b, ds, k=PLANT_LIGHTEN, *, ds_b=None):
    """Cells of the machine whose glance samples differ by more than SPOT_DE, on the ground and at the overall shade of the
    picture a (SHADES shades from 1/k to k) where that area is smallest."""
    import numpy as np
    ga, gb = glance_pair(a, b, ds, ds if ds_b is None else ds_b)
    cover = np.maximum(np.asarray(ga)[..., 3], np.asarray(gb)[..., 3]) >= COVER * 255
    shades = sorted(set([1.0] + [float(x) for x in np.geomspace(1.0 / k, k, SHADES)])) if k > 1 else [1.0]
    least = None
    for rgb in GROUNDS.values():
        lb = _over(gb, rgb)
        for s in shades:
            de = np.linalg.norm(_over(ga, rgb, s) - lb, axis=-1)
            cells = float(((de > SPOT_DE) & cover).sum()) / (GLANCE * GLANCE)
            least = cells if least is None else min(least, cells)
    return least


def readings(mod, plant=None):
    """{line key: (reading, fails reading, drawSize, footprint)}. plant: None, "same" (each Kludged picture is its Wrecked picture) or
    "lighter" (each Kludged picture is the planted row's), to show the check able to fail."""
    try:
        import numpy  # noqa: F401
        from PIL import Image
    except ImportError as e:
        raise CouldNotLook("a library: %s" % e)
    things, named, lines = _defs(mod)
    if not lines:
        raise CouldNotLook("the onboarding table (Defs/MachineLines) holds no line")
    k = plant_lighten(mod)
    got = {}
    for ln in lines:
        wp, ds = picture(mod, things, named, ln["wrecked"])
        kp, ks = picture(mod, things, named, ln["kludged"])
        w = Image.open(wp).convert("RGBA")
        kl = Image.open(kp).convert("RGBA")
        lit = lighter(w, k)
        if plant == "same":
            kl, ks = w, ds
        elif plant == "lighter":
            kl, ks = lit, ds
        got[ln["key"]] = (reading(w, kl, ds, k, ds_b=ks), reading(w, lit, ds, k), ds, footprint(w, ds))
    return got


def verdicts(got, works_from=None, verbose=False):
    """[(line key, verdict, why)]: each line's reading against `works` (the smallest reading, in works_from, the shipped
    pictures, of the other lines that the look saw read apart: SEEN_APART, held to the machine's own footprint) and `fails`
    (its own planted row)."""
    try:
        from two_readings import decide
    except ImportError as e:
        raise CouldNotLook("a library: %s" % e)
    base = works_from or got
    out = []
    for key, (r, f, ds, fp) in sorted(got.items()):
        others = [v[0] for kk, v in base.items() if kk != key and kk in SEEN_APART]
        works = min(min(others), fp) if others else None
        what = "%s: the area that reads apart (cells)" % key
        if works is not None and f >= works:
            verdict, why = "UNDECIDED", ("UNDECIDED: %s %.3f: the planted row reads %.3f, not below the reading when it works (%.3f), "
                                         "so the two readings do not order it; the look that decides it: %s" % (what, r, f, works, LOOK))
        else:
            verdict, why = decide(r, works, f, LOOK, what=what)
        out.append((key, verdict, why))
        if verbose:
            print("  %-15s drawSize %-10s footprint %6.3f  reading %.3f  works %.3f  fails %.3f  %s"
                  % (key, ds, fp, r, works, f, verdict))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mod", default=HERE)
    ap.add_argument("--no-plant", action="store_true", help="skip the planted faults (each must FAIL; they run by default)")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    try:
        got = readings(a.mod)
        rows = verdicts(got, verbose=a.verbose)
        planted = [(p, verdicts(readings(a.mod, plant=p), works_from=got)) for p in ("same", "lighter")] if not a.no_plant else []
    except CouldNotLook as e:
        print("T_LEVELS_AT_GLANCE: COULD NOT LOOK: %s" % e)
        return 2
    for key, verdict, why in rows:
        if verdict != "PASS" or a.verbose:
            print("%s %s" % (verdict, why))
    bad = [r for r in rows if r[1] == "FAIL"]
    undecided = [r for r in rows if r[1] != "PASS" and r[1] != "FAIL"]
    rc = 1 if bad else (3 if undecided else 0)
    for p, prow in planted:
        missed = [r[0] for r in prow if r[1] != "FAIL"]
        print("planted %s: %s" % (p, "every line FAILS" if not missed else "NOT SEEN on %s" % ", ".join(missed)))
        if missed:
            rc = rc or 1
    print("T_LEVELS_AT_GLANCE: %s (%d lines, %d FAIL, %d UNDECIDED)"
          % ({0: "PASS", 1: "FAIL", 3: "UNDECIDED"}[rc], len(rows), len(bad), len(undecided)))
    return rc


if __name__ == "__main__":
    sys.exit(main())
