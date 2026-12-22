#!/usr/bin/env python3
"""cut.py: make the game textures and their cloth masks from the drawn sheets.

    python3 cut.py <work dir> [--only NAME]     gen/*.png -> tex/<Name>_{south,east,north}[m].png, weapons and icons

Every body and head lands on the vanilla pawn canvas (512 px = 1.5 cells) over the vanilla body it must hide (ref: van/, exported
from the game). Cloth is divided by its own light colour, so the def's dye paints it back; the mask (red) holds the cloth only."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

V = ("south", "east", "north")
# (width, height, top) of the front view on the 512 canvas, by build; the same scale serves the other two views
BOX = {"Male": (252, 304, 174), "Female": (236, 306, 160), "Thin": (182, 304, 168), "Fat": (376, 336, 150), "Hulk": (352, 388, 122),
       "Child": (172, 232, 164), "Baby": (178, 226, 164)}
HEADBOX = {"head_male": (214, 262, 122), "head_male2": (214, 262, 124), "head_female": (232, 250, 134), "head_child": (222, 232, 144),
           "head_wrapped": (196, 212, 152)}
# family: (dye the painting was made in, cloth test)
FAM = {"war": (209, 157, 104), "robe": (209, 157, 104), "shroud": (236, 208, 164), "head_male": (209, 157, 104), "head_female": (236, 208, 164),
       "child": (168, 160, 128), "wrapped": (240, 214, 170)}
OUT = {"head_male": "Head_MaleA", "head_male2": "Head_MaleB", "head_female": "Head_Female", "head_child": "Head_Child", "head_wrapped": "Head_Wrapped",
       "body_child": "Body_Child", "body_baby": "Body_Baby"}


def clean(im):
    a = np.array(im.convert("RGBA")); al = a[..., 3].astype(int); al[al < 24] = 0; al = np.where(al > 236, 255, al); a[..., 3] = al; a[al == 0] = 0
    return a


def whole(im):
    """The sprite without loose flecks: only pieces of at least 1% of the largest one stay."""
    k = 4; a = np.array(im); h, w = a.shape[0] // k + 1, a.shape[1] // k + 1
    p = np.zeros((h * k, w * k), bool); p[:a.shape[0], :a.shape[1]] = a[..., 3] > 0
    lab = Image.fromarray((p.reshape(h, k, w, k).any((1, 3)) * 255).astype(np.uint8)).convert("I"); n = 0; size = {}
    while True:
        q = np.argwhere(np.array(lab) == 255)
        if not len(q): break
        n += 1; ImageDraw.floodfill(lab, (int(q[0][1]), int(q[0][0])), 1000 + n); size[1000 + n] = int((np.array(lab) == 1000 + n).sum())
    keep = np.isin(np.array(lab), [c for c, m in size.items() if m * 100 >= max(size.values())])
    a[~keep.repeat(k, 0).repeat(k, 1)[:a.shape[0], :a.shape[1]]] = 0
    return Image.fromarray(a)


def cells(a, n, axis=1):
    """Cut a sheet into its n sprites: the n widest filled runs of columns (rows for axis 0)."""
    ink = (a[..., 3] > 60).sum(0 if axis == 1 else 1)
    for least in (2, 8, 16, 32, 64):       # two sprites whose sleeves touch: cut where the ink is thinnest
        run, out = None, []
        for i, x in enumerate(list(ink > least) + [False]):
            if x and run is None: run = i
            if not x and run is not None: out.append((run, i)); run = None
        out = sorted(sorted([o for o in out if o[1] - o[0] > 40], key=lambda r: r[0] - r[1])[:n])
        if len(out) == n: break
    assert len(out) == n, f"{len(out)} sprites, not {n}"
    r = [Image.fromarray(a[:, x0:x1] if axis == 1 else a[x0:x1]) for x0, x1 in out]
    return [i.crop(i.getchannel("A").point(lambda v: 255 * (v > 60)).getbbox()) for i in r]


def cloth(rgb, fam):
    """0..1 how much of a pixel is dyed cloth (leather, metal, glass and the yellow sash are not)."""
    f = rgb.astype(np.float32) / 255; mx = f.max(-1); mn = f.min(-1); d = np.maximum(mx - mn, 1e-4); r, g, b = f[..., 0], f[..., 1], f[..., 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60; s = d / np.maximum(mx, 1e-4)
    ramp = lambda x, lo, hi: np.clip((x - lo) / (hi - lo), 0, 1)
    if fam in ("war", "robe"): m = ramp(h, 17, 22) * (1 - ramp(h, 37, 41) * ramp(s, .5, .62))
    elif fam == "head_male": m = ramp(h, 17, 22) * ramp(s, .32, .42) * ramp(mx, .10, .2)
    elif fam in ("shroud", "head_female"): m = ramp(h, 19, 23) * (1 - ramp(h, 41, 46)) * ramp(mx, .22, .34)
    elif fam == "child": m = ramp(h, 24, 30) * ramp(mx, .12, .2)
    else: m = ramp(h, 5, 15) * ramp(mx, .16, .26)
    k = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(9)).filter(ImageFilter.GaussianBlur(1.2))
    return np.array(k).astype(np.float32) / 255


def undye(im, fam, dye):
    a = np.array(im).astype(np.float32); m = cloth(np.array(im)[..., :3], fam) * (a[..., 3] > 0); t = np.array(dye, np.float32) / 255
    base = a[..., :3] / (1 - m[..., None] * (1 - t)); a[..., :3] = np.clip(base, 0, 255)
    k = np.zeros(a.shape, np.uint8); k[..., 0] = (m * 255).astype(np.uint8); k[..., 3] = 255
    return Image.fromarray(a.astype(np.uint8)), Image.fromarray(k).convert("RGB")


def resize(im, size):
    a = np.array(im).astype(np.float32); a[..., :3] *= a[..., 3:] / 255
    ch = [Image.fromarray(a[..., i]).resize(size, Image.LANCZOS) for i in range(4)]; a = np.stack([np.array(c) for c in ch], -1)
    al = np.clip(a[..., 3:], 0, 255); a[..., :3] = np.where(al > 0, a[..., :3] * 255 / np.maximum(al, 1), 0); a[..., 3:] = al; a[al[..., 0] < 10] = 0
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def naked(w, job, view):
    b = job.split("_")[1]
    n = "Male_Average_Normal" if job.startswith("head") else "Naked_" + {"child": "Child", "baby": "Child"}.get(b, b)
    im = Image.open(w / "live/van" / f"{n}_{view}.png").convert("RGBA").getchannel("A").resize((512, 512), Image.LANCZOS)
    return np.array(im) > 90


def cover(im, nk, pad=5):
    """Widen the cloth row by row until it hides the vanilla body (`nk`) that a wearer has beneath it."""
    a = np.array(im); ink = a[..., 3] > 128; rows = np.where(ink.any(1) & nk.any(1))[0]; first, last = np.where(ink.any(1))[0][[0, -1]]
    out = np.zeros((2, 512), np.float32)
    span = lambda m, y: np.where(m[y])[0][[0, -1]]
    for y in rows[rows < last - 10]:        # the hem's last rows are a few threads wide: no measure of the cloth
        (l, r), (nl, nr) = span(ink, y), span(nk, y); out[:, y] = max(0, l - nl + pad), max(0, nr + pad - r)
    # a wide, smooth swell: the largest need nearby, then blurred, so the folds bend and never tear
    near = np.stack([out[:, np.clip(np.arange(512) + d, 0, 511)] for d in range(-14, 15)]).max(0)
    k = np.exp(-(np.arange(-14, 15) / 6.0) ** 2); near = np.stack([np.convolve(o, k / k.sum(), "same") for o in near]); near = np.maximum(near, out)
    f = a.astype(np.float32); f[..., :3] *= f[..., 3:] / 255; g = f.copy(); xs = np.arange(512, dtype=np.float32)
    for y in range(first, last + 1):
        q = np.where(a[y, :, 3] > 10)[0]
        if len(q) < 2 or near[:, y].max() < .5: continue
        l, r = q[0], q[-1]; src = l + (xs - (l - near[0, y])) * (r - l) / (r - l + near[:, y].sum())
        for c in range(4): g[y, :, c] = np.interp(src, xs, f[y, :, c], 0, 0)
    al = g[..., 3:]; g[..., :3] = np.where(al > 0, g[..., :3] * 255 / np.maximum(al, 1), 0)
    # daylight between a sleeve and the robe shows the body too: close it with the shade of the cloth beside it
    ink = g[..., 3] > 128
    for y in range(first, last + 1):
        q = np.where(ink[y])[0]
        if len(q) < 2: continue
        for x in np.where(nk[y] & ~ink[y])[0]:
            if q[0] < x < q[-1]: g[y, x, :3] = g[y, q[np.abs(q - x).argmin()], :3] * .7; g[y, x, 3] = 255
    return Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))


def pawn(w, job):
    kind, _, b = job.partition("_"); head = kind == "head"
    fam = ("wrapped" if b == "wrapped" else "child" if b in ("child", "baby") else ("head_female" if b == "female" else "head_male") if head else kind)
    W, H, top = HEADBOX[job] if head else BOX[b.capitalize()]
    if kind == "shroud": W, H = round(W * 1.05), min(H + 12, 506 - top)
    sp = cells(clean(Image.open(w / "gen" / f"{job}.png")), 3); sx, sy = W / sp[0].width, H / sp[0].height; name = OUT.get(job, {"war": "Wraps_", "robe": "Robe_", "shroud": "Shroud_"}.get(kind, "") + b)
    note = []
    for v, im in zip(V, sp):
        im = whole(im)
        if kind == "shroud" and b != "Thin" and v == "south": im = ImageOps.mirror(im)      # drawn on the wrong hip: east and thin show the pouch on her right
        k = H / (im.height * sy); nk = naked(w, job, v); xs = np.where(nk.any(0))[0]
        wide = round(im.width * sx * k)
        if v == "east" and not head: wide = max(wide, round((xs[-1] - xs[0]) * 1.16))   # the vanilla side view is broad: hide all of it
        im = resize(im, (wide, H))
        x = round((xs[0] + xs[-1]) / 2 - im.width / 2)
        if head and v == "east": x = xs[0] - 14          # the skull sits on the head; the lenses and the grille stand out in front
        c = Image.new("RGBA", (512, 512)); c.alpha_composite(im, (max(0, min(512 - im.width, x)), min(top, 512 - H)))
        if not head: c = cover(c, nk)
        base, m = undye(c, fam, FAM[fam]); (w / "tex").mkdir(exist_ok=True)
        base.save(w / "tex" / f"{name}_{v}.png", optimize=True); m.save(w / "tex" / f"{name}_{v}m.png", optimize=True)
        bare = nk & (np.array(c)[..., 3] < 128); bare[:200 if not head else 0] = False
        note.append(f"{v} {im.width}x{H} bare {int(bare.sum())}")
    return name, note


def fit(im, size, w=None, h=None, turn=0, at=None):
    if turn:
        im = im.rotate(turn, Image.BICUBIC, expand=True); im = im.crop(im.getchannel("A").point(lambda v: 255 * (v > 40)).getbbox())
    k = min((w or 9999) / im.width, (h or 9999) / im.height); im = resize(im, (max(1, round(im.width * k)), max(1, round(im.height * k))))
    c = Image.new("RGBA", (size, size)); c.alpha_composite(im, at or ((size - im.width) // 2, (size - im.height) // 2)); return c


def things(w):
    g = lambda j: clean(Image.open(w / "gen" / f"{j}.png")); t = w / "tex"; t.mkdir(exist_ok=True); done = []
    def save(n, im): im.save(t / f"{n}.png", optimize=True); done.append(n)
    if (w / "gen/weap_gaffi.png").exists(): 
        save("Gaffi", fit(cells(g("weap_gaffi"), 1)[0], 512, w=496))
        Image.new("RGB", (512, 512)).save(t / "Gaffi_m.png", optimize=True)      # nothing dyed: the stuff colour turned the whole stick black
    for j, n in (("weap_cycler", "Cycler"), ("weap_slug", "SlugRifle")):
        if (w / "gen" / f"{j}.png").exists():
            s = cells(g(j), 1)[0]; save(n + "_flat", fit(s, 512, w=500)); save(n + "_diag", fit(s, 512, w=506, h=506, turn=45))
    if (w / "gen/weap_pistols.png").exists():
        for s, n in zip(cells(g("weap_pistols"), 2, 0), ("ScavPistol", "ScavIonPistol")): save(n, fit(s, 512, w=430, h=300))
    if (w / "gen/weap_shots.png").exists():
        for s, n in zip(cells(g("weap_shots"), 3), ("Slug", "BoltRed", "BoltBlue")): save(n, fit(s, 512, w=110, h=230 if n == "Slug" else 360))
    if (w / "gen/items.png").exists():
        rows = cells(g("items"), 2, 0)
        for r, ns in zip(rows, (("ItemWraps", "ItemRobe"), ("ItemMaskA", "ItemMaskB"))):
            for s, n in zip(cells(np.array(r), 2), ns):
                b, m = undye(fit(s, 512, w=400, h=400), "head_male" if "Mask" in n else "war", FAM["war"]); save(n, b); m.save(t / f"{n}_m.png", optimize=True)
    if (w / "gen/item_mask2.png").exists():      # the first one did not match the worn mask
        b, m = undye(fit(whole(cells(g("item_mask2"), 1)[0]), 512, w=400, h=400), "head_male", FAM["war"]); save("ItemMaskB", b); m.save(t / "ItemMaskB_m.png", optimize=True)
    if (t / "Head_MaleA_south.png").exists():
        s = cells(clean(Image.open(w / "gen/head_male.png")), 3)[0]; save("Icon", fit(s, 256, w=236, h=240))
    return "things", done


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("work", type=Path); ap.add_argument("--only", help="one pawn sheet, by its name in gen/")
    a = ap.parse_args(); w, only = a.work, a.only
    jobs = sorted(p.stem for p in (w / "gen").glob("*.png") if p.stem.split("_")[0] in ("head", "body", "war", "robe", "shroud") and (not only or p.stem == only))
    with ProcessPoolExecutor(8) as ex:
        fs = [ex.submit(pawn, w, j) for j in jobs] + ([] if only else [ex.submit(things, w)])
        for f in fs: print(*f.result())
