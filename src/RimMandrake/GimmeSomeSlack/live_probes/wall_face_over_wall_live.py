"""Live check: do the wall-face pieces of Gimme Some Slack (the hole plate where a cord goes into a wall, the Modern wall outlet, the cord's lead
into the hole, the plug seated on a side outlet) show on the wall they sit on? (item RIMMANDRAKE_FIX_GIMMESOMESLACK_GROUND_CORDS_FLAT_ON_ONE_SEVEN;
owner, ArchBig, 2026-12-04: "The holes where the cables went into the walls are gone"; Modern: "the plug on the wall is missing".)

Cause found in the sitting: the Patches mod's South-draws-front rule (mandrake.rm.patches, setting "Southern things draw in front") prints every
building on Building..BuildingOnTop on the common layer, lifted by how far south it stands, so a wall at row 45 of a 250-row map prints at y 6.4647;
GSS printed its wall-face pieces at BuildingOnTop - 0.02 (6.2015), under that wall, and the wall (Custom/Cutout, writes depth, queue 2900) hid them.
On a list without the Patches mod (the 0.3.0 walk list on 1.6) the walls print at Building (5.49) and the pieces showed. Fixed pieces print 1.5
LayerTie (6e-5) over their wall, under the census's 4-decimal print: so the census cannot decide this, and the capture does.

Kind A (deterministic): the walk save draws the same walls and plates.
Needs the 0.3.0 walk save (GSS_030_WALK_REBUILT_20261201_074844) loaded, the bridge held, the game window not minimized.

CLAIM   where a ground cord enters the wall of station 1 (Scrapper: hole plates) and of station 3 (Modern: wall outlets with seated plugs), the
        pieces show on the wall's faces.
STAGE   nothing. Captures of stations 1 and 3 (rect + one cell of padding) at rootSize 8.44, the owner's zoom (the same frames as
        cord_texture_capture.py, so one capture of station 1 serves both checks).
READ    in each station's wall column (WALLS): the band of the wall cell where the cord enters (z 45.3 .. 45.7, the plates' rows by the draw census)
        against the same band of a plain cell of the same wall two rows north (z 47.3 .. 47.7), pixel by pixel; the mean absolute difference
        over the three channels. A plain wall reads the same in both bands; a plate, an outlet or a lead differs.
        Diagnostic only: jawa/cell_draw_census at the wall cell (every face draw drawn, its queue, its y to 4 decimals).
SUCCESS every station's difference >= 6.
FAIL    a station's difference < 2 (the band is the plain wall: nothing shows on its faces).
        Between: UNRESOLVED (look at the capture).
READINGS seen, ArchBig, RimWorld 1.7.5028, the 22-mod sitting list with mandrake.rm.patches (South-draws-front on), rootSize 8.44:
        the build before the fix (DLL md5 0f4813a8): station 1 0.53, station 3 0.53: FAIL (plain wall; census: plate and outlet at 6.2015
        under the wall at 6.4647).
        the fix (DLL md5 3ff9538e): station 1 7.18, station 3 16.32: SUCCESS (the census prints both at 6.4647: 6e-5 apart, under its
        4 decimals).

The measure alone (python3, PIL):  python3 wall_face_over_wall_live.py --png1 <station 1 capture> --png3 <station 3 capture>
Capture and measure (python.exe):  python.exe wall_face_over_wall_live.py --capture <Windows output folder> [--load] [--name <stem>] [--out <json>]
                                  --load loads the walk save (WALK_SAVE) first: the check's standing map
exit 0 SUCCESS, 1 FAIL, 2 UNRESOLVED, 3 COULD NOT LOOK.
"""
import json
import os
import sys
from uuid import uuid4

STATIONS = {1: (141, 41, 18, 9), 3: (189, 41, 18, 9)}
# the standing map of this check: --load loads it first (without --load the check reads the map on screen)
WALK_SAVE = "GSS_030_WALK_REBUILT_20261201_074844"
WALLS = {1: 149, 3: 197}          # the wall column of each station (cells z 43..48); the cord enters at row 45
PAD, ROOT = 1, 8.44
BAND, REF = (45.3, 45.7), (47.3, 47.7)
PASS_AT, FAIL_BELOW = 6.0, 2.0
FACE_QUEUE = 2903


def band_diff(png, station):
    from PIL import Image
    im = Image.open(png).convert("RGB")
    w, h = im.size
    sx0, sz0, sw, sh = STATIONS[station]
    x0c, z1c = sx0 - PAD, sz0 + sh + PAD
    cols, rows = sw + 2 * PAD, sh + 2 * PAD
    px, pz = w / cols, h / rows
    wx = WALLS[station]
    xa, xb = int((wx - x0c) * px) + 1, int((wx + 1 - x0c) * px) - 1
    ya, yb = int((z1c - BAND[1]) * pz), int((z1c - BAND[0]) * pz)
    shift = int(round((REF[0] - BAND[0]) * pz))          # the reference band lies this many pixels higher in the image
    p = im.load()
    tot, n = 0, 0
    for y in range(max(0, ya), min(h, yb)):
        yr = y - shift
        if yr < 0:
            continue
        for x in range(max(0, xa), min(w, xb)):
            a, b = p[x, y], p[x, yr]
            tot += abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])
            n += 3
    return round(tot / n, 2) if n else None


def verdict_of(diffs):
    if any(d is None for d in diffs.values()):
        return "COULD NOT LOOK"
    if all(d >= PASS_AT for d in diffs.values()):
        return "SUCCESS"
    if any(d < FAIL_BELOW for d in diffs.values()):
        return "FAIL"
    return "UNRESOLVED"


def census(rb):
    out = []
    for st, wx in WALLS.items():
        r = rb.call("jawa/cell_draw_census", {"x": wx, "z": 45})
        faces = [{"material": d.get("material"), "queue": d.get("renderQueue"), "drawn": bool(d.get("drawn")),
                  "y": (d.get("squareY") or {}).get("centre")}
                 for d in r.get("draws", []) if d.get("layer") == "SectionLayer_RM_MessyCords" and (d.get("renderQueue") or 0) >= FACE_QUEUE]
        walls = [(d.get("squareY") or {}).get("centre") for d in r.get("draws", [])
                 if d.get("layer") == "SectionLayer_ThingsGeneral" and "Wall" in (d.get("material") or "")]
        out.append({"station": st, "cell": [wx, 45], "wall_y": max([w for w in walls if w is not None], default=None), "faces": faces,
                    "census_ok": bool(r.get("success"))})
    return out


def main(argv):
    res = {}
    if "--png1" in argv:
        pngs = {1: argv[argv.index("--png1") + 1], 3: argv[argv.index("--png3") + 1]}
    elif "--capture" in argv:
        outdir = argv[argv.index("--capture") + 1]
        name = argv[argv.index("--name") + 1] if "--name" in argv else "gss_wall_faces"
        name = f"{name}_{uuid4().hex}"
        utils = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "Utils")
        sys.path.insert(0, utils)
        from rimbridge_client import RimBridge, resolve_endpoint
        host, port, token = resolve_endpoint()
        pngs = {}
        with RimBridge(host, port, token) as rb:
            if "--load" in argv:
                ld = rb.call("rimworld/load_game_ready", {"saveName": WALK_SAVE})
                res["load"] = {"save": WALK_SAVE, "success": ld.get("success"), "message": str(ld.get("message"))[:200]}
                if not ld.get("success"):
                    res["verdict"] = "COULD NOT LOOK"
                    print(json.dumps(res, default=str))
                    return 3
            for st, (x, z, w, h) in STATIONS.items():
                r = rb.call("rimworld/screenshot_cell_rect", {"x": x, "z": z, "width": w, "height": h, "paddingCells": PAD, "rootSize": ROOT,
                                                              "fileName": "%s_s%02d" % (name, st), "suppressMessage": True,
                                                              "includeTargets": False, "outputDirectory": outdir})
                if r.get("success"):
                    pngs[st] = r.get("path")
                else:
                    res.setdefault("errors", []).append(r.get("message"))
            res["census"] = census(rb)
        if len(pngs) != len(STATIONS):
            res["verdict"] = "COULD NOT LOOK"
            print(json.dumps(res, default=str))
            return 3
    else:
        print(__doc__)
        return 3
    diffs = {st: band_diff(p, st) for st, p in pngs.items()}
    res.update({"pngs": pngs, "diffs": diffs, "pass_at": PASS_AT, "fail_below": FAIL_BELOW, "verdict": verdict_of(diffs)})
    if "--out" in argv:
        with open(argv[argv.index("--out") + 1], "w") as f:
            json.dump(res, f, indent=1, default=str)
    print(json.dumps({"verdict": res["verdict"], "diffs": diffs}))
    return {"SUCCESS": 0, "FAIL": 1, "UNRESOLVED": 2}.get(res["verdict"], 3)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
