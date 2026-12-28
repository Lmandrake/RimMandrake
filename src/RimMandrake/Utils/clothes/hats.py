"""hats.py: every open hat of the mod Armoury, fitted to the heads that wear it. Called by refit.py (its repair `hats`); alone it only shows.
    python3 hats.py <out.png>     the four helmets with a chin piece, all sets, on a man and on a Gamorrean

A worn hat lies one to one on the 512 canvas of the head. The marks of the heads on that canvas (the owner, Dec 28 2026: "the chin should be one place to focus on
where it must attach properly"):
    the chin   358 on every head; a strap goes UNDER it. Only a head with the chin of a man (its mark `manlikeChin`) has a place for a strap or a chin bar.
    the brow   224 on every painted head (`highEyes`), 206 on a head whose eyes lie right under its crown (`highBrows`: the Gamorrean, the Defel)
    the crown  153; a shell stands about 20 above it.
So one hat has up to six pictures, and RM_Wardrobe.cs picks by the marks of the head:
    <path>                                          no chin piece, for the eyes of the game's own heads
    RM_PaintedClothes/OnPaintedBodies/<path>        the same, up at the brow of a painted head
    RM_PaintedClothes/OnHighBrows/<path>            the same, up at the highest brow
    RM_PaintedClothes/OnManChins/[OnPaintedBodies/]<path>   with its strap under the chin, or with its chin bar
The paintings as they came from the painter are in hats_src/."""
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as N
from scipy.interpolate import splev, splprep

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fit
from fit import S, SLIM, VIEWS, remap, right

HERE = Path(__file__).resolve().parent
OURS, CHINS, HIGH = "RM_PaintedClothes/", "OnManChins/", "OnHighBrows/"
HIGH_EYES, HIGH_BROWS = 226, 206
Z = 4
STRAP = "Helmets/CombatHelmet"
# the helmet with a chin bar: its painting, and for the front and the side the line where the bar is cut off (the cheek piece ends there)
BARS = {
    "Republic/trooper/TSF/Helmet": ("security", [(184, 296), (186, 330), (178, 352), (170, 372)], [(262, 296), (258, 318), (246, 340), (226, 362)]),
    "Republic/trooper/Helmet": ("fleet", [(181, 292), (184, 318), (182, 338), (170, 372)], [(236, 292), (232, 312), (224, 334), (206, 362)]),
    "Helmets/LightBattleHelmet": ("light_battle", [(186, 296), (188, 318), (182, 340), (170, 380)], [(268, 296), (268, 322), (258, 348), (236, 380)]),
}
CAPS = "Republic/officer/hat", "Sith/uniform/hat", "Sith/uniform/ensign/hat", "GenericMilitaryFatigues/hat", "Headbands/bandana"        # painted over the brows of every painted head
# painted for the brow of a painted head, but too low for the highest brow
OPEN = ("Helmets/MilitaryHelmet", "Helmets/TotJMilHelmet/MilitaryHelmet",
        "Helmets/RepPilotHelmet/MilitaryHelmet", "Jedi/cloak_1/hood", "Robes/jawa/hood", "Rebel/PaoHat/PaoHat", "Rebel/PaoHat/PaoHat_Goggles", "RebelEngineer/hat", "headwrap/openheadwrap")
LOW = "Rebel/PaoHat/PaoHat",                                               # its brim lies over the brows of a painted man too
FRONT = {"Headbands/bandana": (322, .25), "Helmets/MilitaryHelmet": (322, .62), "Helmets/TotJMilHelmet/MilitaryHelmet": (322, .62), "Helmets/RepPilotHelmet/MilitaryHelmet": (322, .55)}
#   from the side the front end stood far out before the brow: what lies beyond the first number comes back to that part
CHINCLOTH = {"RebelEngineer/hat": 0, "headwrap/openheadwrap": 16}           # from the side the cloth at the chin goes down by so much, under the chin and off the mouth
BROAD = {"GenericMilitaryFatigues/hat": (1.10, 20, 1, 24), "Headbands/bandana": (1.04, 10, .72), "Republic/officer/hat": (1.08, 0, 1, 18), "Sith/uniform/hat": (1.08, 0, 1, 20), "Sith/uniform/ensign/hat": (1.08, 0, 1, 18)}
#   a head with the highest brow is broad too: there the cap is wider by the first number, and from behind it sits lower by the second; the band is narrower by the
#   third, so that the horns and the crown stand above it; and from the front and the side it goes up by the fourth, or his eyes were gone under the brim
PEAKS = {"Republic/officer/hat": (33, 26), "Sith/uniform/hat": (12, 14)}  # from the side: its tip, that hung before the eye, goes up by so much more, and its back by so much, or the cap stood tipped back


@lru_cache(maxsize=None)
def source(name, v):
    im = Image.open(HERE / "hats_src" / f"{name}_{v}.png").convert("RGBA").resize((S, S), Image.LANCZOS)
    if v != "east" or name not in ("security", "fleet"): return im
    y, x = grid(); return remap(im, y, np.where(x < 232, np.clip(232 - (232 - x) / .82, 0, S - 1), x))       # from the side the shell stood a hand's breadth behind the skull


def grid(): return np.mgrid[0:S, 0:S].astype(float)


def shell():
    """The combat helmet without its strap, as wide as a head."""
    out = {}
    for v in VIEWS:
        a = np.asarray(source("combat", v)).astype(np.float32).copy(); y, x = grid(); dark = N.gaussian_filter(a[..., :3].mean(2), 1) < 128
        off = {"south": (y > 322) | (y > 284) & dark | (y > 300) & (np.abs(x - 256) < 88), "east": (y > 339) | (y > 296) & (x > 178) & dark | (y > 290) & (x > 214), "north": (y > 293) | (y > 262) & dark}[v]
        # the pads end in a smooth line; what the strap covered takes the paint beside it
        on = (a[..., 3] > 128) & ~N.binary_dilation(off, iterations=2); disk = np.hypot(*np.mgrid[-7:8, -7:8]) <= 7; on = N.binary_opening(N.binary_closing(on, disk), disk[3:12, 3:12]); lab, n = N.label(on)
        on = N.gaussian_filter((lab == 1 + int(np.argmax(N.sum(on, lab, range(1, n + 1))))).astype(float), 3); near = N.distance_transform_edt((a[..., 3] < 200) | N.binary_dilation(off, iterations=3), return_indices=True)[1]
        low = np.arange(S) > {"south": 262, "east": 292, "north": 250}[v]; edge = np.clip((on - .5) * 7 + .5, 0, 1); inside = N.distance_transform_edt(on > .5)
        a[..., :3] = np.where(low[:, None, None], a[..., :3][near[0], near[1]] * (1 - .30 * np.exp(-(inside - 1).clip(0) / 4))[..., None], a[..., :3]); a[..., 3] = np.where(low[:, None], edge * 255, a[..., 3])
        k = .95 if v == "east" else .90; mid = 262 if v == "east" else 256
        out[v] = remap(Image.fromarray(a.astype(np.uint8), "RGBA"), y, np.clip(mid + (x - mid) / k, 0, S - 1))
    return out


def band(points, wide, thin=1.):
    """A leather strap along a line: round across, a little lighter at its middle, with a fine seam. thin: how wide its last quarter becomes, where it turns away."""
    im = np.zeros((S * Z, S * Z, 4), np.float32); (tck, _) = splprep(np.array(points, float).T, s=0, k=min(3, len(points) - 1)); q = np.array(splev(np.linspace(0, 1, 900), tck)).T * Z
    m = Image.new("L", (S * Z, S * Z)); ImageDraw.Draw(m).line([tuple(p) for p in q], fill=255, width=2); d, near = N.distance_transform_edt(np.asarray(m) == 0, return_indices=True); d /= Z
    if thin < 1: wide = wide * np.interp(near[1] / Z, (points[-1][0] - 45, points[-1][0]), (1, thin))
    t = np.clip(d / (wide / 2), 0, 1.2); rng = np.random.default_rng(7); grain = N.gaussian_filter(rng.normal(0, 1, t.shape), 5); grain *= 4 / grain.std()
    tone = 96 - 44 * t ** 2.2 + grain - 16 * np.exp(-((t - .72) / .07) ** 2)
    im[..., :3] = tone[..., None]; im[..., 3] = np.clip((wide / 2 - d) * Z / 1.6 + .5, 0, 1) * 255
    return Image.fromarray(im.clip(0, 255).astype(np.uint8), "RGBA").resize((S, S), Image.LANCZOS)


def buckle(im, at, angle, w=17, h=19):
    k = 8; b = Image.new("RGBA", (40 * k, 40 * k)); d = ImageDraw.Draw(b); c = 20 * k
    for g, tone in ((0, 92), (1.3, 168), (3.2, 200), (5, 150)): d.rounded_rectangle([c - w * k / 2 + g * k, c - h * k / 2 + g * k, c + w * k / 2 - g * k, c + h * k / 2 - g * k], 3 * k, fill=(tone, tone, tone, 255))
    b = b.rotate(angle, Image.BICUBIC).resize((40, 40), Image.LANCZOS); im.alpha_composite(b, (round(at[0] - 20), round(at[1] - 20)))


def strapped(hat, up):
    """The shell with a strap from inside its cheek pads along the jaw and under the chin. up: how far the pads went up. From behind no strap shows."""
    out = {}
    for v in VIEWS:
        im = Image.new("RGBA", (S, S))
        if v == "south":
            half = [(171, 268 - up), (177, 284 - up / 2), (186, 304), (199, 326), (222, 350), (256, 361)]; im.alpha_composite(band(half + [(512 - x, y) for x, y in half[-2::-1]], 13)); buckle(im, (318, 319), 58)
        elif v == "east": im.alpha_composite(band([(192, 298 - up), (206, 317 - up / 3), (232, 338), (264, 351), (304, 357)], 13, .35)); buckle(im, (219, 329), -38)
        im.alpha_composite(hat[v]); out[v] = im
    return out


def open_jaw(name, front, side):
    """The helmet without its chin bar: the cheek pieces end in a round edge."""
    out = {"north": source(name, "north")}
    for v, line in (("south", front), ("east", side)):
        a = np.asarray(source(name, v)).astype(np.float32).copy(); m = Image.new("L", (S * Z, S * Z)); d = ImageDraw.Draw(m); (tck, _) = splprep(np.array(line, float).T, s=0, k=3); q = [tuple(p * Z) for p in np.array(splev(np.linspace(0, 1, 200), tck)).T]
        d.polygon(q + [(S * Z, S * Z), (S * Z, q[0][1])], fill=255)
        cut = np.asarray(m.resize((S, S), Image.LANCZOS)) / 255.
        if v == "south": cut = np.where(np.arange(S)[None] <= 256, cut, 0); cut = np.maximum(cut, cut[:, ::-1])
        inner = N.distance_transform_edt(cut < .5); near = (cut.max() > 0) & (a[..., 3] > 0)
        a[..., :3] *= np.where(near, 1 - .42 * np.exp(-((inner - 1) / 4.5).clip(0)), 1)[..., None]; a[..., 3] *= 1 - cut; a[a[..., 3] < 3] = 0
        out[v] = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")
    return out


def up_to(ims, eyes, brows, path=""):
    """The hat, up until the brows show. -> its pictures and how far it went at its lower edge, or None when it sits well."""
    old = fit.EYES, fit.BROWS; fit.EYES, fit.BROWS = eyes, brows
    try: sy = fit.lift(ims["south"], min(int(np.where(right(im) >= 0)[0][0]) for im in ims.values()))
    finally: fit.EYES, fit.BROWS = old
    if sy is None: return None
    y, x = np.mgrid[0:S, 0:S]; out = {}; peak, back = PEAKS.get(path, (0, 0))
    for v, im in ims.items(): out[v] = remap(im, np.interp(y + (peak * np.clip((x - 220) / 150, 0, 1) + back * np.clip((250 - x) / 150, 0, 1) if v == "east" else 0), y[:, 0], sy), x)
    return out, float(np.interp(300, sy, np.arange(S)) * -1 + 300)


def profile(path, im):
    y, x = grid(); far, k = FRONT.get(path, (0, 1)); down = CHINCLOTH.get(path, 0) * np.clip((y - 285) / 25, 0, 1) * np.clip((x - 215) / 60, 0, 1)
    return remap(im, y - down, np.where(x > far, far + (x - far) / k, x)) if far or down.any() else im


def broad(path, ims):
    wide, low, thin, more = (*BROAD.get(path, (1, 0)), 1, 0)[:4] if len(BROAD.get(path, (1, 0))) != 3 else (*BROAD[path], 0); y, x = grid(); mid = dict(south=256, east=250, north=256)
    foot = 206 if thin < 1 else 0; up = lambda y: np.where(y < foot, foot - (foot - y) / thin, y)
    return ims if wide == 1 else {v: remap(im, np.clip(up(y - (low if v == "north" else -more)), 0, S - 1), np.clip(mid[v] + (x - mid[v]) / wide, 0, S - 1)) for v, im in ims.items()}


def under_the_chin(ims):
    """The engineer's cap: its cloth lay over the mouth like a bandage and left the chin bare, and from behind two holes looked out like eyes. The cloth goes under
    the chin and leaves the mouth free; from behind the cap reaches down to it."""
    out = {}; y, x = grid()
    for v, im in ims.items():
        a = np.asarray(im).astype(np.float32)
        if v == "south":                                                       # the hanging ends at the sides stay; the cloth between them goes down and gets thinner
            mid = np.clip((78 - np.abs(x - 256)) / 34, 0, 1); mid = mid * mid * (3 - 2 * mid); at = np.where(y > 282, np.where(y < 331, y - 31, 300 + (y - 331) * 1.55), y); at = np.where((y > 251) & (y <= 313), 268, at)
            im = remap(im, np.clip(y + (at - y) * mid * (y > 250), 0, S - 1), x)
        elif v == "east":
            t = np.clip((x - 235) / 110, 0, 1); t = t * t * (3 - 2 * t); down = 40 * t; low = np.clip((y - 270) / 1, 0, 1); im = remap(im, np.where(y > 270, np.clip(y - down, 268, S - 1), y), np.where((y > 270) & (x > 262), 262 + (x - 262) / (1 - .16 * t), x))
        else:
            fill = np.asarray(remap(im, np.clip(158 + (y - 236) * .55, 0, 206), np.clip(256 + (x - 256) / .93, 0, S - 1))).astype(np.float32).copy(); fill[..., :3] *= (.86 - .22 * np.exp(-((y - 246) / 9).clip(0)))[..., None]
            fill[(y < 232) | (y > 318)] = 0; under = Image.fromarray(fill.clip(0, 255).astype(np.uint8), "RGBA"); under.alpha_composite(im); im = under
        out[v] = im
    return out


def sets(get):
    """(picture path without its side) -> pictures, for every open hat. get(path, side): the picture in the mod."""
    out = {}
    def fitted(path, ims, lifted=True):
        p = f"SWApparel/{path}"
        if lifted and (got := up_to(ims, fit.EYES, fit.BROWS, path)): out[OURS + SLIM + "/" + p] = got[0]
        if got := up_to(ims, HIGH_EYES, HIGH_BROWS, path): out[OURS + HIGH + p] = broad(path, got[0])
    plain = shell(); out[f"SWApparel/{STRAP}"] = plain; fitted(STRAP, plain); out[f"{OURS}{CHINS}SWApparel/{STRAP}"] = strapped(plain, 0)
    high, up = up_to(plain, fit.EYES, fit.BROWS); out[f"{OURS}{CHINS}{SLIM}/SWApparel/{STRAP}"] = strapped(high, up)
    for path, (name, front, side) in BARS.items():
        jaw = open_jaw(name, front, side); out[f"SWApparel/{path}"] = jaw; fitted(path, jaw, False); out[f"{OURS}{CHINS}SWApparel/{path}"] = {v: source(name, v) for v in VIEWS}
    for path in CAPS + OPEN:
        ims = {v: get(f"SWApparel/{path}_{v}") for v in VIEWS}; ims["east"] = profile(path, ims["east"])
        if path == "RebelEngineer/hat": ims = under_the_chin(ims)
        fitted(path, ims, path in CAPS + LOW)
        if path in {**FRONT, **CHINCLOTH}: out.setdefault(f"{OURS}{SLIM}/SWApparel/{path}", ims)      # the plain path keeps the first painting, which this reads again
    return out


if __name__ == "__main__":
    from refit import get as g
    got = sets(lambda p: g("Armoury", p)); print("\n".join(got)); P = HERE / "people"; names = [STRAP, *BARS]; W = Image.new("RGB", (6 * 330, len(names) * 2 * 330), (118, 105, 84))
    def person(who, v):
        head = P / f"{who}_{v}.png" if who != "gamorrean" else HERE.parents[2] / f"RimStarWars/StarWarsRaces/Textures/RimMandrakeSW/Heads/Gamorrean/Gamorrean_Head_{v}.png"
        a = np.asarray(Image.open(head).convert("RGBA").resize((S, S), Image.LANCZOS)).astype(np.float32).copy()
        if who == "gamorrean": a[..., :3] *= np.array((130, 160, 96)) / 255.
        return Image.fromarray(a.astype(np.uint8), "RGBA")
    for r, n in enumerate(names):
        for k, (who, order) in enumerate((("man_bald", (CHINS + SLIM + "/", CHINS)), ("gamorrean", (HIGH, "")))):
            key = next(q for q in [f"{OURS}{o}SWApparel/{n}" if o else f"SWApparel/{n}" for o in order] if q in got)
            for c, v in enumerate(VIEWS):
                im = person(who, v); im.alpha_composite(got[key][v]); im = im.crop((76, 60, 436, 420)).resize((330, 330), Image.LANCZOS); W.paste(im, ((c + 3 * k) * 330, r * 330), im)
    W.crop((0, 0, 6 * 330, len(names) * 330)).save(sys.argv[1])
