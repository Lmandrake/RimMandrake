"""live_steel_railing_pawn_depth.py -- Part 1 of RIMMANDRAKE_REDRAW_FLOWWORKS_RAILINGS_REELS_ENACT_MORNING_PICKS: does a pawn
on an east-west steel bridge hang below the south edge of the deck picture IN THE GAME, as it does in the pre-render?

His words (2026-11-30, about 5:22 AM PST): "It should start soundly on the southern edge of the bridge and then continue
upwards/over the bridge to overlap it. So should the draw location of the Pawn. I cannot tell if this is an artifact of
the art pre-render of whether this is impactful in the game itself."

For each look (Scrapper, Industrial, Modern, Futuristic): a 4-square east-west steel bridge over a pit dug 8 deep
(ProofLook: that look, railings on), one colonist spawned on the second deck square, the game paused, hostiles killed.
Captures by rimworld/screenshot_cell_rect over the deck cells (no padding), so a pixel row maps to a world row:
  <look>_rails_on.png    railings on, the pawn on the deck (what the player sees)
  <look>_rails_off.png   railings off, the same pawn (the deck and the pawn alone)
The measurement (pure, measure_rows): in the rails-off capture the pawn's cell is compared with the next deck square
east, the same "mid" strip piece, shifted one cell: the pixels that differ are the pawn's picture. The deck picture's
south edge row is read from the same capture: in the clean cell's columns, the lowest row whose colour is deck, not pit
(the pit row is the bottom row of the capture's pit margin). Reported per look: rows of the pawn picture below the deck's
south edge row, in capture pixels and in cells.

Run with Windows Python (the bridge binds Windows loopback), the game holding FlowWorks on a quicktest map or the menu:
    eval "$(python3 src/RimMandrake/Utils/game_instance.py env ArchSmall)"
    python.exe src/RimMandrake/FlowWorks/northstar/live_steel_railing_pawn_depth.py --out <dir>
Writes <dir>/<look>_*.png and <dir>/readings.json; the last line is the verdict.
"""
import argparse
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

SUSP = "RimMandrake.FlowWorks.Pits.RM_SuspensionProofs"
LOOKS = ("Scrapper", "Industrial", "Modern", "Futuristic")
DEPTH = 8
ROOT = 11       # the closest legal zoom: below ~11 the map mesh render breaks (skills/rimbridge traps/camera.md)


def measure_rows(pit, deck, pawn, ppc, pawn_col, deck_top_row, thresh=40):
    """-> dict(pawn_top, pawn_low, deck_south, below_px, below_cells) from three captures of one place (PIL images):
    pit = the pit before the bridge, deck = the bridge (railings off) before the pawn, pawn = the same with the pawn.
    pawn_col: the left pixel column of the pawn's cell; deck_top_row: the first row of the deck's cell. Pure.

    The pawn's picture: the rows where `pawn` differs from `deck` in the middle 70% of the pawn's cell, the run that
    holds the deck cell's middle row, ended by a gap of 2 rows (the name label the game draws under a colonist starts
    after a gap and is not counted).
    The deck picture's south edge: the lowest row, between the deck cell's middle and half a cell below the cell, where
    `deck` differs from `pit` across at least 70% of the pawn cell's width (a deck spans the cell; a cable or a hanger is
    a thin line)."""
    import numpy as np
    A = lambda im: np.asarray(im.convert("RGB")).astype(int)
    P, D, W = A(pit), A(deck), A(pawn)
    h = D.shape[0]
    c0, c1 = pawn_col + int(ppc * 0.15), pawn_col + int(ppc * 0.85)
    # a row is the pawn's when 2 or more pixels differ: a chain or rope drawn over the pawn hides most of a row, never all
    # of it (live 2026-11-30, Scrapper and Industrial); the gap before the name label is 2 rows or more at root 11
    pd = (np.abs(W[:, c0:c1] - D[:, c0:c1]).sum(2) > thresh).sum(1) >= 2
    mid = deck_top_row + ppc // 2

    def run(mask, step):
        last, gap, y = None, 0, mid
        while 0 <= y < h:
            if mask[y]:
                last, gap = y, 0
            else:
                gap += 1
                if gap >= 2:
                    break
            y += step
        return last
    pawn_low, pawn_top = run(pd, 1), run(pd, -1)
    dd = (np.abs(D[:, pawn_col:pawn_col + ppc] - P[:, pawn_col:pawn_col + ppc]).sum(2) > thresh).mean(1) >= 0.7
    # from the deck cell's south edge up: a see-through grate (Industrial, Modern) lets the pit show in the rows above
    # the bottom rail, so the first full row from below is the edge, not the last one of a run from the middle
    deck_south = None
    for y in range(min(h, deck_top_row + ppc + ppc // 2) - 1, mid - 1, -1):
        if dd[y]:
            deck_south = y
            break
    out = dict(pawn_top=pawn_top, pawn_low=pawn_low, deck_south=deck_south, ppc=ppc)
    if pawn_low is not None and deck_south is not None:
        out["below_px"] = pawn_low - deck_south
        out["below_cells"] = round((pawn_low - deck_south) / float(ppc), 3)
    return out


def mark(img, m, dst):
    """The capture at 3x with the deck's south edge row (cyan) and the pawn's lowest row (red) drawn across it."""
    from PIL import ImageDraw
    k = 3
    im = img.convert("RGB").resize((img.width * k, img.height * k), 0)
    d = ImageDraw.Draw(im)
    for key, col in (("deck_south", (0, 255, 255)), ("pawn_low", (255, 40, 40))):
        if m.get(key) is not None:
            y = m[key] * k + k // 2
            d.line([(0, y), (im.width, y)], fill=col, width=1)
    im.save(dst)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=None)
    ap.add_argument("--origin", default=None)
    ap.add_argument("--measure", default=None, help="measure a staged run's folder (WSL python3), stage nothing")
    a = ap.parse_args(argv)
    if a.measure:
        return measure_dir(a.measure)
    os.makedirs(a.out, exist_ok=True)
    sys.path.insert(0, os.path.join(HERE, "..", "..", "Utils"))
    import rimbridge_client as rbc
    host, port, token = rbc.resolve_endpoint()
    B = rbc.RimBridge(host=host, port=port, token=token, timeout=900.0).connect()

    def call(tool, **kw):
        return B.call(tool, kw, check=False) or {}

    def proof(method, arg):
        r = call("jawa/static_call", type=SUSP, method=method, args=arg)
        return str(r.get("result") or r.get("message") or r.get("error") or "")

    log = []

    def say(s):
        print(s, flush=True)
        log.append(s)

    if call("rimworld/get_ui_state").get("programState") != "Playing":
        say("no game: starting a quicktest map")
        try:
            say("quicktest: %s" % str(call("rimworld/start_debug_game_ready", timeoutMs=900000, readiness="mapData",
                                           pauseIfNeeded=True))[:200])
        except Exception as e:  # noqa: BLE001
            say("quicktest call ended: %s" % str(e)[:200])
        for _ in range(120):   # hang guard: a quicktest map took ~90 s; 10 min is far above it
            try:
                if call("rimworld/get_ui_state").get("programState") == "Playing":
                    break
            except Exception:  # noqa: BLE001
                pass
            time.sleep(5)
    mi = call("jawa/map_info")
    sx, sz = mi.get("sizeX"), mi.get("sizeZ") or mi.get("sizeY")
    if not sx or not sz:       # a guessed size would stage off the map silently
        say("STEEL_RAIL_PAWN_DEPTH COULD NOT LOOK: jawa/map_info gave no map size: %s" % str(mi)[:200])
        return 2
    sx, sz = int(sx), int(sz)
    ox, oz = map(int, a.origin.split(",")) if a.origin else (sx // 2 - 6, sz // 2 - 14)
    readings = {"origin": [ox, oz]}
    call("rimworld/pause_game")
    call("jawa/kill_hostiles")
    call("jawa/clear_ui", all=True)
    at = {}

    def shot(look, name, x0, z):
        call("rimworld/jump_camera_to_cell", x=x0 + 3, z=z)
        call("rimworld/set_camera_zoom", rootSize=ROOT)
        time.sleep(1.5)
        r = call("rimworld/screenshot_cell_rect", x=x0 + 1, z=z - 1, width=4, height=3, paddingCells=0,
                 fileName="steelrail_%s_%s_%d" % (look, name, time.time_ns() // 1000000), suppressMessage=True)
        src = r.get("path") or r.get("filePath")
        for _ in range(20):
            if src and os.path.exists(src):
                break
            time.sleep(0.5)
        dst = os.path.join(a.out, "%s_%s.png" % (look, name))
        if src and os.path.exists(src):
            shutil.copyfile(src, dst)
            readings[look]["shot_" + name] = dst
        else:
            readings[look]["shot_" + name] = "COULD NOT LOOK: %s" % str(r)[:200]

    for k, look in enumerate(LOOKS):
        z = oz + k * 7
        for t in range(4):      # a refused end square (rock, a thing): the next site 9 squares east, at most 4 sites
            x0 = ox + 9 * t
            readings[look] = dict(at=[x0, z])
            say("reset %s %s" % (look, proof_reset(call, (x0 - 1, z - 2, 8, 5))))
            # dry soil, nothing built, no plants: a quicktest map put toxic shallow water on the landings (2026-11-30)
            call("jawa/destroy_batch", rects="%d,%d,8,5" % (x0 - 1, z - 2), categories="All")
            call("jawa/set_terrain_batch", ops="Soil:%d,%d,8,5" % (x0 - 1, z - 2))
            for x in range(x0 + 1, x0 + 5):
                for dz in (-1, 0, 1):
                    call("jawa/flowworks_excavation_drive", x=x, z=z + dz, deepenLevels=DEPTH, setBodyWaterM=-0.5)
            shot(look, "pit_only", x0, z)
            txt = proof("ProofLook", "%s;%d,%d;%d,%d" % (look, x0, z, x0 + 5, z))
            say("LOOK %s at %d,%d: %s" % (look, x0, z, txt[:240]))
            readings[look].update(build=txt, deckart=proof("ProofDeckArt", "%d,%d" % (x0, z)))
            if "parts=0" not in txt:
                at[look] = (x0, z)
                break
        if look not in at:
            continue
        say("RAILS %s off: %s" % (look, proof("ProofRails", "%d,%d;off" % (x0 + 1, z))))
        shot(look, "no_pawn", x0, z)
        r = call("jawa/spawn_pawn", kindDef="Colonist", faction="PlayerColony", x=x0 + 2, z=z)
        say("PAWN %s: %s" % (look, str(r)[:160]))
        readings[look]["pawn"] = {kk: r.get(kk) for kk in ("spawnedCount", "pawns") if kk in r}
        call("jawa/kill_hostiles")
        call("rimworld/pause_game")
        shot(look, "rails_off", x0, z)
        say("RAILS %s on: %s" % (look, proof("ProofRails", "%d,%d;on" % (x0 + 1, z))))
        shot(look, "rails_on", x0, z)
    readings["log"] = log
    with open(os.path.join(a.out, "readings.json"), "w") as f:
        json.dump(readings, f, indent=1, default=str)
    say("STAGED %s; measure with: python3 %s --measure %s" % (sorted(at), os.path.basename(__file__), a.out))
    return 0 if len(at) == len(LOOKS) else 2


def measure_dir(out):
    """The measurement of a staged run's captures (WSL python3: numpy). -> exit code; writes measure.json."""
    from PIL import Image
    res = {}
    for look in LOOKS:
        f = {n: os.path.join(out, "%s_%s.png" % (look, n)) for n in ("pit_only", "no_pawn", "rails_off")}
        miss = [n for n, p in f.items() if not os.path.exists(p)]
        if miss:
            res[look] = "COULD NOT LOOK: no %s capture" % ",".join(miss)
            continue
        im = {n: Image.open(p) for n, p in f.items()}
        ppc = round(im["rails_off"].height / 3.0)
        # cells x0+1..x0+4 -> columns 0..3, the pawn on x0+2 (column 1); rows z+1, z (the deck), z-1 (the pit south)
        res[look] = measure_rows(im["pit_only"], im["no_pawn"], im["rails_off"], ppc, ppc, ppc)
        mark(im["rails_off"], res[look], os.path.join(out, "%s_rails_off_marked.png" % look))
        mark(Image.open(os.path.join(out, "%s_rails_on.png" % look)), res[look],
             os.path.join(out, "%s_rails_on_marked.png" % look))
        print("MEASURE %s: %s" % (look, res[look]))
    with open(os.path.join(out, "measure.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    bad = [lk for lk in LOOKS if not isinstance(res[lk], dict) or res[lk].get("below_px") is None]
    print("STEEL_RAIL_PAWN_DEPTH %s: %s" % ("MEASURED" if not bad else "COULD NOT LOOK on " + ",".join(bad),
                                            {lk: res[lk].get("below_px") if isinstance(res[lk], dict) else None
                                             for lk in LOOKS}))
    return 0 if not bad else 2


def proof_reset(call, rect):
    r = call("jawa/static_call", type="RimMandrake.FlowWorks.RM_NorthstarProofs", method="ProofResetRect",
             args="%d;%d;%d;%d" % rect)
    return str(r.get("result") or r.get("message") or "")[:160]


if __name__ == "__main__":
    sys.exit(main())
