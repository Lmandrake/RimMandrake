"""Live check: do the Scrapper ground cords at walk station 1 draw their strip picture, or one flat colour?
(item RIMMANDRAKE_FIX_GIMMESOMESLACK_GROUND_CORDS_FLAT_ON_ONE_SEVEN; owner, ArchBig, RimWorld 1.7.5028, 2026-12-04: "Those are scrapper cables,
and now they read industrial.")

Kind A (deterministic): the walk save's cords are laid by a seeded builder, so the same save draws the same cords, bands in the same places.
Needs the 0.3.0 walk save (GSS_030_WALK_REBUILT_20261201_074844, or a copy of it) loaded, the bridge held, the game window not minimized
(RimWorld 1.7 does not render while minimized, and a capture then times out).

CLAIM   each Scrapper cord shows its strip picture along its length (Strand_ScrapTaped, 1024x32: dark rubber with silver and gold bands, a copper
        and a green length), not the one colour of the picture's edge column.
STAGE   nothing: the walk save as it loads. The camera frames station 1 (cells 141, 41, 18 x 9, one cell of padding) by
        rimworld/screenshot_cell_rect at rootSize 8.44, the owner's zoom on 2026-12-04 (80 px a cell on ArchBig's window). rootSize 0 keeps
        whatever zoom the camera has; a save loads at a far zoom, where a cord is 2 px wide and no band can be told (the 1.6 walk capture,
        23 px a cell, reads 0 band pixels too: this measure is blind there).
READ    a sand-only area (SAND_AREA) gives the lit sand colour (per-channel median). Six areas of station 1 that hold only cord strands
        (no box, plug, spark, sign or stone; CORD_AREAS, in map cells): each pixel is divided by the sand colour, channel by channel, so the
        light of the hour cancels. A pixel is "dark" (rubber or shadow) when its three ratios sum under 1.8 (sand is 3), a "band" (the
        picture's silver, gold or green parts, all paler and less orange than sand) when they sum to 2.2 or more and its green and blue ratios
        each exceed its red ratio by 20%. band share = bands / (bands + dark), over the six areas together.
SUCCESS band share >= 0.008 over the six areas, and at least five of the six areas hold 5 or more band pixels.
FAIL    5 band pixels or fewer over all six areas (a flat cord draws only its picture's edge column, which holds no band texel).
        Anything else: UNRESOLVED (look at the capture).
WHY THESE NUMBERS (check repaired in the sitting, 2026-12-04): the first thresholds (SUCCESS 0.03, FAIL under 0.01) were a guess from the
        picture's own band share (9.5% of its opaque texels) that left out two things: the cord's shadow ribbon (0.13 wide, under and beside
        the 0.08 strand) is "dark" too, about half the dark pixels; and at 6 px across a strand, bilinear blending and the light of the hour
        turn most band texels into neither class. Expected share = 0.095 x ~0.46 (strand share of the cord's dark-or-band pixels) x ~0.4
        (band texels still read as band) = ~0.017. SUCCESS at about half of that; FAIL at the noise floor (0 band pixels over 16,000 dark pixels
        of the flat build). The fixed build first read 0.0146 under the old numbers: UNRESOLVED; its capture, looked at, shows bands on
        every cord.
READINGS seen, at the owner's zoom (rootSize 8.44, 80 px a cell):
        ArchBig, 1.7.5028, the build before the fix (DLL md5 0f4813a8): share 0.0, 0 band pixels in every area: FAIL.
        ArchBig, 1.7.5028, the fix (DLL md5 3ff9538e): share 0.0146, band pixels 85/55/34/19/25/60: SUCCESS.
        The 1.6 walk capture (23 px a cell): 0 band pixels: this measure is blind at that zoom, not a reading of 1.6.

The measure alone (WSL python3, PIL):  python3 cord_texture_capture.py --png <capture.png>
Capture and measure (python.exe):       python.exe cord_texture_capture.py --capture <Windows output folder> [--load] [--name <file stem>]
                                        --load loads the walk save (WALK_SAVE) first: the check's standing map
exit 0 SUCCESS, 1 FAIL, 2 UNRESOLVED, 3 COULD NOT LOOK.
"""
import json
import os
import sys
from uuid import uuid4

STATION = (141, 41, 18, 9)      # walk station 1 (design/concepts/GimmeSomeSlack/version/walk_stage.json)
PAD = 1
ROOT = 8.44
# Strand-only areas (x0, z0, x1, z1 in map cells), read off the 1.7 capture of 2026-12-04: the tangle's south loops (A) and east loops (B), the
# battery's cord (C), the cord from the wall to the switch (D), the loops north of the switch (E), the east group's loop (F).
CORD_AREAS = {
    "A": (145.9, 43.15, 148.7, 44.0),
    "B": (147.75, 44.0, 148.7, 47.25),
    "C": (143.0, 44.8, 144.7, 45.9),
    "D": (150.05, 45.3, 151.3, 45.65),
    "E": (151.45, 46.0, 153.1, 47.5),
    "F": (154.3, 45.55, 156.2, 47.5),
}
PASS_AT, AREAS_WITH_BANDS, BANDS_IN_AREA, FLAT_AT_MOST = 0.008, 5, 5, 5


# A sand-only area of station 1 (the south-west corner, in the capture's padding row and the station's first rows).
SAND_AREA = (140.5, 40.5, 143.5, 42.2)


def classify(rgb, sand):
    """'dark', 'band' or None for one pixel, against the lit sand colour of the same capture."""
    nr, ng, nb = (rgb[i] / max(sand[i], 1.0) for i in range(3))
    s = nr + ng + nb
    if s < 1.8:
        return "dark"
    if s >= 2.2 and ng > 1.2 * nr and nb > 1.2 * nr:
        return "band"
    return None


def measure(png):
    """The band share of a station-1 capture (STATION framed with PAD cells): per area and over all."""
    from PIL import Image
    im = Image.open(png).convert("RGB")
    w, h = im.size
    x0c, z1c = STATION[0] - PAD, STATION[1] + STATION[3] + PAD          # the capture's left edge and top edge, in cells
    cols, rows = STATION[2] + 2 * PAD, STATION[3] + 2 * PAD
    sx, sz = w / cols, h / rows
    px = im.load()

    def box(a):
        ax0, az0, ax1, az1 = a
        return int((ax0 - x0c) * sx), int((z1c - az1) * sz), int((ax1 - x0c) * sx), int((z1c - az0) * sz)
    b = box(SAND_AREA)
    sandpx = [px[x, y] for y in range(max(0, b[1]), min(h, b[3])) for x in range(max(0, b[0]), min(w, b[2]))]
    if not sandpx:
        return {"png": png, "verdict": "COULD NOT LOOK", "why": "the sand area is outside the capture"}
    sand = [sorted(c[i] for c in sandpx)[len(sandpx) // 2] for i in range(3)]
    per, tb, td = {}, 0, 0
    for k, a in CORD_AREAS.items():
        px0, py0, px1, py1 = box(a)
        band = dark = 0
        for y in range(max(0, py0), min(h, py1)):
            for x in range(max(0, px0), min(w, px1)):
                c = classify(px[x, y], sand)
                if c == "band":
                    band += 1
                elif c == "dark":
                    dark += 1
        per[k] = {"band": band, "dark": dark, "share": round(band / (band + dark), 4) if band + dark else None}
        tb += band
        td += dark
    share = tb / (tb + td) if tb + td else None
    banded = sum(1 for v in per.values() if v["band"] >= BANDS_IN_AREA)
    if share is None:
        verdict = "COULD NOT LOOK"
    elif tb <= FLAT_AT_MOST:
        verdict = "FAIL"
    elif share >= PASS_AT and banded >= AREAS_WITH_BANDS:
        verdict = "SUCCESS"
    else:
        verdict = "UNRESOLVED"
    return {"png": png, "size": [w, h], "sand": sand, "share": round(share, 4) if share is not None else None, "band_pixels": tb,
            "areas_with_bands": banded, "areas": per, "pass_at": PASS_AT, "flat_at_most": FLAT_AT_MOST, "verdict": verdict}


WALK_SAVE = "GSS_030_WALK_REBUILT_20261201_074844"   # the standing map of this check: --load loads it first


def capture(outdir, name, load=False):
    name = f"{name}_{uuid4().hex}"
    utils = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "Utils")
    sys.path.insert(0, utils)
    from rimbridge_client import RimBridge, resolve_endpoint
    host, port, token = resolve_endpoint()
    with RimBridge(host, port, token) as rb:
        if load:
            ld = rb.call("rimworld/load_game_ready", {"saveName": WALK_SAVE})
            if not ld.get("success"):
                return None, {"load": WALK_SAVE, "reply": ld}
        r = rb.call("rimworld/screenshot_cell_rect", {"x": STATION[0], "z": STATION[1], "width": STATION[2], "height": STATION[3],
                                                      "paddingCells": PAD, "rootSize": ROOT, "fileName": name, "suppressMessage": True,
                                                      "includeTargets": False, "outputDirectory": outdir})
    return r.get("path") if r.get("success") else None, r


def main(argv):
    if "--png" in argv:
        res = measure(argv[argv.index("--png") + 1])
    elif "--capture" in argv:
        outdir = argv[argv.index("--capture") + 1]
        name = argv[argv.index("--name") + 1] if "--name" in argv else "gss_station1_cord_texture"
        path, raw = capture(outdir, name, load="--load" in argv)
        if not path:
            print(json.dumps({"verdict": "COULD NOT LOOK", "capture": raw}, default=str))
            return 3
        res = measure(path)
    else:
        print(__doc__)
        return 3
    print(json.dumps(res))
    return {"SUCCESS": 0, "FAIL": 1, "UNRESOLVED": 2}.get(res["verdict"], 3)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
