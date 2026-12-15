#!/usr/bin/env python3
"""selftest_play_zoom_fit.py - the play-zoom calibration plans only rects that rimworld/screenshot_cell_rect accepts.

Measured on Steve3 (window 1028 x 720 px), 2026-12-15, at rootSize 22.5: get_camera_state's viewRect read 67 x 47 cells,
while the tool took a 64 x 45 rect and refused 66 x 40 and 64 x 48 ("Requested cell rectangle does not fit in the
viewport at the selected camera root size"); 65 x 40 and 64 x 46 were refused too, and the viewRect read 67-68 x 47-48 as
the camera moved. The viewRect counts the partial cells at its edges; the visible height is 2 x rootSize. A LeaningScrub fire_accountability look asked for 64 x 48 at 22.5 from a stale, larger viewRect, and the
whole scene read CouldNotLook. Danger guarded: a planned band that the tool refuses voids the look of a scene.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import play_zoom  # noqa: E402


def reply(root, vr_w, vr_h, cam_root=None):
    # a 1 x 1 probe that wrote a 29 px crop at `root` (ppc 29), and the camera state the tool returned with it
    return {"success": True, "fullyVisible": True, "appliedRootSize": root, "clipRect": {"width": 29, "height": 29},
            "paddedRect": {"width": 1, "height": 1},
            "cameraDuringCapture": {"rootSize": cam_root or root, "viewRect": {"width": vr_w, "height": vr_h}}}


def planned(cal, root):
    return (math.floor(cal.wide * root) - 2 * play_zoom.MARGIN_CELLS, math.floor(cal.tall * root) - 2 * play_zoom.MARGIN_CELLS)


def main():
    bad = []
    cal = play_zoom.Calibration()
    if not cal.learn(reply(22.5, 67, 47)):
        bad.append("the measured probe did not calibrate")
    w, h = planned(cal, 22.5)
    if w > 64 or h > 45:
        bad.append("fresh viewRect 67x47 at 22.5 plans %dx%d; the tool takes at most 64x45" % (w, h))
    stale = play_zoom.Calibration()
    stale.learn(reply(22.5, 71, 50, cam_root=22.5))   # the viewRect of rootSize 24, read while the camera says 22.5
    w, h = planned(stale, 22.5)
    if h > 45:
        bad.append("a stale viewRect plans %d cells tall at 22.5; the screen holds 45" % h)
    if planned(cal, 22.5)[1] < 40:
        bad.append("the plan lost more than the partial cells: %d tall" % planned(cal, 22.5)[1])
    for b in bad:
        print("FAIL", b)
    print("play zoom fit worst=%d faults; limit=0; cases=3" % len(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
