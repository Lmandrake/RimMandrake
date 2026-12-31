"""refit.py: worn pictures of our Star Wars mods that sat badly on a person, set right by program from the painting that is there (no new order).
    python3 refit.py <out>       writes every picture below <out>/<mod>/Textures
    python3 refit.py --install   writes them into the mods, through the art ledger. A name after it (hats, cloaks, ...) does only that repair
What was wrong, seen in the game on 11 people (Dec 27 2026): caps lay over the eyes of every painted head; four cloaks had no picture for a fat body, so he and
every Gamorrean wore a red cross; straps stood out beside the shoulder like wings; the gaunt body of seven peoples had the game's thick black line; the
flamethrower's pack showed a blank slab behind the head; an open armhole was a black hole into an empty man; the bellies of fat people stood out of three
suits, and a vest and a coat stood out like boards; four hand weapons still had the black line. A second run finds nothing left to do but the hats, the cloaks,
the pack and the pictures for the ground, which it makes the same again."""
import io, sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as N
from scipy.spatial import ConvexHull

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fit import S, SLIM, VIEWS, remap
from own_cuts import between, body_mask, frame

SRC = Path(__file__).resolve().parents[3] / "RimStarWars"
GAME = "RimMandrake/PaintedClothes"                                             # the mod with the clothes of the game
ARM = "Armoury", "RM_PaintedClothes/" + SLIM + "/"
CLOAKS = dict(JediRevan="starforge", Nihilus="nihilus", Revan="revan"); WINDOW = 60, 62, 392
STRAPS = ("bandolier_double", "bandolier_traveler", "bandolier_chewbacca", "bandolier_knife")
GAUNT = "RimMandrakeSW/SWX/Pawn/BodyType/Gaunt"


def get(mod, path): return Image.open(folder(mod) / "Textures" / f"{path}.png").convert("RGBA").resize((S, S), Image.LANCZOS)
def folder(mod): return SRC.parent / mod if "/" in mod else SRC / mod
def there(mod, path): return (folder(mod) / "Textures" / f"{path}.png").exists()


def hats():
    """Every open hat for each kind of head: up to its brow, and with its strap or chin bar only on the chin of a man."""
    from hats import GLASS, OURS, broad_one, broad_set, ears_like, over_the_ears, sets, snout_set
    for p in GLASS:
        path = f"RM_PaintedClothes/{SLIM}/{p}"
        if not there(GAME, path + "_south"): continue
        old = {v: get(GAME, f"{path}_{v}") for v in VIEWS}
        for v, im in over_the_ears(old).items():
            yield GAME, f"{path}_{v}", im
            if there(GAME, f"{path}_{v}m"): m = Image.open(folder(GAME) / "Textures" / f"{path}_{v}m.png"); yield GAME, f"{path}_{v}m", ears_like(old, m, v)
    for path, ims in sets(lambda p: get("Armoury", p)).items():
        for v, im in ims.items(): yield "Armoury", f"{path}_{v}", im
    for name in ("RSW_SunCap", "RSW_PatternedHood"):
        root = folder("Garments") / "Textures"
        for path, im in broad_one(root / OURS, root, f"Things/Pawn/Humanlike/Apparel/{name}/{name}"): yield "Garments", OURS + path, im
    for path, im in broad_set(SRC.parent / GAME / "Textures/RM_PaintedClothes"): yield GAME, f"RM_PaintedClothes/{path}", im
    for path, im in snout_set(SRC.parent / GAME / "Textures/RM_PaintedClothes"): yield GAME, f"RM_PaintedClothes/{path}", im


def cloaks():
    """The three long cloaks, new (the owner, Dec 28 2026: they "fit VERY strangely": two rags hung beside the body like wings). Each lies over both shoulders,
    closes at the throat and falls in one sheet. One painted sheet per cloak (orders cloak_*_v1 in the art queue: front, side, back; a cell shows the window WINDOW
    of the canvas of the Male body); every other body and the bodies of the painted people get it carried over."""
    x0, y0, w = WINDOW
    for c, name in CLOAKS.items():
        f = Path(f"/mnt/d/ClaudeWork/rimmandrake/artpipe/_artsrc/cloak_{name}_v1/cloak_{name}_v1.png"); p = f"SWApparel/CharacterOutfits/Immortalus_SithLords/Capes/{c}/apparel"
        if not f.exists(): continue                                             # made on the machine that holds the painted sheet
        sheet = Image.open(f).convert("RGBA")
        for i, v in enumerate(VIEWS):
            a = np.asarray(sheet.crop((512 * i, 0, 512 * i + 512, 518))).copy()     # the hem hangs a little below the cell
            lab, n = N.label(a[..., 3] > 60); keep = lab == 1 + int(np.argmax(N.sum(lab > 0, lab, range(1, n + 1)))); a[~N.binary_dilation(keep, iterations=2)] = 0
            im = Image.new("RGBA", (S, S)); k = w / 512; cell = Image.fromarray(a, "RGBA").resize((w, round(518 * k)), Image.LANCZOS); im.alpha_composite(cell, (x0, y0)); big = im; im = closed(im) if v == "south" else swung(im) if v == "east" else im
            big = big if v == "east" else im                                    # before a belly the front edge does not curve back
            for b in ("Male", "Female", "Thin", "Fat", "Hulk"):
                yield "Armoury", f"{p}_{b}_{v}", on_shoulders(im if b == "Male" else hung(big if b in ("Fat", "Hulk") else im, b, v), b, v)
                if b in ("Female", "Thin", "Hulk"): yield "Armoury", f"{ARM[1]}{p}_{b}_{v}", on_shoulders(hung(im, b, v, True), b, v, True)
            if v == "south": yield "Armoury", p, lying(on_shoulders(im, "Male", v))


CLASP = 281                                                                   # below the chin of every head, so that a player sees what holds the cloak


def closed(im):
    """The two halves meet down to a clasp under the chin and part from there."""
    on = np.asarray(im)[..., 3] > 128; Y, X = np.mgrid[0:S, 0:S].astype(float); left, right = np.full(S, 256.), np.full(S, 256.)
    for y in np.flatnonzero(on[:, :250].any(1) & on[:, 262:].any(1)):
        l, r = np.flatnonzero(on[y, :257]), np.flatnonzero(on[y, 256:])
        if len(l) and len(r): left[y], right[y] = l[-1], 256 + r[0]
    t = np.clip((np.arange(S) - CLASP) / 100, 0, 1); part = t * t * (3 - 2 * t); left, right = (N.gaussian_filter1d(e, 3) for e in (left, right)); l2, r2 = 257 - (257 - left) * part, 255 + (right - 255) * part
    # the cloth is stretched to the middle; its outer 40 points stay
    x = np.where(X <= 256, np.where(X > l2[:, None], X + (left - l2)[:, None], np.minimum(X, 110) + np.clip(X - 110, 0, None) * ((left - 110) / (l2 - 110))[:, None]),
                 np.where(X < r2[:, None], X + (right - r2)[:, None], np.maximum(X, 402) - np.clip(402 - X, 0, None) * ((402 - right) / (402 - r2))[:, None]))
    out = remap(im, Y, np.clip(x, 0, S - 1)); a = np.asarray(out).copy(); seam = np.exp(-((X - 256) / 2.2) ** 2) * (Y < CLASP) * .45; a[..., :3] = a[..., :3] * (1 - seam)[..., None]
    out = Image.fromarray(a, "RGBA"); k = 8; b = Image.new("RGBA", (40 * k, 40 * k)); d = ImageDraw.Draw(b)
    for q, tone in ((13, 58), (11.5, 150), (8.5, 112), (6, 178), (3, 205)): d.ellipse([(20 - q) * k, (20 - q) * k, (20 + q) * k, (20 + q) * k], fill=(tone, tone, tone, 255))
    b = b.resize((40, 40), Image.LANCZOS); out.alpha_composite(b, (256 - 20, CLASP - 20)); return out


def swung(im):
    """From the side the front edge falls from the throat in a soft line, a little back toward the hem, not like a board."""
    on = np.asarray(im)[..., 3] > 128; Y, X = np.mgrid[0:S, 0:S].astype(float); rows = np.flatnonzero(on.any(1)); t = np.clip((np.arange(S) - 210) / (rows[-1] - 210), 0, 1)
    back = 26 * t ** 1.4 - 5 * np.sin(t * 2 * np.pi); near = np.clip((X - 150) / 150, 0, 1); return remap(im, Y, np.clip(X + back[:, None] * near, 0, S - 1))


def hanging(b, v, faces=False):
    """How a cloth hangs from the shoulders of a body: the ends of each row. It falls straight past a waist and a small back, and never comes in again below."""
    _, y0, h, mid, half = frame(b, v, faces, "skin" if b == "Hulk" else ""); top, low = int(y0 + .22 * h), min(int(y0 + h), S - 1); half = np.maximum(half, HUNG[v]); ends = []
    for sign in (-1, 1):
        e = sign * mid + half; k = np.arange(top, low + 1); q = np.c_[k, e[top:low + 1]]; line = [q[0]]
        for p in q[1:]:                                                        # the outer hull of the edge
            while len(line) > 1 and (line[-1] - line[-2])[0] * (p - line[-2])[1] >= (line[-1] - line[-2])[1] * (p - line[-2])[0]: line.pop()
            line.append(p)
        line = np.array(line); e = e.copy(); e[top:low + 1] = np.maximum.accumulate(np.interp(k, line[:, 0], line[:, 1])); e[low + 1:] = e[low]; ends.append(sign * N.gaussian_filter1d(e, 8, mode="nearest"))
    return y0, h, (ends[0] + ends[1]) / 2, (ends[1] - ends[0]) / 2


HUNG = dict(south=84., north=84., east=62.)                                 # a cloth over the shoulders is never narrower than this


def hung(im, b, v, faces=False):
    """The cloak of the Male body on another body. Its hem and its train end inside the canvas."""
    (y0, h, mid, half), (Y0, H, Mid, Half) = hanging("Male", v), hanging(b, v, faces); Y, X = np.mgrid[0:S, 0:S].astype(float); row = np.arange(S)
    low = (np.where(np.asarray(im)[..., 3].max(1) > 60)[0][-1] - y0) / h; H = min(H, (S - 8 - Y0) / low)
    u = np.where(Y > Y0, (Y - Y0) / H, (Y - Y0) / 254.); at = np.clip(y0 + u * np.where(u > 0, h, 254.), 0, S - 1); k = np.interp(at, row, half) / Half[:, None]; dx = X - Mid[:, None]
    for train in np.arange(1, 1.6, .02):                                       # a wide body in the side view: the train is laid closer
        out = remap(im, at, np.clip(np.interp(at, row, mid) + np.where(dx < 0, dx * train, dx) * k, 0, S - 1)); on = np.asarray(out)[..., 3]
        if not (on[:, :6] > 60).any(): break
    if (on[:, -4:] > 60).any(): raise SystemExit(f"a cloak leaves the canvas: {b} {v}")
    return edge(out)


OVER = 12                                                                    # so far above the skin the cloth lies on a shoulder


def shoulder_line(b, v, faces=False):
    """For each column the highest place of a cloth that lies on the shoulders of a body: OVER above them, and past their ends it falls away steeply."""
    m = N.binary_dilation(body_mask(b, v, faces), np.hypot(*np.mgrid[-OVER:OVER + 1, -OVER:OVER + 1]) <= OVER); x = np.arange(S); on = np.flatnonzero(m.any(0)); top = np.argmax(m, 0).astype(float)
    half = {}
    for sign in (-1, 1):                                                       # from the neck outward it only goes down; where the flank begins the cloth leaves the body
        k = np.arange(0, S // 2); c = np.clip(256 + sign * k, 0, S - 1); t = np.where(m.any(0)[c], top[c], np.nan); t = np.where(np.isnan(t), np.inf, t); out = np.empty(len(k)); out[0] = t[0]
        for i in k[1:]: out[i] = min(max(t[i], out[i - 1]), out[i - 1] + 1.5)
        half[sign] = out
    return N.gaussian_filter1d(np.r_[half[-1][:0:-1], half[1], half[1][-1]][:S], 5, mode="nearest")


def on_shoulders(im, b, v, faces=False):
    """The cloth stood up beside the head like two humps, highest on a stout man and a Gamorrean: it comes down on the shoulders. From the side its neckline
    goes in under the jaw and its front hangs before the belly."""
    on = np.asarray(im)[..., 3] > 128; Y, X = np.mgrid[0:S, 0:S].astype(float); rows = np.flatnonzero(on.any(1)); first, last = rows[0], rows[-1]; line = shoulder_line(b, v, faces); down = np.zeros(S)
    for sign in (-1, 1):                                                       # as much as the shoulder needs, and the flank below it goes the same way
        c = np.arange(256, S if sign > 0 else 0, sign); top = np.where(on[:, c].any(0), np.argmax(on[:, c], 0), S); flat = np.r_[True, np.diff(N.gaussian_filter1d(np.minimum(top, 999).astype(float), 3)) < 1.6]; end = int(np.argmin(flat)) or len(c)
        need = np.maximum.accumulate(np.clip(line[c] - top, 0, None)[:end]); down[c[:end]] = need; down[c[end:]] = need[-1]
    if v == "east":
        jaw, back = under_the_jaw(b); end = np.flatnonzero(on.any(0))[-1] - 8; to = jaw - np.argmax(on, 0); to[end:] = to[end]
        if not (faces and b == "Hulk"): t = np.clip((np.arange(S) - back) / 40, 0, 1); down = np.where(np.arange(S) < back, down, np.minimum(down, to) * (1 - t) + to * t)      # his neck is long and bare
    down = N.gaussian_filter1d(down, 9, mode="nearest"); t = np.clip((Y - first - 40) / (last - 20 - first - 40), 0, 1); t = t * t * (3 - 2 * t); y = np.arange(S, dtype=float); out = np.empty((S, S))
    for x in range(S): out[:, x] = np.interp(y, np.maximum.accumulate(y + down[x] * (1 - t[:, x])), y)
    im = edge(remap(im, out, X))
    if v != "east": return im
    p = np.asarray(edge(rounded(before_the_belly(im, b, faces), b, faces))).copy(); on = p[..., 3] > 20; hair = on & ~N.binary_opening(on, np.ones((6, 1))); hair[np.flatnonzero(on.any(1))[0] + 30:] = False      # a line one point thin at the neckline
    p[N.binary_dilation(hair, iterations=1) & ~N.binary_opening(on, np.ones((6, 6)))] = 0; return Image.fromarray(p, "RGBA")


AHEAD = dict(Male=.04, Female=.10, Thin=.09, Fat=.09, Hulk=.10)              # from the side the head stands so many cells before the middle of the body (headOffset in the game)


def under_the_jaw(b):
    """From the side: for each column of a body the height where a neckline goes in under the jaw of every head, a man's and a Gamorrean's, so that the head lies over the cloth and no neck
    and no shirt shows between them (the owner, Dec 30 2026, of the torn cloak on a Gamorrean: "should be lifted up to hide more of his chest and allow his head to be over the cloak")."""
    line = np.full(S, 999.)
    for f in (Path(__file__).parent / "people/man_bald_east.png", SRC / "StarWarsRaces/Textures/RimMandrakeSW/Heads/Gamorrean/Gamorrean_Head_east.png"):
        on = np.asarray(Image.open(f).convert("RGBA").resize((S, S), Image.LANCZOS))[..., 3] > 128; low = np.where(on.any(0), S - 1 - np.argmax(on[::-1], 0) - 123., 999.)
        line = np.minimum(line, np.roll(low, round(AHEAD[b] / 1.5 * S)))
    k = np.arange(S); jaw = np.flatnonzero(line < 900); chin = jaw[np.argmax(line[jaw])]; line[chin:] = line[chin] + .10 * (k[chin:] - chin)              # before the chin the cloth goes on nearly level
    back = int(np.flatnonzero(line[:chin] < 900)[0]); line[:back] = line[back]; return N.gaussian_filter1d(line, 6, mode="nearest"), int(np.flatnonzero((line > line[chin] - 45) & (k >= back))[0])


def before_the_belly(im, b, faces=False):
    """From the side: the front of the cloth hangs before the chest and the belly and falls straight from where the belly stands out farthest."""
    a = np.asarray(im)[..., 3] > 128; m = body_mask(b, "east", faces); Y, X = np.mgrid[0:S, 0:S].astype(float); rows = np.flatnonzero(a[:, 230:].any(1)); r0, r1 = rows[0], rows[-1]
    last = lambda q: np.where(q.any(1), S - 1 - np.argmax(q[:, ::-1], 1), 0).astype(float); edge_, need = last(a), last(m) + 9; need[:r0 + 12] = 0; need = np.maximum.accumulate(need); short = N.gaussian_filter1d(edge_, 9, mode="nearest")
    more = np.clip(need - short, 0, None); more[r1 - 40:] = more[r1 - 40]; more = N.gaussian_filter1d(N.maximum_filter1d(more, 15), 10, mode="nearest"); front = int(np.flatnonzero(a[r0:r0 + 90].any(0))[-1]); clasp = int(np.argmax(a[:, front - 10]))
    t = np.clip((np.arange(S) - clasp - 14) / 40, 0, 1); more = (more * t * t * (3 - 2 * t))[:, None]; far = np.maximum(N.gaussian_filter1d(np.maximum(short, short[r1 - 40]), 9), 250)[:, None] - 30      # the last 30 points, with the clasp and the hem of the edge, keep their size
    return remap(im, Y, np.where(X < 190, X, np.where(X < far + more, 190 + (X - 190) * (far - 190) / (far + more - 190), np.minimum(X - more, S - 1))))


def rounded(im, b, faces=False):
    """From the side: the front edge fell from the chest to the ground dead straight, as if the picture was cut off there (the film of Dec 30 2026). It goes out over the chest
    or the belly in a bow, comes in again below them as far as the body lets it, and turns away into shade."""
    a = np.asarray(im)[..., 3] > 128; m = body_mask(b, "east", faces); Y, X = np.mgrid[0:S, 0:S].astype(float); rows = np.flatnonzero(a[:, 230:].any(1)); r0, r1 = rows[0], rows[-1]; y = np.arange(S)
    last = lambda q: np.where(q.any(1), S - 1 - np.argmax(q[:, ::-1], 1), 0).astype(float); far = last(a); far[r1 + 1:] = far[r1]; far = N.gaussian_filter1d(far, 6, mode="nearest"); need = last(m); need[:r0 + 60] = 0; clasp = int(np.argmax(a[:, int(np.flatnonzero(a[r0:r0 + 90].any(0))[-1]) - 10]))
    wide = max(r0 + 70, min(int(np.argmax(need)), r1 - 110)); t = np.clip((y - wide) / (r1 - wide), 0, 1); bow = np.clip((y - r0 - 20) / (wide - r0 - 20), 0, 1)
    to = far - 40 * t ** 1.5 - 9 * np.sin(np.pi * (1 - bow)) * (y > r0 + 20) * (y < wide); to = np.minimum(np.maximum(to, need + 4), far); to = far - (far - N.gaussian_filter1d(to, 9, mode="nearest")) * np.clip((y - clasp - 28) / 34, 0, 1)      # the shoulder and the clasp stay
    out = np.asarray(remap(im, Y, np.where(X < 200, X, np.minimum(200 + (X - 200) * ((far - 200) / np.maximum(to - 200, 1))[:, None], S - 1)))).copy()
    shade = 1 - .38 * np.clip(1 - (to[:, None] - X) / 26, 0, 1) ** 1.6 * np.clip((Y - r0 - 40) / 50, 0, 1); out[..., :3] = (out[..., :3] * shade[..., None]).astype(np.uint8); return Image.fromarray(out, "RGBA")


def closed_front(im, b, faces=False):
    """From the side: the front edge of an open robe was notched and lay behind the belly. Its ragged strip is taken off, and the cloth goes on to a straight front before the belly."""
    a = np.asarray(im)[..., 3] > 128; m = body_mask(b, "east", faces); Y, X = np.mgrid[0:S, 0:S].astype(float); rows = np.flatnonzero(a[:, 230:].any(1)); r0, r1 = rows[0], rows[-1]
    last = lambda q: np.where(q.any(1), S - 1 - np.argmax(q[:, ::-1], 1), 0).astype(float); have = last(a); have[r1 - 8:] = have[r1 - 8]; need = last(m) + 9; need[:r0 + 30] = 0; to = np.maximum.accumulate(np.maximum(need, have)); to[:r0 + 30] = have[:r0 + 30]
    to = N.gaussian_filter1d(to, 8, mode="nearest")[:, None]; inner = have.copy(); q = slice(r0 + 14, r1); inner[q] = N.gaussian_filter1d(N.minimum_filter1d(have[q], 91, mode="nearest"), 14, mode="nearest"); inner[r1:] = inner[r1 - 1]; inner = (inner - 14)[:, None]
    first = N.gaussian_filter1d(np.argmax(a, 1).astype(float), 8)[:, None]; hold = first + .3 * (inner - first); t = np.clip((Y - r0 - 6) / 40, 0, 1); out = np.where(X < hold, X, np.where(X <= to, hold + (X - hold) * (inner - hold) / np.maximum(to - hold, 1), S - 1))
    p = np.asarray(edge(remap(im, Y, X * (1 - t) + out * t))).copy(); on = N.binary_fill_holes(p[..., 3] > 128); d = N.distance_transform_edt(on); before = X > (hold + to) / 2; p[..., :3] = (p[..., :3] * np.where(before & (d < 6), .72 + .28 * np.clip(d / 6, 0, 1), 1)[..., None]).astype(np.uint8)
    return Image.fromarray(p, "RGBA")


def bare_front(cloth, b, faces=False):
    """From the side: so many points of the trunk (512 x 512) stand out before the front edge of a cloth and are not behind the head."""
    on = np.asarray(cloth)[..., 3] > 128; m = body_mask(b, "east", faces); rows = np.flatnonzero(on[:, 230:].any(1)); q = slice(rows[0] + 30, rows[-1] - 4); front = np.where(on.any(1), S - 1 - np.argmax(on[:, ::-1], 1), 0)[:, None]
    return int((m & (np.arange(S)[None] > front) & (np.arange(S)[:, None] > under_the_jaw(b)[0] + 8))[q].sum())


def eltex_robe():
    """The long robe of the psychics lay open to the hip from the side, with a notched edge, though from the front it closes at the throat."""
    for root, faces in (("RM_PaintedClothes/", False), ("RM_PaintedClothes/OnPaintedBodies/", True)):
        for b in ("Male", "Female", "Thin", "Fat", "Hulk"):
            path = f"{root}Things/Pawn/Humanlike/Apparel/EltexRobe/EltexRobe_{b}_east"; f = folder(GAME) / "Textures" / f"{path}.png"
            if f.exists() and bare_front(im := get(GAME, path), b, faces) > 200: yield GAME, path, closed_front(im, b, faces)


def lying(im):
    """What nobody wears lies there as the front of what is worn."""
    im = im.crop(im.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox()); k = 216 / max(im.size); im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    o = Image.new("RGBA", (256, 256)); o.alpha_composite(im, ((256 - im.width) // 2, (256 - im.height) // 2)); return o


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


def collar_tip():
    """From the side the far tip of the open collar of the button shirt stood out before the throat like a small spike, also from under every coat (the film of Dec 30 2026)."""
    for root in ("RM_PaintedClothes/", "RM_PaintedClothes/OnPaintedBodies/"):
        for b in ("Male", "Female", "Thin", "Fat", "Hulk"):
            path = f"{root}Things/Pawn/Humanlike/Apparel/ShirtButton/ShirtButton_{b}_east"
            if not there(GAME, path): continue
            a = np.asarray(get(GAME, path)).copy(); beyond = tip(a[..., 3] > 60) & ~N.binary_dilation(body_mask(b, "east", "OnPainted" in root), iterations=5)
            if beyond.sum() < 20: continue                                          # done before
            a[beyond] = 0; yield GAME, path, Image.fromarray(a, "RGBA")


NECK = dict(Male=222, Female=220, Thin=220, Fat=208, Hulk=212)                 # the height of the neckline from the side: just behind the chin of a man (235) and of a Gamorrean


def soft(t): t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)


def closed_neck(im, b, faces=False):
    """The plain shirt from the side with its neckline under the chin. From behind the opening forward the cloth goes up, all of it less the farther below; the front edge goes
    over the chest in the line of the body. -> None when it closes there already."""
    a = np.asarray(im)[..., 3] > 128; m = body_mask(b, "east", faces); Y, X = np.mgrid[0:S, 0:S].astype(float); k = np.arange(S); to = 212 if faces and b == "Thin" else NECK[b]      # her neck is longer
    if (m & ~a)[236:330, 256:].sum() < 100: return None                        # so much of the chest is bare below the chin
    top = np.where(a.any(0), np.argmax(a, 0), S - 1).astype(float); front = int(np.flatnonzero(a.any(0))[-1]); nape = int(top.min())
    open_ = np.flatnonzero((np.diff(top, prepend=top[0]) > 25) & (k > 250) & (top < 300))        # here the edge falls from the nape into the opening
    if not len(open_): return None
    x0 = int(open_[0]); neck = top.copy(); neck[:x0] = neck[x0]; neck[front - 4:] = np.median(neck[front - 10:front - 3]); neck = N.gaussian_filter1d(N.maximum_filter1d(neck, 9), 3); low = int(neck[front - 8])
    by = np.clip(neck - to, 0, None) * soft((k - x0 + 48) / 36); rows = np.maximum.accumulate(Y + by * soft((Y - nape - 8) / 45) * np.clip(1 - (Y - to) / 130, 0, 1), 0); out = remap(im, rows, X)
    last = lambda q: np.where(q.any(1), S - 1 - np.argmax(q[:, ::-1], 1), 0).astype(float); cloth = last(a); cloth[:low + 3] = cloth[low + 3]; have = np.interp(rows[:, front - 6], k, cloth); need = last(m) + 2
    t = soft((k - low) / 130); more = np.maximum(need * (1 - t) + last(a) * t, need) - have; more[low + 130:] = 0; more[:to + 4] = more[to + 4]      # what came up from the waist is too narrow for the chest
    more = (N.gaussian_filter1d(np.where(more > 0, N.maximum_filter1d(more, 5), more), 7) * soft((k - to + 26) / 26))[:, None]; have = have[:, None]; hold = x0 - 36.; wide = np.maximum(have - hold, 10)
    p = np.asarray(remap(out, Y, np.where(X < hold, X, np.where(X < have + more, hold + (X - hold) * wide / (wide + more), X - more)))).astype(float).copy()
    near = N.gaussian_filter((N.distance_transform_edt(~m) <= 3 + 30 * np.clip((Y - neck) / 70, 0, 1)).astype(float), 1.2); new = np.clip((neck + 70 - Y) / 10, 0, 1) * np.clip((k - x0 + 20) / 20, 0, 1) * (Y > to - 22)
    p[..., 3] *= 1 - new * (1 - np.clip(near * 2 - .5, 0, 1)); on = p[..., 3] > 100                                              # a corner that stands off the body, and threads
    p[~N.binary_dilation(N.binary_opening(on, np.ones((5, 5))), iterations=2) & (Y < neck + 50) & (X > x0 - 20) & (Y > to - 40)] = 0; return edge(Image.fromarray(p.clip(0, 255).astype(np.uint8), "RGBA"))


def collar_front():
    """From the side the plain shirt was open in front down to the chest: a scrap of a woman's neck showed under the chin bar of a helmet, before a fat man it ended in a square corner with
    bare skin on it, and before a Gamorrean it stood off the throat or let out a wedge of neck (the films of Dec 30 and 31 2026). It closes under the chin, for every head alike. The painted
    Hulk has a neck, and his shirt lies round it."""
    for root, bodies in (("RM_PaintedClothes/", NECK), ("RM_PaintedClothes/OnPaintedBodies/", ("Female", "Thin"))):
        for b in bodies:
            path = f"{root}Things/Pawn/Humanlike/Apparel/ShirtBasic/ShirtBasic_{b}_east"
            if there(GAME, path) and (im := closed_neck(get(GAME, path), b, "OnPainted" in root)): yield GAME, path, im


def tip(on):
    """What stands out before the front line of a shirt, from the end of its neckline to its second button, narrower than 40 rows."""
    front = np.where(on.any(1), S - 1 - np.argmax(on[:, ::-1], 1), 0).astype(float); rows = np.flatnonzero(on.any(1)); neck = rows[0] + int(np.argmax(front[rows[0]:rows[0] + 90] > front[rows[0]:rows[0] + 90].max() - 24))
    line = front.copy(); q = slice(neck, rows[-1] + 1); line[q] = N.gaussian_filter1d(N.maximum_filter1d(N.minimum_filter1d(front[q], 41, mode="nearest"), 41, mode="nearest"), 3, mode="nearest"); y = np.arange(S)[:, None]
    return on & (np.arange(S)[None] > line[:, None] + 2) & (y >= neck) & (y < neck + 90)


def under_chin():
    """The neck of the gaunt body lies in the shade of the jaw above it. It was as bright as the chest, and under a head painted with its own shade it looked like another skin."""
    for v in ("south", "east"):
        a = np.asarray(get("StarWarsRaces", f"{GAUNT}_{v}")).astype(np.float32).copy(); neck = a[238:253][a[238:253, :, 3] > 250][:, 0].mean()
        if neck < 200: continue                                                                    # done before
        a[..., :3] *= (1 - (1 - 182 / neck) * np.clip((295 - np.arange(S)) / 42, 0, 1))[:, None, None]
        yield "StarWarsRaces", f"{GAUNT}_{v}", Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")


def pack():
    """From the front the pack shows its own tanks at both sides of the wearer, in his shade, and is no wider than the back view."""
    p = "SWApparel/Accessories/backpacks/backpack_scorch"; a = np.asarray(get("Armoury", f"{p}_north").transpose(Image.FLIP_LEFT_RIGHT)).astype(np.float32).copy()
    a[..., :3] *= .62; im = Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA"); y, x = np.mgrid[0:S, 0:S].astype(float)
    top = 256 - 60; yield "Armoury", f"{p}_south", edge(remap(im, np.clip(256 + (y - 256 - 34) / .74, 0, S - 1), np.clip(256 + (x - 256) / .86, 0, S - 1)))


def ground():
    """The wraps and the cape had the old outlined drawing when nobody wears them."""
    for p in ("DesertWraps/Spiral/Wraps", "DesertWraps/Banded/Wraps", "DesertWraps/Draped/Wraps", "DesertWraps/Segmented/Wraps", "CharacterOutfits/Immortalus_SithLords/Capes/Malak/apparel"):
        yield "Armoury", f"SWApparel/{p}", lying(get("Armoury", f"SWApparel/{p}_Male_{'north' if 'Malak' in p else 'south'}"))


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


ALL = (hats, cloaks, eltex_robe, straps, gaunt, collar_tip, collar_front, under_chin, pack, ground, armholes, belly, snug, weapons)


def pictures(only=()):
    armhole_repairs = {}
    if not set(only) <= {r.__name__ for r in ALL}: raise SystemExit("the repairs: " + " ".join(r.__name__ for r in ALL))
    for repair in ALL if not only else [r for r in ALL if r.__name__ in only]:
        if repair is armholes:
            for mod, path, im in repair():
                armhole_repairs[path] = im
                yield mod, path, im
        elif repair is snug:
            yield from snug(None if only else armhole_repairs)
        else:
            yield from repair()


def main(out, *only):
    if out != "--install":
        for mod, path, im in pictures(only): o = Path(out) / mod / "Textures" / f"{path}.png"; o.parent.mkdir(parents=True, exist_ok=True); im.save(o, optimize=True)
        return
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "art"))
    from artwrite import TextureWriter
    tw = TextureWriter(__file__); done = list(pictures(only))                    # all are made before the first is written: some are read again
    for mod, path, im in done: b = io.BytesIO(); im.save(b, "PNG", optimize=True); tw.put(b.getvalue(), folder(mod) / "Textures" / f"{path}.png")
    tw.report()


if __name__ == "__main__": main(*sys.argv[1:])
