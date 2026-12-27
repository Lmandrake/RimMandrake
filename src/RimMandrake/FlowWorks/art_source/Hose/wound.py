"""wound.py: put the laid hose (Strand_Flat of the look) on the drum of every reel picture, at the laid hose's drawn width.

    python3 wound.py DIR --strand                 writes DIR/Strand_Flat.png, the Scrapper hose drawn empty
    python3 wound.py OUT_DIR [--look LOOK]        WOUND_STRAND=DIR winds the Strand_Flat.png of DIR instead of the shipped one

Only the pixels of the drum between the two flanges change; every other pixel is the shipped picture's own. The widths come from
HoseMath.cs through hose_game.py: a turn of an empty hose is FlatVisible (0.18 cell) wide, 21.4 px of the 256 px reel picture.
"""
import argparse
import os

import numpy as np
from PIL import Image

import hose_game as hg

SS = 4                                      # work at 4 times the picture, then average down
WIN = (72, 28, 184, 164)                    # the only part of the 256 px picture that holds a drum: x0, y0, x1, y1
# side: hose box x0, x1, y0, y1 | stand (north, south): middle x, half width R, top of the drum's far edge, top of the near flange
STORED_SIDE = {"Scrapper": (82.6, 169.2, 71.0, 155.4), "Industrial": (82.6, 167.4, 75.6, 154.4), "Modern": (80.8, 164.4, 56.6, 139.0), "Futuristic": (87.0, 166.6, 74.0, 152.6)}
LAID_SIDE = {"Scrapper": (101.0, 149.0, 93.6, 138.8), "Industrial": (104.4, 152.4, 90.6, 137.0), "Modern": (102.6, 148.4, 74.6, 121.6), "Futuristic": (109.0, 140.0, 92.8, 136.8)}
STAND = {("stored", "north"): {"Scrapper": (128, 42.0, 56.5, 101.2), "Industrial": (128, 42.2, 55.5, 100.8), "Modern": (128, 40.2, 41.4, 101.2), "Futuristic": (128.4, 40.6, 59.0, 101.6)},
         ("stored", "south"): {"Scrapper": (128, 41.6, 50.5, 95.8), "Industrial": (128, 41.8, 50.5, 96.6), "Modern": (128, 40.2, 35.0, 79.0), "Futuristic": (128, 35.0, 57.6, 94.8)},
         ("laid", "north"): {"Scrapper": (127, 26.0, 79.0, 101.0), "Industrial": (127.6, 23.4, 79.6, 101.2), "Modern": (129, 23.4, 66.4, 93.0), "Futuristic": (128, 24.0, 79.0, 100.2)},
         ("laid", "south"): {"Scrapper": (125.6, 28.4, 78.0, 101.0), "Industrial": (128, 24.0, 73.4, 95.0), "Modern": (125.4, 31.4, 52.6, 81.0), "Futuristic": (127.6, 25.0, 78.4, 99.8)}}
PX = 256 / hg.REEL_DRAW


def strand(look):
    """The empty hose that is wound: the shipped one, or the one in the folder that WOUND_STRAND names."""
    return hg.load(os.path.join(os.environ.get("WOUND_STRAND") or hg.art_dir(look), "Strand_Flat.png"))


def picture(look, laid, face):
    return ("Reel_Deployed" if laid else "Reel_PumpHookup") + ("" if face == "side" else "_" + face)


RIM = (50.0, 43.0)          # half width and half height of the near flange's rim; its top is the last number of STAND
SHEEN = {"Scrapper": 0.0, "Industrial": .16, "Modern": 0.0, "Futuristic": .06}
# Where along the strand each turn starts, and how far the next turn is moved on. The cyan line of the Futuristic strand has a gap near its end:
# each turn is laid so that the gap goes over the edge of the drum.
START = {"Futuristic": (.42, .02)}
CRISP = {"Futuristic": .3}


def turns(length, look):
    """How many turns lie side by side on `length` picture pixels, from the width the laid hose shows."""
    tex = strand(look)
    band = (tex[..., 3] > 128).sum(0).mean() / tex.shape[0]
    shown = hg.visible(False) / hg.rules()["FlatBand"] * band * PX
    return max(1, int(length / shown + .35)), shown


def lay_turns(look, tex, along, arc, n, pitch, first):
    """Colour of the drum's surface. along: px across the turns; arc: px round the drum. The turns lap one over the next, and a
    lower layer of the same hose shows where the wavy edge of a flat hose leaves a gap."""
    mesh = hg.visible(False) / hg.rules()["FlatBand"] * PX
    out = np.zeros(along.shape + (4,), np.float32)
    out[..., 3] = 255

    start, step = START.get(look, (.37, .29))

    def put(centre, k, dark, shade):
        v = (along - centre) / mesh + .5
        ok = (v > 0) & (v < 1)
        q = hg.sample(tex, arc[ok] / (4 * mesh) + start + step * k, v[ok])
        a = q[:, 3:] / 255
        if shade:                       # the soft shade that this turn throws on the turn beside it
            e = np.abs(along - centre)
            s = np.clip(1 - (e - mesh / 2 + 1.2) / 2.6, 0, 1) * (e > mesh / 2 - 1.6) * .55
            out[..., :3] *= 1 - s[..., None]
        w = np.abs(v[ok] - .5) * 2      # a flat hose with a rolled edge
        round_ = (1 - .30 * w ** 5)[:, None] * dark
        out[ok, :3] = out[ok, :3] * (1 - a) + q[:, :3] * round_ * a
    for k in range(-1, n + 1):
        put(first + (k + .5) * pitch, k + 7, .50, False)
    for k in range(n):
        put(first + k * pitch, k, 1.0, True)
    return out


def window():
    return np.meshgrid(*[(np.arange((b - a) * SS, dtype=np.float32) + .5) / SS + a for a, b in ((WIN[0], WIN[2]), (WIN[1], WIN[3]))])


def side(look, laid):
    """The drum seen from the side: its axle runs left to right, so each turn is an upright band."""
    box = (LAID_SIDE if laid else STORED_SIDE)[look]
    x0, x1, y0, y1 = box
    n, shown = (2, turns(1, look)[1]) if laid else turns(x1 - x0, look)
    X, Y = window()
    if laid:
        mid, pitch = (x0 + x1) / 2, shown * .98
        first = mid - pitch / 2
        lo, hi = mid - pitch - .2, mid + pitch + .2
    else:
        pitch = (x1 - x0) / n
        first, lo, hi = x0 + pitch / 2, x0, x1
    R, cy = (y1 - y0) / 2, (y0 + y1) / 2
    phase = np.abs(((X - first) / pitch + .5) % 1 - .5) * 2            # 0 in a turn's middle, 1 between two turns
    r = R - 1.26 * phase ** 6                                          # the outline dips between two turns
    s = np.clip((Y - cy) / r, -1, 1)
    arc = np.arcsin(s) * R
    lean = .8 * s                                                       # a wound hose climbs a little
    tex = strand(look)
    q = lay_turns(look, tex, X - lean, arc, n, pitch, first)
    up = -s                                                            # 1 at the top, -1 at the foot
    light = np.interp(up, [-1, -.85, -.4, .25, .62, .9, 1], [.34, .46, .74, 1.0, 1.10, .96, .70])
    q[..., :3] = q[..., :3] * light[..., None]
    if SHEEN[look]:
        q[..., :3] += 255 * SHEEN[look] * np.exp(-((up - .42) / .13) ** 2)[..., None] * (1 - phase[..., None] ** 3)
    q[..., 3] = 255.0 * ((np.abs(Y - cy) <= r) & (X >= lo) & (X <= hi))
    return even(look, q, (up > -.1) & (up < .9)), (x0, x1, y0, y1, lo, hi)


def stand(look, laid, face):
    """The drum seen along its axle: each turn is an arc that rises over the drum, the near flange in front of it."""
    cx, R, top, rim = STAND[("laid" if laid else "stored", face)][look]
    ax, bx = RIM
    X, Y = window()
    f = np.clip((X - cx) / R, -1, 1)
    b = .82 * R
    drop = b * (1 - np.sqrt(1 - f * f))
    depth = Y - top - drop                                             # px along the axle, 0 at the far flange
    arc = np.arcsin(f) * R
    n, shown = turns(rim - top, look)
    total = rim - top + 34                                             # the flanks run on behind the near flange
    k = int(total / shown) + 1
    pitch = shown * .98
    first = (rim - top) - pitch / 2 - pitch * (max(1, round((rim - top) / pitch)) - 1)
    tex = strand(look)
    q = lay_turns(look, tex, depth, arc, k + 1, pitch, first)
    light = np.interp(np.abs(f), [0, .35, .7, .9, 1], [1.08, 1.02, .78, .54, .36])
    light = light * np.interp(depth, [0, 4], [.62, 1])                 # the far flange's shade
    q[..., :3] *= light[..., None]
    phase = np.abs(((depth - first) / pitch + .5) % 1 - .5) * 2
    if SHEEN[look]:
        q[..., :3] += 255 * SHEEN[look] * np.exp(-(f / .22) ** 2)[..., None] * (1 - phase[..., None] ** 3)
    g = np.clip((X - 128) / ax, -1, 1)
    edge = rim + bx * (1 - np.sqrt(1 - g * g))
    near = np.clip((edge - Y) / 3.0, 0, 1)
    q[..., :3] *= (.62 + .38 * near)[..., None]                        # contact shade at the near flange
    q[..., 3] = 255.0 * ((depth >= 0) & (np.abs(X - cx) <= R) & (Y < edge))
    return even(look, q, np.abs(f) < .6), None


def even(look, q, lit):
    """Give the lit part of the drum the mean brightness of the laid hose, so the shading does not make it another hose."""
    t = strand(look)
    want = t[t[..., 3] > 200][:, :3].mean()
    q[..., :3] = np.clip(q[..., :3] * want / q[lit & (q[..., 3] > 0)][:, :3].mean(), 0, 255)
    return q


def down(q):
    k = SS
    p = q.copy()
    p[..., :3] *= p[..., 3:] / 255
    p = p.reshape(p.shape[0] // k, k, p.shape[1] // k, k, 4).mean((1, 3))
    p[..., :3] /= np.maximum(p[..., 3:] / 255, 1e-3)
    o = np.zeros((256, 256, 4), np.float32)
    x, y = WIN[:2]
    o[y:y + p.shape[0], x:x + p.shape[1]] = p
    return o


def crisp(m, much):
    """Bring back the weave, ribs and seams that the averaging softened, so the wound cloth shows what the laid cloth shows."""
    c = m[..., :3]
    soft = sum(np.roll(c, (dy, dx), (0, 1)) for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9
    inner = m[..., 3:] > 254
    m[..., :3] = np.where(inner, np.clip(c + much * (c - soft), 0, 255), c)
    return m


def bare(look, a, box):
    """The side picture with the few old turns taken off: the plain drum beside them runs on across their place."""
    x0, x1, y0, y1, lo, hi = box
    p = a.copy()
    l, r = int(np.floor(x0)) - 1, int(np.ceil(x1)) + 1
    for x in range(l, r + 1):
        src = l - 1 - (x - l) % 8 if x < (l + r) / 2 else r + 1 + (r - x) % 8
        p[int(y0) - 2:int(y1) + 3, x] = a[int(y0) - 2:int(y1) + 3, src]
    return p


# Old hose (and drum caps) that the new turns do not cover: boxes x0, y0, x1, y1 in the 256 px picture. The flange behind runs on there.
LEFT = {("stored", "north", "Modern"): [(82, 40, 175, 100)], ("stored", "south", "Modern"): [(84, 33, 173, 92)],
        ("laid", "north", "Scrapper"): [(96, 76, 158, 106)], ("laid", "south", "Scrapper"): [(94, 77, 160, 110)],
        ("laid", "north", "Modern"): [(103, 64, 156, 97)], ("laid", "south", "Modern"): [(91, 51, 161, 92)],
        ("laid", "north", "Futuristic"): [(142, 66, 170, 117)]}


def clear_left(look, laid, face, a, cover):
    """Take off what is left of the old hose beside the new one: each such pixel takes the colour of the flange next to it."""
    boxes = LEFT.get(("laid" if laid else "stored", face, look))
    if not boxes:
        return
    ax, bx = RIM
    rim = STAND[("laid" if laid else "stored", face)][look][3]
    Y, X = np.mgrid[0:256, 0:256] + .5
    edge = rim + bx * (1 - np.sqrt(1 - np.clip((X - 128) / ax, -1, 1) ** 2))
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    if look == "Futuristic" and face == "north":
        x0, y0, x1, y1 = boxes[0]                  # the far flange is alike on both sides: its left side, mirrored
        keep = (Y > edge - .6)[y0:y1, x0:x1, None]
        a[y0:y1, x0:x1] = np.where(keep, a[y0:y1, x0:x1], a[y0:y1, 256 - x1:256 - x0][:, ::-1])
        return
    if look == "Scrapper":
        old = (g > .52 * r) & (r - b > 24) & (r > 45) | (np.abs(X - 125) < 40) & (r + g + b < 95) & (Y > 84)
    else:
        old = (g > .55 * r) & (r - b > 18) | (face == "south") & laid & (np.abs(r - b) < 30)
    inside = np.zeros_like(old)
    for x0, y0, x1, y1 in boxes:
        inside[y0:y1, x0:x1] = True
    front = Y > edge - .6
    old = old & inside & ~front & (a[..., 3] > 128)
    known = ~old & ~front & (cover < 1) & (a[..., 3] > 200)
    p = a[..., :3].copy()
    for _ in range(60):
        todo = old & ~known
        if not todo.any():
            break
        acc, n = np.zeros_like(p), np.zeros(old.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            k = np.roll(known, (dy, dx), (0, 1))
            acc += np.roll(p, (dy, dx), (0, 1)) * k[..., None]
            n += k
        fill = todo & (n > 0)
        p[fill] = acc[fill] / n[fill][:, None]
        known = known | fill
    a[old, :3] = p[old]


def wind(look, laid, face):
    src = Image.open(os.path.join(hg.art_dir(look), picture(look, laid, face) + ".png")).convert("RGBA")
    a = np.asarray(src).astype(np.float32)
    q, box = side(look, laid) if face == "side" else stand(look, laid, face)
    if laid and face == "side":
        a = bare(look, a, box)
    if face != "side":
        clear_left(look, laid, face, a, down(q)[..., 3])
    m = crisp(down(q), CRISP.get(look, 1.1))
    hg.over(a, m, 0, 0)
    a[a[..., 3] < .5] = 0
    return Image.fromarray(np.clip(a + .5, 0, 255).astype(np.uint8), "RGBA")


SLEEVE = 55        # px of the 82: 0.40 of the wrap's 0.60 cell. The strand starts 0.30 cell behind the brass (OutletTrim), so 0.35 is covered


def sleeve(look):
    """The hose-end ferrule that Codex drew, at the fitting's end of the canvas of Binding.png: 82 x 40 px, 38 px high (BindBand).
    The hose side of the canvas stays clear, so the hose itself shows up to the ferrule's collar."""
    a = hg.load(os.path.join(hg.HERE, "raw", look + "_sleeve.png"))
    ys, xs = np.nonzero(a[..., 3] > 128)
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    p = np.dstack([a[..., :3] * a[..., 3:] / 255, a[..., 3:]])
    p = np.dstack([np.asarray(Image.fromarray(p[..., i], "F").resize((SLEEVE, 38), Image.BOX)) for i in range(4)])
    out = np.zeros((40, 82, 4), np.float32)
    out[1:39, 82 - SLEEVE:] = np.dstack([p[..., :3] / np.maximum(p[..., 3:] / 255, 1e-3), p[..., 3:]])
    out[out[..., 3] < 8] = 0
    return Image.fromarray(np.clip(out + .5, 0, 255).astype(np.uint8), "RGBA")


def empty_strand(out):
    """The full Scrapper hose that Codex drew empty, as a strand: 256 x 64 px, the hose on rows 2 to 60 (FlatBand), its two ends alike."""
    a = hg.load(os.path.join(hg.HERE, "raw", "Scrapper_strand_flat.png"))
    ys = np.nonzero((a[..., 3] > 128).mean(1) > .5)[0]
    a = a[max(0, ys[0] - 6):ys[-1] + 7]
    p = np.dstack([a[..., :3] * a[..., 3:] / 255, a[..., 3:]])
    p = np.dstack([np.asarray(Image.fromarray(p[..., i], "F").resize((256, 61), Image.BOX)) for i in range(4)])
    n = 10                                  # the last 10 px run over into the first ones, so the strand repeats with no seam
    k = (np.linspace(0, 1, n) ** 2)[None, :, None] * .5
    head, tail = p[:, :n].copy(), p[:, -n:].copy()
    p[:, -n:] = tail * (1 - k) + head[:, ::-1] * k
    p[:, :n] = head * (1 - k[:, ::-1]) + tail[:, ::-1] * k[:, ::-1]
    full = hg.load(os.path.join(hg.art_dir("Scrapper"), "Strand_Plump.png"))        # as bright as the full hose, so filling it is no change of dye
    p[..., :3] *= full[full[..., 3] > 200][:, :3].mean() / p[p[..., 3] > 200][:, :3].mean()
    o = np.zeros((64, 256, 4), np.float32)
    o[1:62] = np.dstack([p[..., :3] / np.maximum(p[..., 3:] / 255, 1e-3), p[..., 3:]])
    Image.fromarray(np.clip(o + .5, 0, 255).astype(np.uint8), "RGBA").save(os.path.join(out, "Strand_Flat.png"))


def main(out, looks=hg.LOOKS):
    from concurrent.futures import ProcessPoolExecutor
    jobs = [(look, laid, face) for look in looks for laid in (False, True) for face in ("side", "north", "south")]
    with ProcessPoolExecutor(6) as pool:
        for (look, laid, face), im in zip(jobs, pool.map(wind, *zip(*jobs))):
            d = os.path.join(out, "" if look == "Scrapper" else "Styles/" + look)
            os.makedirs(d, exist_ok=True)
            im.save(os.path.join(d, picture(look, laid, face) + ".png"))
    for look in looks:
        sleeve(look).save(os.path.join(out, "" if look == "Scrapper" else "Styles/" + look, "Binding.png"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", help="the folder to write")
    ap.add_argument("--look", choices=hg.LOOKS, help="only this look")
    ap.add_argument("--strand", action="store_true", help="write only Strand_Flat.png, the Scrapper hose drawn empty")
    o = ap.parse_args()
    if o.strand:
        os.makedirs(o.out, exist_ok=True)
        empty_strand(o.out)
    else:
        main(o.out, (o.look,) if o.look else hg.LOOKS)
