#!/usr/bin/env python3
"""live_walk_refusals_1211.py -- the live regression of the five sealed refusals of the FlowWorks live_game look
LOOK-FlowWorks-live_game-1-805b2d (judged commit 271b7ad9f27), on the staged walk map (save FLOWWORKS_0.2.0_WALK_LABELLED).

    python.exe src/RimMandrake/FlowWorks/northstar/live_walk_refusals_1211.py [--part seam|tank|tarpawn|all] [--out DIR]

Run in Windows python (RimBridge binds Windows loopback), on a game you hold, with the walk map loaded and paused.

Each part states the reading when the thing works and the reading when it fails (src/RimMandrake/Utils/two_readings.py);
a reading between the two is UNDECIDED, and captures with a fresh judge decide it.

  seam     one_still_surface, fill_level_legible, inv_looks. The danger: one still body of water over one floor depth draws
           in two tones split along the 17 x 17 map-section lines (the judge saw the moat of station 31 dark navy north of
           z 68 and light blue south of it; station 01's east half the same along x 34 and z 34). The cause: the pit
           walls layer's sub-meshes draw in the order they were made, which is the order of the section's first wet or
           dry square, so the sheet and the floor shade swap order section by section. The reading: the largest RGB
           distance (0-255 per channel, Euclidean) between the mean colours of water squares of one depth and one water
           level on the two sides of a section line, from jawa/artboard_capture. Works: under 12. Fails: 30 or more.
           The game state is read first: every sampled square holds the same metres of water over the same depth.
  tank     tank_side_shows_fill_and_liquid. The danger: a tank half full of tar shows a glass as dark as an empty one.
           The reading: the RGB distance between the mean colour of the lower quarter (tar) and the upper quarter (empty)
           of the tar tank's sight glass at station 87. Works: 60 or more. Fails: under 25.
  tarpawn  hidden_body_shows_still_sign. The danger: a living colonist under 2 m of tar, saved and loaded, floods the log
           with a NullReference in DynamicDrawManager.DrawSilhouettes. The part spawns one living colonist in the tar pit
           of station 90, saves FW_FIX_PROBE_TARPAWN, loads it, frames the pit at the far zoom where vanilla draws the
           colonists' silhouettes for a few seconds and reads the first exception (jawa/first_exception, armed then). Works: no exception seen. Fails: an exception
           naming DrawSilhouettes (or any exception: also a failure, named). The probe save is deleted after. The part
           leaves the probe map loaded: restage the walk afterwards.

Exit 0: every part run PASSES. 1: a part FAILS. 2: a part could not look or reads UNDECIDED.
"""
import argparse
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
if UTILS not in sys.path:
    sys.path.insert(0, UTILS)

NPROOF_LOOK = "RimMandrake.FlowWorks.RM_WaterLookProofs"
PROBE_SAVE = "FW_FIX_PROBE_TARPAWN"

# seam: (name, capture rect, [(cells on one side of a section line), (cells on the other side)]) -- every pair is ONE depth
# and ONE body of still water (walk_map.py: row_moat's 4 m moat with 2 m of water; row_bigpit's east half, water 3 m down)
SEAM_PAIRS = (
    ("moat, 4 m with 2 m of water, across z 68", (56, 52, 12, 26),
     [(62, 61), (62, 62), (62, 63), (62, 65), (62, 66)], [(62, 74), (62, 75), (62, 76), (63, 75)]),
    ("big pit east, 6 m island moat, across z 34", (14, 15, 35, 35),
     [(37, 32), (38, 32), (37, 33), (38, 33)], [(37, 37), (38, 37), (37, 38), (38, 38)]),
    ("big pit east, 4 m base, across x 34", (14, 15, 35, 35),
     [(32, 30), (33, 30), (32, 31), (33, 31)], [(35, 30), (36, 30), (35, 31), (36, 31)]),
)
SEAM_WORKS, SEAM_FAILS = 12.0, 30.0
TANK_WORKS, TANK_FAILS = 60.0, 25.0
TANK_RECT = (140, 60, 14, 3)              # station 87: empty, half water, full water, half tar (walk_map.row_tanks)
TAR_PIT_CELL = (145, 111)                 # station 90's tar pit (walk_map.row_bodies: 5 x 3 from 142,110), clear of the corpses
FAR_ZOOM = 98                             # near the camera's farthest root size (100 on these games)
LEVEL_SLACK_M = 0.05                      # a staged save stands within 5 cm before it settles (one water look band is 0.5 m)
PPC = 32


def two(reading, works, fails, higher_is_good):
    """PASS / FAIL / UNDECIDED of one reading against its two stated readings (pure)."""
    if higher_is_good:
        return "PASS" if reading >= works else "FAIL" if reading < fails else "UNDECIDED"
    return "PASS" if reading < works else "FAIL" if reading >= fails else "UNDECIDED"


def dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def mean_rgb(img, box):
    """Mean RGB of img over box (x0, y0, x1, y1) in pixels (pure over a PIL image)."""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    px = img.load()
    n, s = 0, [0.0, 0.0, 0.0]
    for y in range(max(0, y0), min(img.size[1], y1)):
        for x in range(max(0, x0), min(img.size[0], x1)):
            p = px[x, y]
            for k in range(3):
                s[k] += p[k]
            n += 1
    return tuple(v / n for v in s) if n else None


def cell_box(rect, cell, ppc, inset=0.25):
    """The pixel box of a cell's middle in an artboard capture of rect (origin bottom-left, z up) (pure)."""
    rx, rz, rw, rh = rect
    x, z = cell
    return ((x - rx + inset) * ppc, (rz + rh - z - 1 + inset) * ppc, (x - rx + 1 - inset) * ppc, (rz + rh - z - inset) * ppc)


def world_box(rect, x0, z0, x1, z1, ppc):
    """The pixel box of a world rectangle [x0, x1] x [z0, z1] (pure)."""
    rx, rz, rw, rh = rect
    return ((x0 - rx) * ppc, (rz + rh - z1) * ppc, (x1 - rx) * ppc, (rz + rh - z0) * ppc)


class Live:
    def __init__(self, out):
        import rimbridge_client as rc
        self.rc = rc
        h, p, t = rc.resolve_endpoint()
        self.rb = rc.RimBridge(h, p, t, timeout=300)
        self.rb.__enter__()
        self.out = out
        os.makedirs(out, exist_ok=True)

    def call(self, tool, **kw):
        return self.rb.call(tool, kw) or {}

    def static(self, typ, method, arg):
        r = self.call("jawa/static_call", type=typ, method=method, args=arg)
        return str(r.get("result", r))

    def capture(self, name, rect, ppc):
        from PIL import Image
        path = os.path.join(self.out, "%s_%d.png" % (name, int(time.time())))
        win = path
        if os.name != "nt":
            import subprocess
            win = subprocess.run(["wslpath", "-w", path], capture_output=True, text=True).stdout.strip()
        r = self.call("jawa/artboard_capture", x=rect[0], z=rect[1], w=rect[2], h=rect[3], ppc=ppc, path=win, frames=4)
        if not r.get("fileSizeBytes") or not os.path.isfile(path):
            raise RuntimeError("no capture of %s: %s" % (name, str(r)[:200]))
        return Image.open(path).convert("RGB"), path


def part_seam(L):
    rows, verdicts = [], []
    for name, rect, side_a, side_b in SEAM_PAIRS:
        state, metres = set(), []
        for c in side_a + side_b:
            r = L.static(NPROOF_LOOK, "ProofWaterLook", "%d,%d" % c)
            kv = dict(t.split("=", 1) for t in r.split() if "=" in t)
            state.add((kv.get("hollow"), kv.get("terrain")))
            metres.append(float(kv.get("waterM") or 0))
        if len(state) != 1 or max(metres) - min(metres) > LEVEL_SLACK_M or min(metres) <= 0:
            rows.append("%s: COULD NOT LOOK, the sampled squares differ in state: %s, water %.3f..%.3f m"
                        % (name, sorted(state), min(metres), max(metres)))
            verdicts.append("COULD_NOT_LOOK")
            continue
        img, path = L.capture("seam", rect, PPC)
        a = [mean_rgb(img, cell_box(rect, c, PPC)) for c in side_a]
        b = [mean_rgb(img, cell_box(rect, c, PPC)) for c in side_b]
        ma = tuple(sum(v[k] for v in a) / len(a) for k in range(3))
        mb = tuple(sum(v[k] for v in b) / len(b) for k in range(3))
        d = dist(ma, mb)
        v = two(d, SEAM_WORKS, SEAM_FAILS, higher_is_good=False)
        verdicts.append(v)
        rows.append("%s: %s  distance %.1f (works < %.0f, fails >= %.0f)  one side rgb %s, other %s  state %s  picture %s"
                    % (name, v, d, SEAM_WORKS, SEAM_FAILS, [round(x) for x in ma], [round(x) for x in mb], "%s %.3f..%.3f m" % (sorted(state)[0], min(metres), max(metres)), path))
    return verdicts, rows


def part_tank(L):
    r = L.call("jawa/thing_read", defName="RM_LiquidTank", rect=",".join(map(str, TANK_RECT)),
               members="DrawPos,storedUnits,Capacity,storedLiquid")
    tar = [row for row in r.get("rows") or [] if (row.get("values") or {}).get("storedLiquid") == "LiquidDef:RM_Liquid_Tar"]
    if not tar:
        return ["COULD_NOT_LOOK"], ["tank: no tar tank in %s: %s" % (TANK_RECT, str(r)[:200])]
    vals = tar[0]["values"]
    dx, _, dz = [float(v) for v in vals["DrawPos"].strip("()").split(",")]
    fill = int(vals["storedUnits"]) / float(vals["Capacity"])
    # the glass (RM_TankGaugeMath.Compute, Scrapper: a sight glass 0.14 wide, 0.72 tall, at +0.34, -0.10 of the draw spot)
    gx, gz, gw, gh = dx + 0.34, dz - 0.10, 0.14, 0.72
    rect = (int(math.floor(dx - 1)), int(math.floor(dz - 1)), 2, 2)
    ppc = 128
    img, path = L.capture("tank", rect, ppc)
    z0 = gz - gh / 2
    low = mean_rgb(img, world_box(rect, gx - 0.03, z0 + 0.04, gx + 0.03, z0 + gh * fill * 0.6, ppc))
    high = mean_rgb(img, world_box(rect, gx - 0.03, z0 + gh * (fill + (1 - fill) * 0.4), gx + 0.03, z0 + gh - 0.04, ppc))
    d = dist(low, high)
    v = two(d, TANK_WORKS, TANK_FAILS, higher_is_good=True)
    return [v], ["tank (tar, fill %.2f): %s  distance filled/empty part of the glass %.1f (works >= %.0f, fails < %.0f)  "
                 "filled rgb %s, empty rgb %s  picture %s" % (fill, v, d, TANK_WORKS, TANK_FAILS,
                                                             [round(x) for x in low], [round(x) for x in high], path)]


def part_tarpawn(L):
    rows = []
    look = L.static(NPROOF_LOOK, "ProofWaterLook", "%d,%d" % TAR_PIT_CELL)
    if "terrain=" not in look:
        return ["COULD_NOT_LOOK"], ["tarpawn: the tar pit square reads %s" % look[:200]]
    rows.append("tar pit square before: %s" % look[:160])
    r = L.call("jawa/spawn_pawn", kindDef="Colonist", x=TAR_PIT_CELL[0], z=TAR_PIT_CELL[1], faction="player", count=1)
    pid = ((r.get("pawns") or [{}])[0]).get("id")
    if not pid:
        return ["COULD_NOT_LOOK"], ["tarpawn: no colonist spawned: %s" % str(r)[:200]]
    rows.append("living colonist %s at %s" % (pid, TAR_PIT_CELL))
    L.call("rimworld/pause_game", pause=True)
    s = L.call("rimworld/save_game", saveName=PROBE_SAVE)
    if s.get("success") is False:
        return ["COULD_NOT_LOOK"], rows + ["tarpawn: save refused: %s" % str(s)[:200]]
    L.call("jawa/first_exception", action="arm", label="live_walk_refusals_1211 tarpawn")
    ld = L.call("rimworld/load_game_ready", saveName=PROBE_SAVE)
    if ld.get("success") is False:
        return ["COULD_NOT_LOOK"], rows + ["tarpawn: load refused: %s" % str(ld)[:200]]
    L.call("rimworld/pause_game", pause=True)
    L.call("rimworld/jump_camera_to_cell", x=TAR_PIT_CELL[0], z=TAR_PIT_CELL[1])
    # vanilla draws the colonists' highlight silhouettes only near the farthest zoom (SilhouetteUtility.CanHighlightAny:
    # ZoomRootSize >= 0.9 x the range's max); the walk save is looked at from there, and that is where the null is read
    L.call("rimworld/set_camera_zoom", rootSize=FAR_ZOOM)
    L.call("jawa/first_exception", action="arm", label="live_walk_refusals_1211 tarpawn far zoom")
    time.sleep(5.0)
    try:
        img, path = L.capture("tarpawn", (138, 106, 12, 8), 48)
        rows.append("picture %s" % path)
    except Exception as ex:  # noqa: BLE001 - the picture is evidence, the exception read decides
        rows.append("no picture: %s" % ex)
    fe = L.call("jawa/first_exception")
    win = fe.get("window") or {}
    first = win.get("firstException") or {}
    state = fe.get("state")
    text = str(first.get("text") or "")
    if state == "NONE_SEEN":
        v = "PASS"
        rows.append("tarpawn: PASS  no exception since the load of %s (state %s)" % (PROBE_SAVE, state))
    elif state == "SEEN":
        v = "FAIL"
        rows.append("tarpawn: FAIL  first exception since the load%s: %s" % (" (DrawSilhouettes)" if "DrawSilhouettes" in text else "",
                                                                         text[:600]))
    else:
        v = "COULD_NOT_LOOK"
        rows.append("tarpawn: the first-exception tap reads %s: %s" % (state, str(fe)[:200]))
    probe = os.path.join(os.environ.get("RM_GAME_USERDATA") or "", "Saves", PROBE_SAVE + ".rws")
    try:
        os.remove(probe)
        rows.append("probe save deleted: %s" % probe)
    except OSError as ex:
        rows.append("probe save NOT deleted (%s): delete %s by hand" % (ex, probe))
    return [v], rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--part", choices=("seam", "tank", "tarpawn", "all"), default="all")
    ap.add_argument("--out", default=os.path.join(REPO, "Transient", "fw_live_walk_refusals_1211"))
    a = ap.parse_args(argv)
    try:
        L = Live(a.out)
    except Exception as ex:  # noqa: BLE001
        print("COULD NOT LOOK: no bridge: %s" % ex)
        return 2
    gi = L.call("rimworld/get_game_info")
    print("game tick %s, paused %s" % (gi.get("ticksGame"), (gi.get("state") or {}).get("paused")))
    parts = ("seam", "tank", "tarpawn") if a.part == "all" else (a.part,)
    verdicts = []
    for p in parts:
        try:
            v, rows = {"seam": part_seam, "tank": part_tank, "tarpawn": part_tarpawn}[p](L)
        except Exception as ex:  # noqa: BLE001
            v, rows = ["COULD_NOT_LOOK"], ["%s: could not look: %s" % (p, ex)]
        verdicts += v
        for r in rows:
            print("  " + r)
    if "FAIL" in verdicts:
        print("FAIL")
        return 1
    if any(v != "PASS" for v in verdicts):
        print("UNDECIDED or COULD NOT LOOK: %s" % verdicts)
        return 2
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
