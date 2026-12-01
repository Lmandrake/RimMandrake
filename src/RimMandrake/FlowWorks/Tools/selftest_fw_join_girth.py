#!/usr/bin/env python3
"""selftest_fw_join_girth.py -- the Scrapper, Industrial and Futuristic Flange and Coupler stand proud of the pipe they join
(FLANGE_GIRTH_FIX_OTHER_LOOKS_STILL_SKINNY; the Modern look's twin is selftest_fw_modern_fit.py).

Each ring is drawn on a 128 px canvas at LiquidJoinRule.FlangeSize 0.5 cell. As shipped (86514cb72b) each was 33 px (Flange)
or 31 px (Coupler) across the pipe: 0.129 / 0.121 cell, thinner than the 0.136-cell bore of the universal pipe
(RM_PipePoleMath: 18 of 132 displayed px). Per look, for the installed art in Textures/RimMandrake/FlowWorks/Joins/<Look>/:

  pump_flange   the look's own pump end flange (PipeStyles.PumpTexPath) > RING_MIN x bore, so the coupler's upper bound
                is not vacuous.
  flange_girth  Flange across the pipe >= RING_MIN x bore. FAILS on the shipped ring (art_source/JoinsGirth/orig/).
  coupler_girth Coupler across the pipe >= RING_MIN x bore and <= that look's pump flange (a tank coupler no fatter than a
                pump's own flange). FAILS on the shipped ring; can-fail on the high side (stretched past the pump's).
  anchor        the profile along the pipe (opaque columns) equals the shipped ring's: the C# places the Flange flush to
                the quad's edge and the Coupler centred, so the widening must not move or resize it along the pipe.
  pinned        installed == girth_fit_looks.build pixel for pixel.

Whether the widened rings LOOK right (bolts round, no streaks) is a judge's call, recorded beside the art install.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
FW = HERE.parent
TEX = FW / "Textures"
JOINS = TEX / "RimMandrake/FlowWorks/Joins"
sys.path.insert(0, str(FW / "art_source" / "JoinsGirth"))
import girth_fit_looks as gl  # noqa: E402

gf = gl.gf
BORE = gf.BORE
RING_MIN = 1.3        # a flange ring stands proud of its pipe (selftest_fw_modern_fit.RING_MIN)
ALPHA = gf.ALPHA
PUMP = {"Scrapper": "Things/Building/FlowWorks/Machinery/RM_LiquidPump.png",
        "Industrial": "RimMandrake/FlowWorks/Pump/Industrial/RM_LiquidPump.png",
        "Futuristic": "RimMandrake/FlowWorks/Pump/Futuristic/RM_LiquidPump.png"}
fails = []


def want(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


def pump_flange_cells(look):
    """The look's pump: its widest end-flange extent across its east stub (outer 15% of the 1-cell sprite), cells."""
    a = np.asarray(Image.open(TEX / PUMP[look]).convert("RGBA"))[..., 3] > ALPHA
    return float(a[:, int(a.shape[1] * 0.85):].sum(0).max()) / a.shape[0]


def cols(im):
    a = np.asarray(im.convert("RGBA"))[..., 3] > ALPHA
    return np.where(a.any(0))[0].tolist()


def look_rows(look):
    pump = pump_flange_cells(look)
    want(pump > RING_MIN * BORE, "%s pump end flange is a real flange (%.3f cell > %.3f)" % (look, pump, RING_MIN * BORE))
    for piece, upper in (("Flange", None), ("Coupler", pump)):
        name = "%s %s" % (look, piece)
        orig = Image.open(gl.ORIG / look / (piece + ".png"))
        live = Image.open(JOINS / look / (piece + ".png"))

        def ok(c):
            return c >= RING_MIN * BORE and (upper is None or c <= upper)
        bar = ">= %.3f%s" % (RING_MIN * BORE, "" if upper is None else " and <= %.3f" % upper)
        s, l = gf.across_cells(orig), gf.across_cells(live)
        want(not ok(s), "%s girth FAILS on the shipped ring: %.3f cell (x%.2f bore), bar %s" % (name, s, s / BORE, bar))
        want(ok(l), "%s girth passes installed: %.3f cell (x%.2f bore), bar %s" % (name, l, l / BORE, bar))
        if upper is not None:
            fat = gf.across_cells(gl.build(look, piece, cells=upper + 0.03))
            want(not ok(fat), "%s can-fail: stretched to %.3f cell it is fatter than the pump's flange %.3f" % (name, fat, upper))
        want(cols(live) == cols(orig), "%s anchor: the profile along the pipe is the shipped ring's (columns %d..%d)"
             % (name, cols(orig)[0], cols(orig)[-1]))
        want(np.array_equal(np.asarray(gl.build(look, piece).convert("RGBA")), np.asarray(live.convert("RGBA"))),
             "%s installed == girth_fit_looks.build pixel for pixel" % name)


if __name__ == "__main__":
    for look in gl.LOOKS:
        look_rows(look)
    print("selftest_fw_join_girth.py: %d failure(s)" % len(fails))
    sys.exit(1 if fails else 0)
