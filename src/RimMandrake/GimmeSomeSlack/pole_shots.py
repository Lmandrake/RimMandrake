"""pole_shots.py -- screenshot every review station that holds a mast, in every look through the bridge, for eyeballing pole art.

    python.exe src/RimMandrake/GimmeSomeSlack/pole_shots.py [OUTDIR]     # default D:\\ClaudeWork\\rimmandrake\\scratch\\mc_poles
Per look x station: one station frame (rect_of(s,2)) and one close-up on the first mast (16x6 cells, zoomed to root size 11).
Needs the review map built (human_review.py --build). Leaves the style on the LAST look in LOOKS_ORDER.
"""
import sys as _rm_sys, pathlib as _rm_pl  # noqa: E401
_rm_sys.path.insert(0, str(_rm_pl.Path(__file__).resolve().parents[3] / "src" / "RimMandrake" / "Utils"))
from rmpaths import rm_path, rm_str, rm_win  # noqa: E402,F401  (data root: rmpaths.py)
import argparse
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import human_review as HR  # noqa: E402
import run_live as RL  # noqa: E402

LOOKS_ORDER = ["StarWars", "StarWarsJawa", "ExtensionCord", "Cybertek"]


def default_look_masts(s):
    """The masts of station s that follow the global look: a mast tuple's 4th field is a STORED look (stations 6 and 10
    build theirs through the style verbs), which `set:style` leaves alone by design -- shooting those under every look
    filename gave four identical pictures labelled as four looks (review 8.9)."""
    return [m for m in s.get("masts") or [] if not (len(m) >= 4 and m[3])]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("outdir", nargs="?", default=None, help="output directory for pole screenshots (default: scratch/mc_poles)")
    a = ap.parse_args(argv)
    out = a.outdir or rm_win("scratch", "mc_poles")
    os.makedirs(out, exist_ok=True)
    S = HR.station_list()
    R = HR.Review(RL.LiveBridge(), None)
    for style in LOOKS_ORDER:
        R.B.probe("set:style=%s" % style)
        time.sleep(1.5)
        # the stations were renumbered on the 33-station map (stations 7-9 hold no mast now): take every station with a mast
        # that follows the global look (a stored-look mast does not change with set:style)
        for s in [x for x in S if default_look_masts(x)]:
            n = s["n"]
            mx, mz = HR.g(s, default_look_masts(s)[0][1])
            rects = {"st": HR.rect_of(s, 2), "m0": (mx - 2, mz - 1, 16, 6)}
            for k, r in rects.items():
                R.B.call("jawa/clear_ui", all=True)
                R.B.call("rimworld/frame_cell_rect", x=r[0], z=r[1], width=r[2], height=r[3], paddingCells=1)
                time.sleep(3.0)
                name = "pole_%s_s%d_%s" % (style, n, k)
                res = R.B.call("rimworld/screenshot_cell_rect", x=r[0], z=r[1], width=r[2], height=r[3], paddingCells=1, fileName=name, rootSize=11 if k == "m0" else 24)
                res["filePath"] = res.get("filePath") or res.get("path") or res.get("savedPath")
                src = res.get("filePath")
                for _ in range(10):
                    if src and os.path.exists(src):
                        break
                    time.sleep(0.5)
                if not (src and os.path.exists(src)):
                    print("%s: no screenshot file (%s)" % (name, res))
                    continue
                shutil.copyfile(src, os.path.join(out, name + ".png"))
                print(name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
