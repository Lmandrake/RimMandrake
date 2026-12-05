#!/usr/bin/env python3
"""Offline readings of the painted smoke in smoke_paint_check.py's pictures (item
RIMMANDRAKE_FIX_IGNITION_SMOKE_SIX_FAULTS_BEFORE_HIS_SECOND_LOOK). WSL python3, numpy and Pillow; no game.

    python3 smoke_paint_metrics.py <run folder> [--cells A1,A2,A3]     the readings of one run, as JSON
    python3 smoke_paint_metrics.py --real <frame.png>...                 the seam reading of real frames (--real captures)
    python3 smoke_paint_metrics.py --selftest                            planted pictures: each reading red and green

Each picture is a grid cell at 24 pixels per map cell, the map's +x to the right and +z up (row 0 of the picture is the
cell's top, z0 + 43). The smoke's own share of a pixel is the "on" picture against the "off" picture (the Mod Settings
switch, same frame and light, no tick between).

Readings (each names the staging fault it reads):
  seam      fault 2: the largest jump of the column (or row) mean brightness of the smoke's share across a 17-cell section
            border, against the 90th percentile of the jumps between other neighbouring pixel columns (rows) of the plume.
            A seam reads as a border jump far above the plume's own texture.
  warmth    fault 4: the mean of (r - b) in the on picture minus the same in the off picture, over the pixels the smoke
            changes. Grey smoke over warm ground lowers it or leaves it; a smoke that adds red raises it.
  thinning  fault 3: the smoke's mean share (|on - off| brightness) in a 3-cell band along the plume axis at 1, 3, 6,
            10 and 15 cells downwind of the source. A plume that thins falls along the list.
  contrast  fault 6: the mean |on - off| brightness over the first 6 cells of the plume (how much the smoke shows at all).
"""
import json
import os
import sys

PPC = 24
H_CELLS = 44
SECTION = 17


def _np():
    import numpy as np
    return np


def load(path):
    from PIL import Image
    np = _np()
    return np.asarray(Image.open(path).convert("RGB")).astype(float)


def px_x(map_x, x0):
    return int((map_x - x0) * PPC)


def px_row(map_z, z0):
    """The picture row of the top edge of map row map_z (picture row 0 is the top of z0 + 43)."""
    return int((z0 + H_CELLS - 1 - map_z) * PPC)


def lum(a):
    return 0.3 * a[..., 0] + 0.59 * a[..., 1] + 0.11 * a[..., 2]


def seam(on, off, x0, z0, plume_rows, plume_x):
    """plume_rows: (z_lo, z_hi) map rows of the plume band; plume_x: (x_lo, x_hi) map columns. -> dict."""
    np = _np()
    share = lum(on) - lum(off)
    r0, r1 = px_row(plume_rows[1], z0), px_row(plume_rows[0], z0) + PPC
    c0, c1 = px_x(plume_x[0], x0), px_x(plume_x[1], x0)
    band = share[r0:r1, c0:c1]
    colmean = band.mean(axis=0)
    jumps = np.abs(np.diff(colmean))
    borders = [px_x(b, x0) - c0 for b in range(plume_x[0] + 1, plume_x[1]) if b % SECTION == 0]
    border_j = [float(jumps[b - 1]) for b in borders if 1 <= b <= len(jumps)]
    other = np.delete(jumps, [b - 1 for b in borders if 1 <= b <= len(jumps)])
    p90 = float(np.percentile(other, 90)) if other.size else 0.0
    return {"border_jump_max": round(max(border_j) if border_j else 0.0, 2), "texture_jump_p90": round(p90, 2),
            "ratio": round((max(border_j) if border_j else 0.0) / max(p90, 0.25), 2), "borders_px": borders}


def warmth(on, off, min_change=6.0):
    np = _np()
    change = np.abs(lum(on) - lum(off))
    m = change > min_change
    if not m.any():
        return {"pixels": 0, "warmth": None}
    w_on = (on[..., 0] - on[..., 2])[m].mean()
    w_off = (off[..., 0] - off[..., 2])[m].mean()
    return {"pixels": int(m.sum()), "warmth": round(float(w_on - w_off), 2)}


def thinning(on, off, x0, z0, src, dists=(1, 3, 6, 10, 15)):
    share = abs(lum(on) - lum(off))
    sx, sz = src
    out = []
    for d in dists:
        c = px_x(sx + d, x0)
        r0, r1 = px_row(sz + 1, z0), px_row(sz - 1, z0) + PPC
        out.append(round(float(share[r0:r1, c:c + PPC].mean()), 2))
    return out


def contrast(on, off, x0, z0, src, cells=6):
    share = abs(lum(on) - lum(off))
    sx, sz = src
    r0, r1 = px_row(sz + 1, z0), px_row(sz - 1, z0) + PPC
    c0, c1 = px_x(sx + 1, x0), px_x(sx + 1 + cells, x0)
    return round(float(share[r0:r1, c0:c1].mean()), 2)


def real_seam(path):
    """A real frame centred on a section border (smoke_paint_check.py --real): the column-mean brightness jump at the
    frame's centre column (the border) against the 90th percentile of the jumps of the middle half of the frame."""
    np = _np()
    a = lum(load(path))
    h, w = a.shape
    cm = a[int(h * 0.2):int(h * 0.8)].mean(axis=0)
    j = np.abs(np.diff(cm))
    mid = w // 2
    at = float(j[mid - 3:mid + 3].max())
    band = np.concatenate([j[w // 4:mid - 3], j[mid + 3:3 * w // 4]])
    p90 = float(np.percentile(band, 90))
    return {"border_jump": round(at, 2), "texture_jump_p90": round(p90, 2), "ratio": round(at / max(p90, 0.25), 2)}


def read_run(folder, cells):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import second_look_grid as G
    out = {}
    for cid, _c, kind, (x0, z0, _w, _h) in G.cells():
        if cid not in cells:
            continue
        on_p, off_p = os.path.join(folder, cid + "_on.png"), os.path.join(folder, cid + "_off.png")
        if not (os.path.exists(on_p) and os.path.exists(off_p)):
            out[cid] = "COULD NOT LOOK: no on/off pair in %s" % folder
            continue
        on, off = load(on_p), load(off_p)
        sx, sz = G.SOURCE[kind]
        src = (x0 + sx, z0 + sz)
        r = {"warmth": warmth(on, off), "thinning": thinning(on, off, x0, z0, src), "contrast": contrast(on, off, x0, z0, src)}
        if kind in ("small", "broad", "tar"):
            half = 10 if kind == "broad" else 2
            r["seam"] = seam(on, off, x0, z0, (src[1] - half, src[1] + half), (x0 + 1, x0 + 58))
        out[cid] = r
    return out


def _selftest():
    np = _np()
    fails = []
    x0, z0 = 4, 100
    H, W = H_CELLS * PPC, 60 * PPC
    rng = np.random.default_rng(7)
    ground = np.zeros((H, W, 3)) + np.array([80.0, 70.0, 75.0]) + rng.normal(0, 4, (H, W, 1))
    def plume(color, alpha_of_x, seam_at=None, seam_drop=0.0):
        """alpha_of_x: map-cell x offset (a float, per pixel column) -> alpha; a seam drops it from map x seam_at on."""
        img = ground.copy()
        rows = slice(px_row(125, z0), px_row(118, z0) + PPC)
        tex = 1 + rng.normal(0, 0.05, (rows.stop - rows.start, W, 1))
        for c in range(W):
            xc = c / PPC
            a = alpha_of_x(xc)
            if seam_at is not None and x0 + xc >= seam_at:
                a = max(0.0, a - seam_drop)
            img[rows, c] = (1 - a) * img[rows, c] + a * np.array(color) * tex[:, c]
        return img
    grey = (200.0, 200.0, 200.0)
    thin = lambda xc: 0.75 * max(0.0, 1 - max(0, xc - 14) / 30)
    good = plume(grey, thin)
    seamy = plume(grey, thin, seam_at=34, seam_drop=0.15)
    s_good = seam(good, ground, x0, z0, (118, 125), (x0 + 1, x0 + 58))
    s_bad = seam(seamy, ground, x0, z0, (118, 125), (x0 + 1, x0 + 58))
    if not s_good["ratio"] < 3:
        fails.append("seam: a plume with no seam read %s" % s_good)
    if not s_bad["ratio"] >= 3:
        fails.append("seam: a planted 0.15 drop at x 34 read %s" % s_bad)
    warm = plume((230.0, 150.0, 110.0), thin)
    if not warmth(good, ground)["warmth"] <= 0:
        fails.append("warmth: grey smoke read %s" % warmth(good, ground))
    if not warmth(warm, ground)["warmth"] > 5:
        fails.append("warmth: orange smoke read %s" % warmth(warm, ground))
    t_good = thinning(good, ground, x0, z0, (21, 121))
    flat = plume(grey, lambda xc: 0.75 if xc < 40 else 0.0)
    t_flat = thinning(flat, ground, x0, z0, (21, 121))
    if not (t_good[0] > t_good[2] > t_good[3]):
        fails.append("thinning: a thinning plume read %s" % t_good)
    if t_flat[0] > t_flat[2] + 1:
        fails.append("thinning: a flat sheet read as thinning %s" % t_flat)
    faint = plume((60.0, 55.0, 50.0), lambda xc: 0.2)
    if not contrast(good, ground, x0, z0, (21, 121)) > 3 * contrast(faint, ground, x0, z0, (21, 121)):
        fails.append("contrast: a faint dark stain did not read far fainter than a grey plume")
    for f in fails:
        print("FAIL " + f)
    print("SELFTEST %s (%d failure(s))" % ("PASS" if not fails else "FAIL", len(fails)))
    return 0 if not fails else 1


def main(argv):
    if argv and argv[0] == "--selftest":
        return _selftest()
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == "--real":
        print(json.dumps({os.path.basename(p): real_seam(p) for p in argv[1:]}, indent=1))
        return 0
    folder = argv[0]
    cells = ["A1", "A2", "A3", "A4"]
    if "--cells" in argv:
        cells = argv[argv.index("--cells") + 1].split(",")
    print(json.dumps(read_run(folder, cells), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
