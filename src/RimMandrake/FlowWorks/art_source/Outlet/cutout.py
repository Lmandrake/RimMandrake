"""cutout.py: <Look>/raw.png (the drawn 2 x 2 sheet: south, east) and <Look>/raw_north.png -> the four 512 x 512 textures of that look, in <Look>/.

Each drawn facing is laid where the approved brass one stands: the big flange has its width, and the mouth its place. Then the
arm of the look's own liquid pump is laid back pixel for pixel as the joining stub, so a pipe meets the outlet as it meets the
pump. West is east mirrored. The approved Scrapper set is never written."""
import argparse
import os
import numpy as np
from PIL import Image
from cut import pre, un, warp, smooth, span, squeeze
from guide import HERE, LOOKS, pump
Y = np.arange(512, dtype=np.float32)
ap = {k: pre(Image.open(os.path.join(HERE, "Scrapper", f"RM_Outlet_{k}.png"))) for k in ("south", "north", "east")}


def widest(a, lo, hi):
    """(first, last+1) of the widest solid row in [lo, hi)"""
    return max((span(a[y, :, 3]) for y in range(lo, hi) if (a[y, :, 3] > 128).any()), key=lambda r: r[1] - r[0])


def cut(look, *, references_only=False):
    g = pre(Image.open(os.path.join(HERE, look, "raw.png"))); h = g.shape[0] // 2
    raw = {"south": g[:h, :h]}
    if not references_only:
        raw["north"] = pre(Image.open(os.path.join(HERE, look, "raw_north.png")))
    raw["east"] = g[h:2 * h, :h]
    q = pre(pump(look)); T = lambda a: a.transpose(1, 0, 2)
    # south and north lie along the rows, east along the columns: turn east so that one rule serves all three
    A = lambda name, a: T(a) if name == "east" else a
    first = {k: A(k, warp(v, 1, 0, 0)) for k, v in raw.items()}; target = {k: A(k, v) for k, v in ap.items()}
    ratio = lambda f, lo, hi: np.subtract(*widest(target[f], lo, hi)[::-1]) / np.subtract(*widest(first[f], lo, hi)[::-1])
    k = ratio("south", 340, 500); scale = {"south": k, "east": k}     # one sheet, one scale
    if not references_only:
        scale["north"] = ratio("north", 20, 130)
    out = {}
    for name, v in raw.items():
        k = scale[name]; a = A(name, warp(v, k, 0, 0)); t = target[name]
        rows = (340, 500) if name == "south" else (20, 130) if name == "north" else (440, 510)
        r, s = widest(a, *rows), widest(t, *rows)
        across = 256 - (r[0] + r[1]) / 2 if name != "east" else (s[0] + s[1] - r[0] - r[1]) / 2
        ys, yt = span(a[..., 3].max(1)), span(t[..., 3].max(1))
        along = (yt[0] - ys[0]) if name == "north" else (yt[1] - ys[1])
        a = A(name, warp(v, k, *((along, across) if name == "east" else (across, along))))
        p = A(name, q)
        if name == "north":                                     # only the pump's own front pipe: no drum beside it
            w = span(p[388, :, 3]); half = (w[1] - w[0]) / 2 + 1; x = np.arange(512) + .5
            p = np.where(((Y < 388)[:, None] & (np.abs(x - (w[0] + w[1]) / 2)[None] > half))[..., None], 0, p)
        # the drawn shaft is brought to the width of the pump's arm: up to the wheel (south), from the collar on (north), up to the
        # valve's first collar and again on the short neck behind the bell (east); valve, wheel, flange and mouth stay as drawn
        see, meet, ends = {"south": (112, 115, (114, 124)), "north": (352, 388, (380, 388)), "east": (110, 80, (62, 92))}[name]
        if name == "south":                                     # the bare shaft between the flange's bolts and the wheel
            slim = lambda b, lo, hi: min(range(lo, hi), key=lambda y: np.subtract(*span(b[y, :, 3])[::-1]))
            see, meet = slim(a, 105, 128), slim(p, 108, 123)
        d, m = span(a[see, :, 3]), span(p[meet, :, 3]); kk = (m[1] - m[0]) / (d[1] - d[0])
        wide = np.array([np.subtract(*span(a[y, :, 3])[::-1]) if (a[y, :, 3] > 128).any() else 0 for y in range(512)])
        if name == "north":
            wt = smooth(Y, 225, 290)
        else:
            edge = next(y for y in range(see, 260) if wide[y] > d[1] - d[0] + 3)
            wt = (Y < edge + 40).astype(float) if name == "south" else (Y < edge).astype(float)
        if name == "east":
            thin = wide[320:420].min(); neck = [y for y in range(320, 420) if wide[y] <= thin + 3]
            wt = wt + ((Y >= neck[0]) & (Y <= neck[-1])) + (Y > neck[-1]) * (1 - smooth(Y, neck[-1], neck[-1] + 45))
        drawn = a; a = squeeze(a, [(1 + (kk - 1) * w, w) for w in wt], (d[0] + d[1]) / 2, (m[0] + m[1]) / 2)
        if name == "north":                                     # the drawn end flange gives way to bare shaft up to the pump's own
            a[364:394] = a[334:364][::-1]
        if name == "south":                                     # the hand wheel in front of that shaft keeps its drawn ellipse
            ys = np.arange(edge + 5, edge + 34); sp = np.array([span(drawn[y, :, 3]) for y in ys], float)
            c, hw = np.median(sp.sum(1)) / 2, (sp[:, 1] - sp[:, 0]) / 2      # ellipse: hw^2 = A + B y + C y^2
            C_, B, A_ = np.polyfit(ys + .5, hw ** 2, 2); cy = -B / 2 / C_; rx = np.sqrt(A_ - B * B / 4 / C_); ry = rx / np.sqrt(-C_)
            x = np.arange(512)[None] + .5; yy = Y[:, None] + .5
            e = np.hypot((x - c) / rx, (yy - cy) / ry); keep = np.where(yy < cy, np.clip((1 - e) * ry + .5, 0, 1), 1)[..., None]
            stop = int(cy - ry) - 2; a[stop:stop + 40] = a[stop - 40:stop][::-1]      # behind the wheel the bare shaft runs on
            a = np.where((Y < edge + 40)[:, None, None], a * (p[meet, :, 3] / 255)[None, :, None], a)
            a = a * (1 - keep) + drawn * keep
            print(f"{look} wheel: centre ({c:.1f}, {cy:.1f}), radii {rx:.1f} x {ry:.1f}")
        w = (smooth(Y, *ends) if name == "north" else 1 - smooth(Y, *ends))[:, None, None]
        im = un(A(name, a * (1 - w) + p * w)); out[name] = im
        same = np.abs(np.asarray(im).astype(int) - np.asarray(un(A(name, p))))[(A(name, np.broadcast_to(w, a.shape)) >= .9999)].max()
        print(f"{look} {name}: scale {k:.3f}, moved {across:.1f} across {along:.1f} along, shaft x {kk:.3f}, box {im.getbbox()}, "
              f"approved {un(ap[name]).getbbox()}, stub differs from the pump by {same}")
    if not references_only:
        out["west"] = out["east"].transpose(Image.FLIP_LEFT_RIGHT)
    for name, im in out.items():
        im.save(os.path.join(HERE, look, f"RM_Outlet_{name}.png"))


def mouth(look):
    """the opening of the south picture, in canvas pixels: the dark pixels joined to its middle"""
    a = np.asarray(Image.open(os.path.join(HERE, look, "RM_Outlet_south.png")).convert("RGBA")).astype(int)
    d = (a[..., :3].max(-1) < 40) & (a[..., 3] > 250); seen = {(408, 256)}; todo = [(408, 256)]
    while todo:
        y, x = todo.pop()
        for p in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if p not in seen and d[p]:
                seen.add(p); todo.append(p)
    ys, xs = zip(*seen)
    print(f"{look} south: opening x {min(xs)} to {max(xs) + 1}, y {min(ys)} to {max(ys) + 1}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("looks", nargs="*", metavar="Look")
    parser.add_argument("--references-only", action="store_true", help="cut south and east for the north draw")
    args = parser.parse_args()
    looks = args.looks or LOOKS
    for look in looks:
        if look not in LOOKS:
            parser.error(f"invalid choice: {look!r} (choose from {', '.join(LOOKS)})")
    for look in looks:
        cut(look, references_only=args.references_only)
    if not args.references_only:
        for look in ("Scrapper", *looks):
            mouth(look)
