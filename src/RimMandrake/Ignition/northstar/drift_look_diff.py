"""Read drift_look.py's picture pairs and say whether the painted smoke moves while the game runs and holds still while
it is paused (item RIMMANDRAKE_MAKE_IGNITION_SMOKE_DRIFT_AND_SIGN_THE_SKY_PALL). No game.

    python3 drift_look_diff.py <drift_look.json> [--plant-static]

For each pair: the mean absolute pixel change (0..255, RGB) over the plume band (source row +-8 cells, 3..40 cells
downwind) and over a control band with no smoke (the station's bottom 6 rows, wind labels only). A moving pair counts
only when no painted-smoke rebuild fell between its pictures (paintRebuilds equal), so the change it shows is the flow
sheets' pan and nothing else that the paint draws. Limits (the instrument's own, not the owner's bars):
  STILL_MAX 0.5   a paused pair: under half a colour level on average in the plume band (a frozen frame reads 0)
  MOVE_MIN  0.1   a moving pair: a change in the plume band above the instrument's noise floor (the still pairs and the
                  control bands of the first live run, 2026-12-05, read 0.000 in all 6 + 8 cases; one 30-tick moving
                  pair reads 0.27 to 0.45). This check proves the pan reaches the screen; whether the drift reads as
                  moving smoke is the judge's call, on drift_frames.py's frames. (An earlier 1.0 had no source.) ...
  RATIO_MIN 4.0   ... and at least 4 times the control band's change (plant sway and the fire alone do not pass)
--plant-static compares each 'moving' pair's first picture with itself: a stand-in for a build whose sheets do not pan;
the check must go RED on it.
Prints one line per pair, the worst value of each limit with its case count, and DRIFT_LOOK: PASS|FAIL.
"""
import json
import os
import subprocess
import sys

from PIL import Image
import numpy as np

STILL_MAX, MOVE_MIN, RATIO_MIN = 0.5, 0.1, 4.0
ZOOM = 24
H = 44
SOURCE = {"grass": (17, 21), "tar": (10, 21)}


def wsl(p):
    if p and len(p) > 2 and p[1] == ":":
        return subprocess.check_output(["wslpath", "-u", p], text=True).strip()
    return p


def load(p):
    return np.asarray(Image.open(wsl(p)).convert("RGB"), dtype=np.float32)


def band(img, x0, x1, z0, z1):
    """Station cells x0..x1, z0..z1 (z up) -> the pixel block."""
    zoom = img.shape[1] / 60.0
    r0, r1 = int((H - 1 - z1) * zoom), int((H - z0) * zoom)
    return img[max(r0, 0):r1, int(x0 * zoom):int((x1 + 1) * zoom)]


def change(a, b, row):
    sx, sz = SOURCE[row]
    plume = float(np.abs(band(a, sx + 3, min(sx + 40, 59), sz - 8, sz + 8) - band(b, sx + 3, min(sx + 40, 59), sz - 8, sz + 8)).mean())
    ctrl = float(np.abs(band(a, 0, 59, 0, 5) - band(b, 0, 59, 0, 5)).mean())
    return plume, ctrl


def main(argv):
    log = json.load(open(argv[0], encoding="utf-8"))
    plant = "--plant-static" in argv
    still_worst, move_worst, ratio_worst, n_still, n_move, bad = 0.0, None, None, 0, 0, []
    for m in log["motion"]:
        for row in ("grass", "tar"):
            a, b = m["still"][0][row], m["still"][1][row]
            p, c = change(load(a), load(b), row)
            n_still += 1
            still_worst = max(still_worst, p)
            print("STILL try %d %s plume %.3f control %.3f" % (m["try"], row, p, c))
            if p > STILL_MAX:
                bad.append("still try %d %s %.3f > %.1f" % (m["try"], row, p, STILL_MAX))
            if m["rebuilds_before"] != m["rebuilds_after"]:
                print("MOVING try %d %s skipped: a rebuild fell between (%s -> %s)" % (m["try"], row, m["rebuilds_before"], m["rebuilds_after"]))
                continue
            b2, c2 = m["moving"][0][row], m["moving"][1][row]
            p, c = change(load(b2), load(b2 if plant else c2), row)
            ratio = p / max(c, 1e-3)
            n_move += 1
            move_worst = p if move_worst is None else min(move_worst, p)
            ratio_worst = ratio if ratio_worst is None else min(ratio_worst, ratio)
            print("MOVING try %d %s plume %.3f control %.3f ratio %.1f" % (m["try"], row, p, c, ratio))
            if p < MOVE_MIN or ratio < RATIO_MIN:
                bad.append("moving try %d %s plume %.3f ratio %.1f" % (m["try"], row, p, ratio))
    print("still: worst %.3f, limit <= %.1f, %d pairs" % (still_worst, STILL_MAX, n_still))
    print("moving: worst %s, limit >= %.1f; worst ratio %s, limit >= %.1f; %d pairs" % (
        None if move_worst is None else "%.3f" % move_worst, MOVE_MIN,
        None if ratio_worst is None else "%.1f" % ratio_worst, RATIO_MIN, n_move))
    if n_move == 0:
        bad.append("no moving pair without a rebuild between: unread")
    print("DRIFT_LOOK: %s%s" % ("FAIL " if bad else "PASS", "; ".join(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
