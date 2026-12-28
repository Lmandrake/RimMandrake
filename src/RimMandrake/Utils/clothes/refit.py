"""refit.py: worn pictures of our Star Wars mods that sat badly on a person, set right by program from the painting that is there (no new order).
    python3 refit.py <out>       writes every picture below <out>/<mod>/Textures
    python3 refit.py --install   writes them into the mods, through the art ledger
What was wrong, seen in the game on 11 people (Dec 27 2026): caps lay over the eyes of every painted head; four cloaks had no picture for a fat body, so he and
every Gamorrean wore a red cross; straps stood out beside the shoulder like wings; the gaunt body of seven peoples had the game's thick black line; the
flamethrower's pack showed a blank slab behind the head; an open armhole was a black hole into an empty man; the bellies of fat people stood out of three
suits, and a vest and a coat stood out like boards; four hand weapons still had the black line. A second run finds nothing left to do but the caps, the cloaks,
the pack and the pictures for the ground, which it makes the same again."""
import io, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as N
from scipy.spatial import ConvexHull

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fit import S, SLIM, VIEWS, lift, remap, right
from own_cuts import between, body_mask

SRC = Path(__file__).resolve().parents[3] / "RimStarWars"
ARM = "Armoury", "RM_PaintedClothes/" + SLIM + "/"
CAPS = ("GenericMilitaryFatigues/hat", "Headbands/bandana", "Republic/officer/hat", "Sith/uniform/ensign/hat", "Sith/uniform/hat", "Helmets/CombatHelmet")
PEAKS = {"Republic/officer/hat": 36, "Sith/uniform/hat": 20}             # from the side the peak hung before the eye: its tip goes up by so much more
CLOAKS = ("JediRevan", "Nihilus", "Revan")
STRAPS = ("bandolier_double", "bandolier_traveler", "bandolier_chewbacca", "bandolier_knife")
GAUNT = "RimMandrakeSW/SWX/Pawn/BodyType/Gaunt"


def get(mod, path): return Image.open(SRC / mod / "Textures" / f"{path}.png").convert("RGBA").resize((S, S), Image.LANCZOS)
def there(mod, path): return (SRC / mod / "Textures" / f"{path}.png").exists()


def caps():
    """A cap goes up until the brows show, as the game's own hats do on the painted heads."""
    y, x = np.mgrid[0:S, 0:S]
    for c in CAPS:
        ims = {v: get("Armoury", f"SWApparel/{c}_{v}") for v in VIEWS}
        tops = [int(np.where(right(im) >= 0)[0][0]) for im in ims.values()]; sy = lift(ims["south"], min(tops))
        if sy is None: raise SystemExit(f"{c}: sits well already; take it off the list")
        for v, im in ims.items():
            peak = PEAKS.get(c, 0) * np.clip((x - 220) / 150, 0, 1) if v == "east" else 0
            yield ARM[0], f"{ARM[1]}SWApparel/{c}_{v}", remap(im, np.interp(y + peak, y[:, 0], sy), x)


def cloaks():
    for c in CLOAKS:
        p = f"SWApparel/CharacterOutfits/Immortalus_SithLords/Capes/{c}/apparel"
        for v in VIEWS: yield "Armoury", f"{p}_Fat_{v}", carried(get("Armoury", f"{p}_Male_{v}"), "Male", "Fat", v)


def carried(im, first, second, v, faces=False):
    sy, sx = between((first, v), (second, v, faces), "skin" if faces and second == "Hulk" else ""); return edge(remap(im, np.clip(sy, 0, S - 1), np.clip(sx, 0, S - 1)))


def edge(im):
    """Nothing is smeared along the edge of the canvas."""
    a = np.asarray(im).copy(); a[:2] = a[-2:] = 0; a[:, :2] = a[:, -2:] = 0; return Image.fromarray(a, "RGBA")


def straps():
    """A strap ends where the body turns away. A pouch that hangs beside the hip stays: only what stands out above the waist goes, and every end of a cross belt."""
    for c in STRAPS:
        p = f"SWApparel/Accessories/{c}/Apparel"
        for v in VIEWS:
            for b in ("Male", "Female", "Thin", "Fat", "Hulk"):
                if not there("Armoury", f"{p}_{b}_{v}"): continue
                im = get("Armoury", f"{p}_{b}_{v}")
                for faces in (False, True):
                    if faces and (b not in ("Female", "Thin", "Hulk")): continue
                    q = carried(im, b, b, v, True) if faces else im
                    m = body_mask(b, v, faces); rows = np.where(m.any(1))[0]; u = (np.arange(S)[:, None] - rows[0]) / (rows[-1] - rows[0])
                    keep = N.binary_dilation(m, iterations=4) | ((u > (.55 if c in ("bandolier_traveler", "bandolier_chewbacca") else 9)))
                    a = np.asarray(q).astype(np.float32).copy()
                    if not faces and not (a[..., 3][~N.binary_dilation(keep, iterations=2)] > 60).any(): continue        # done before
                    a[..., 3] *= np.clip(N.gaussian_filter(keep.astype(np.float32), 1.2) * 1.2 - .1, 0, 1)
                    yield "Armoury", (ARM[1] if faces else "") + f"{p}_{b}_{v}", Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")


def gaunt():
    """The gaunt body: the painted thin body, with the ribs and the hip bones of the old drawing laid in softly and without its black ring."""
    for v in VIEWS:
        old = np.asarray(get("StarWarsRaces", f"{GAUNT}_{v}")).astype(np.float32); skin = np.asarray(Image.open(Path(__file__).parent / "people" / "bodies" / f"Thin_{v}.png").convert("RGBA").resize((S, S), Image.LANCZOS)).astype(np.float32)
        grey = old[..., :3].mean(2); on = old[..., 3] > 200
        if np.median(grey[on & ~N.binary_erosion(on, iterations=5)]) > 60: continue                 # done before: its ring is gone
        inside = N.binary_erosion(on & N.binary_opening(grey > 110, iterations=3), iterations=5)
        fill = np.where(inside, grey, 0); w = N.gaussian_filter(inside.astype(np.float32), 14) + 1e-3; low = N.gaussian_filter(fill, 14) / w     # the bones are what is darker than its neighbourhood
        bone = np.where(inside, np.clip(grey / np.maximum(low, 1), .55, 1.), 1.); soft = N.gaussian_filter(N.gaussian_filter(inside.astype(np.float32), 5) * (1 - bone), 2.4)
        out = skin.copy(); out[..., :3] *= (1 - 1.15 * soft)[..., None]
        yield "StarWarsRaces", f"{GAUNT}_{v}", Image.fromarray(out.clip(0, 255).astype(np.uint8), "RGBA")


def pack():
    """From the front the pack shows its own tanks at both sides of the wearer, in his shade, and is no wider than the back view."""
    p = "SWApparel/Accessories/backpacks/backpack_scorch"; a = np.asarray(get("Armoury", f"{p}_north").transpose(Image.FLIP_LEFT_RIGHT)).astype(np.float32).copy()
    a[..., :3] *= .62; im = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA"); y, x = np.mgrid[0:S, 0:S].astype(float)
    top = 256 - 60; yield "Armoury", f"{p}_south", edge(remap(im, np.clip(256 + (y - 256 - 34) / .74, 0, S - 1), np.clip(256 + (x - 256) / .86, 0, S - 1)))


def ground():
    """What nobody wears lies there as the front of what is worn: the wraps and the cape had the old outlined drawing."""
    for p in ("DesertWraps/Spiral/Wraps", "DesertWraps/Banded/Wraps", "DesertWraps/Draped/Wraps", "DesertWraps/Segmented/Wraps", "CharacterOutfits/Immortalus_SithLords/Capes/Malak/apparel"):
        im = get("Armoury", f"SWApparel/{p}_Male_{'north' if 'Malak' in p else 'south'}"); im = im.crop(im.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox()); k = 216 / max(im.size); im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        o = Image.new("RGBA", (256, 256)); o.alpha_composite(im, ((256 - im.width) // 2, (256 - im.height) // 2)); yield "Armoury", f"SWApparel/{p}", o


ARMHOLES = ("CharacterOutfits/Immortalus_SithLords/Nihilus/apparel", "CharacterOutfits/Immortalus_SithLords/Revan/apparel", "CharacterOutfits/Jolee/Apparel", "CharacterOutfits/Visas/Apparel",
            "CombatSuit/Apparel", "CombatSuit/camo/Apparel", "CombatSuit/cinnagar/Apparel", "CombatSuit/echani/Apparel", "CombatSuit/light/Apparel", "CombatSuit_Heavy/Apparel", "CombatSuit_Heavy/eriadu/Apparel", "Jedi/tunic_1/Apparel", "Robes/onderon/Apparel", "Undersuits/light/Apparel", "Undersuits/rebel/Apparel", "Undersuits/trendy/Apparel")


def armhole(a, lined=False):
    """The open or dark opening in the flank of a side view, or None."""
    solid = a[..., 3] > 90; lab, n = N.label(N.binary_fill_holes(solid) & ~solid); sizes = N.sum(lab > 0, lab, range(1, n + 1)) if n else [0]
    if max(sizes) > .006 * solid.sum(): return N.binary_dilation(lab == 1 + int(np.argmax(sizes)), iterations=4)
    on = a[..., 3] > 200; g = N.gaussian_filter(a[..., :3].mean(2), 2); rows, cols = np.where(on.any(1))[0], np.where(on.any(0))[0]; med = np.median(g[on]); best = None
    u = (np.arange(S)[:, None] - rows[0]) / (rows[-1] - rows[0]); t = (np.arange(S)[None] - cols[0]) / (cols[-1] - cols[0]); dark = N.binary_erosion(on, iterations=4) & (u < .62)
    for part in (.78,) if lined else (.62, .36):                        # lined: one sees the pale inside of the cloth; the last: a dark opening that touches a dark trim
      lab, n = N.label(N.binary_opening(dark & (g < med * part), iterations=4)) if best is None else (None, 0)
      for i in range(1, n + 1):
        m = lab == i; y, x = np.where(m); box = (np.ptp(y) + 1) * (np.ptp(x) + 1)
        if .006 * on.sum() < m.sum() < .16 * on.sum() and .1 < t[0, x].mean() < .62 and .12 < u[y, 0].mean() < .5 and m.sum() > .30 * box and (best is None or m.sum() > best.sum()): best, cut = m, part + .12
    if best is None: return None
    if lined:                                                           # its bright side has the colour of the cloth: the hull of what is dark is the opening
        q = np.argwhere(best)[:, ::-1]; q = q[ConvexHull(q).vertices]; im = Image.new("L", (S, S)); ImageDraw.Draw(im).polygon([tuple(map(int, k)) for k in q], fill=1); return N.binary_dilation(np.asarray(im) > 0, iterations=5)
    return N.binary_fill_holes(N.binary_closing(N.binary_propagation(best, mask=dark & (g < med * cut) & N.binary_dilation(best, iterations=9)), iterations=9))

LINED = "Undersuits/light/Apparel", "Undersuits/rebel/Apparel"


def sleeves(a):
    """The dark half moons at the two edges of a front or back view, where the armholes turn away."""
    on = a[..., 3] > 200; g = N.gaussian_filter(a[..., :3].mean(2), 2); rows = np.where(on.any(1))[0]; med = np.median(g[on]); u = (np.arange(S) - rows[0]) / (rows[-1] - rows[0])
    lab, n = N.label(N.binary_opening(on & (g < med * .64), iterations=3)); l, r = (fill(v) for v in ends(on))
    for i in range(1, n + 1):
        m = lab == i; y, x = np.where(m); t = ((x - l[y]) / np.maximum(r[y] - l[y], 1)).mean()
        if .003 * on.sum() < m.sum() < .08 * on.sum() and abs(t - .5) > .27 and .08 < u[y].mean() < .5 and np.ptp(y) > .8 * np.ptp(x): yield N.binary_fill_holes(N.binary_propagation(m, mask=on & (g < med * .68) & N.binary_dilation(m, iterations=6)))


def close(a, m):
    """Cloth over the opening `m`: the colour round it, the brush strokes below it, a little shade to its edge."""
    near = N.binary_dilation(m, iterations=5) & (N.binary_erosion(a[..., 3] > 90, iterations=1) | m); ring = N.binary_dilation(near, iterations=16) & ~near & (a[..., 3] > 200); c = a[..., :3]; grey = c.mean(2); ring &= grey > np.median(grey[ring]) * .8
    wide = lambda q: N.gaussian_filter(q, 16) + .02 * N.gaussian_filter(q, 60)
    w = wide(ring.astype(np.float32)) + 1e-6; new = np.dstack([wide(c[..., k] * ring) / w for k in range(3)])
    grain = N.gaussian_filter(grey, 1) - N.gaussian_filter(grey, 7); y, x = np.where(m); h = int(np.ptp(y)) + 14
    grain = np.clip(np.roll(grain, -h, 0), -9, 9) * (np.roll(a[..., 3], -h, 0) > 200)
    d = np.clip(N.distance_transform_edt(near) / max(8., .42 * min(np.ptp(y), np.ptp(x))), 0, 1); Y, X = np.mgrid[0:S, 0:S]; side = ((X - x.mean()) / (np.ptp(x) + 1) + (Y - y.mean()) / (np.ptp(y) + 1))
    shade = (.80 + .22 * np.sqrt(d)) * (1 - .10 * side); new = new * shade[..., None] + grain[..., None]
    soft = np.clip(N.gaussian_filter(near.astype(np.float32), 1.3), 0, 1)[..., None]; a = a.copy(); a[..., :3] = c * (1 - soft) + new * soft; a[..., 3] = np.where(near, 255, a[..., 3]); return a


def armholes():
    """No arm is ever drawn, so an open armhole is a black hole into an empty man. The cloth closes over it, round like the end of a shoulder; its edge stays as the seam."""
    for p in ARMHOLES:
        for b in ("Male", "Female", "Thin", "Fat", "Hulk"):
            for v in VIEWS:
                path = f"SWApparel/{p}_{b}_{v}"; a = np.asarray(get("Armoury", path)).astype(np.float32); holes = [m for m in ([armhole(a, p in LINED)] if v == "east" else [] if "cinnagar" in p else sleeves(a)) if m is not None]     # its dark trim runs into the armhole
                for m in holes: a = close(a, m)
                if holes: yield "Armoury", path, Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")


def ends(q):
    """The first and the last covered place of each row (nan where a row is empty)."""
    return tuple(np.array([f(np.flatnonzero(r)) if r.any() else np.nan for r in q], float) for f in (lambda k: k[0], lambda k: k[-1]))


def fill(v): k = np.arange(len(v)); return np.interp(k, k[~np.isnan(v)], v[~np.isnan(v)])


def under(im, m):
    """Each column of the lower half reaches a little under the body `m`; loose specks go."""
    y, x = np.mgrid[0:S, 0:S].astype(float); d = N.gaussian_filter1d(fill(ends((np.asarray(im)[..., 3] > 90).T)[1]), 5); D = N.gaussian_filter1d(np.fmax(d, ends(m.T)[1] + 5), 5)
    a = np.asarray(remap(im, np.where(y > 300, np.clip(300 + (y - 300) * ((d - 300) / np.maximum(D - 300, 1))[None], 0, S - 1), y), x)).copy()
    lab, n = N.label(N.binary_opening(a[..., 3] > 90, iterations=5)); a[~N.binary_dilation(lab == 1 + int(np.argmax(N.sum(lab > 0, lab, range(1, n + 1)))), iterations=5)] = 0
    return edge(Image.fromarray(a, "RGBA"))


def belly():
    """The heavy plate of the Gamorrean enforcer (and of the Echani suit): on a fat body his belly stood out in front of it and under it, and its hip band flew out behind."""
    for v in ("south", "east"):
        p = f"SWApparel/HeavyBattleArmor/matrix/Apparel_Fat_{v}"; im = get("Armoury", p); on = np.asarray(im)[..., 3] > 90; m = body_mask("Fat", v); y0 = np.where(on.any(1))[0][0]
        y, x = np.mgrid[0:S, 0:S].astype(float); rows = np.arange(S, dtype=float)
        if (m & ~on & (rows > y0 + 60)[:, None]).sum() < 60: continue                              # done before
        if v == "east":
            (l, r), (bl, br) = (map(fill, ends(q)) for q in (on, m)); low = np.clip((rows - 230) / 50, 0, 1)
            L = N.gaussian_filter1d(l + low * (np.maximum(l, bl - 9) - l), 7); R = N.gaussian_filter1d(np.where(rows > y0 + 60, np.maximum(r, br + 4), r), 7)
            im = remap(im, y, np.clip(l[:, None] + (x - L[:, None]) * ((r - l) / np.maximum(R - L, 1))[:, None], 0, S - 1))
        yield "Armoury", p, under(im, m)


SNUG = {"Accessories/jacket_smuggler/Apparel": (None, 5, ("Male", "Female", "Thin", "Fat", "Hulk")), "CharacterOutfits/Jolee/Apparel": (None, 9, ("Fat", "Hulk")), "MidBattleArmor/cinnagar/Apparel": (4, None, ("Fat",)), "CharacterOutfits/Juhani/Apparel": (4, None, ("Fat",))}


def snug(armhole_repairs=None):
    """Each row of a garment ends at least `low` and at most `high` points beside the body: the gunman's vest stood out like a board, the hermit's coat had a shelf behind the neck, and two suits left a rim of a fat man's skin."""
    for p, (low, high, bodies) in SNUG.items():
        for b in bodies:
            for v in VIEWS:
                path = f"SWApparel/{p}_{b}_{v}"
                im = armhole_repairs.get(path) if armhole_repairs is not None else None
                if im is None:
                    im = get("Armoury", path)
                on = np.asarray(im)[..., 3] > 90; (l, r), (bl, br) = (map(fill, ends(q)) for q in (on, body_mask(b, v))); y, x = np.mgrid[0:S, 0:S].astype(float); rows = np.where(on.any(1))[0]
                if high is not None: mid = (bl + br) / 2; L, R = np.maximum(l, np.minimum(bl - high, mid - 50)), np.minimum(r, np.maximum(br + high, mid + 50))      # the neck keeps its width
                else: k = np.clip((np.arange(S) - rows[0] - 60) / 30, 0, 1); L, R = l + k * (np.minimum(l, bl - low) - l), r + k * (np.maximum(r, br + low) - r)
                L, R = N.gaussian_filter1d(L, 6), N.gaussian_filter1d(R, 6); at = slice(rows[0] + 12, rows[-1] - 12)
                if max(np.abs(L - l)[at].max(), np.abs(R - r)[at].max()) < 7: continue           # done before
                yield "Armoury", path, edge(remap(im, y, np.clip(l[:, None] + (x - L[:, None]) * ((r - l) / np.maximum(R - L, 1))[:, None], 0, S - 1)))


WEAPONS = dict(kotorholdout_needler="kotorholdout_needler", kotorionpistol_aratech="kotorionpistol_aratech", kotordiscarbine="kotordiscarbine")
WEAPONS["Things/Weapons/E-60R_Missile_Launcher"] = "e_60r_missile_launcher"


def weapons():
    """The four hand weapons that still had the black line, painted new (orders weapnew_*_v2 in the art queue); each is as long in the hand as it was."""
    for path, name in WEAPONS.items():
        f = Path(f"/mnt/d/ClaudeWork/rimmandrake/artpipe/_artsrc/weapnew_{name}_v2/weapnew_{name}_v2.png"); old = get("Armoury", path); a = np.asarray(old)
        ring = a[..., 3] > 200; ring &= ~N.binary_erosion(ring, iterations=5)
        if np.median(a[..., :3].mean(2)[ring]) > 25 or not f.exists(): continue                    # done before
        new = Image.open(f).convert("RGBA"); new = new.crop(new.getbbox()); b = old.getbbox(); k = min((b[2] - b[0]) / new.width, 1.); new = new.resize((round(new.width * k), round(new.height * k)), Image.LANCZOS)
        o = Image.new("RGBA", (S, S)); o.alpha_composite(new, ((b[0] + b[2] - new.width) // 2, max(0, (b[1] + b[3] - new.height) // 2))); yield "Armoury", path, o


ALL = (caps, cloaks, straps, gaunt, pack, ground, armholes, belly, snug, weapons)


def pictures():
    armhole_repairs = {}
    for repair in ALL:
        if repair is armholes:
            for mod, path, im in repair():
                armhole_repairs[path] = im
                yield mod, path, im
        elif repair is snug:
            yield from snug(armhole_repairs)
        else:
            yield from repair()


def main(out):
    if out != "--install":
        for mod, path, im in pictures(): o = Path(out) / mod / "Textures" / f"{path}.png"; o.parent.mkdir(parents=True, exist_ok=True); im.save(o, optimize=True)
        return
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "art"))
    from artwrite import TextureWriter
    tw = TextureWriter(__file__); done = list(pictures())                    # all are made before the first is written: some are read again
    for mod, path, im in done: b = io.BytesIO(); im.save(b, "PNG", optimize=True); tw.put(b.getvalue(), SRC / mod / "Textures" / f"{path}.png")
    tw.report()


if __name__ == "__main__": main(sys.argv[1])
