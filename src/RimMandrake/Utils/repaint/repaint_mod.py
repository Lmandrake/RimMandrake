#!/usr/bin/env python3
"""repaint_mod.py: the passed paintings of the game's own pictures, made into the mod src/RimMandrake/Repaint.

    repaint_mod.py build      write the mod's Textures folders from <work>/passed; prints what went in, what stayed out and why, and the sizes
    repaint_mod.py check      the faults of the pictures that stand in the mod (no work folder needed); exit 1 on a fault

A picture goes in at the game's own texture path, so the game takes it in place of its own. Pictures of an expansion stand in a folder that the game
opens only with that expansion (LoadFolders.xml). `build` leaves out, and names in infrastructure/state/evidence/2026-12-31-repaint-mod/left_out.txt:
what the sheet judge dropped, what LEAVE_OUT below names, what shows a named character of a film or a game, doors (his decision is open), what another
mod of ours ships at the same path, and a thing of which not every picture has passed.

A painting is stored at the size of the house rule (128 pixels a cell, a power of two, 256 to 1024; a sign 128). Clear points take the colour of the
nearest painted point: a clear point that is black makes a dark ragged rim when the game shows the picture small.
Page: design/specs/2026-12-30-vanilla-repaint/boundary.md. Needs scipy and imagequant: ~/.venvs/rwgfx/bin/python3.
"""
from __future__ import annotations

import argparse
import functools
import json
import math
import re
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
MOD = ROOT / "src/RimMandrake/Repaint"
DROPPED = ROOT / "infrastructure/state/evidence/2026-12-30-codex-art-night/dropped_by_the_sheet_judge.txt"
OUT = ROOT / "infrastructure/state/evidence/2026-12-31-repaint-mod/left_out.txt"
PACKS = {"core": "", "royalty": "Royalty", "ideology": "Ideology", "biotech": "Biotech", "anomaly": "Anomaly", "odyssey": "Odyssey"}
DOORS = re.compile(r"(?<!open)door\w*(_|$)", re.I)      # the open lid of a casket is no door
LEAVE_OUT = {                       # {the family's path in lower case: why}: a fault that was seen in the running game
    "things/building/vacbarrier/vacbarrier_barrier": "in the game the see-through energy field became a solid grey plate",
    **{"things/filth/" + n: "a thin see-through stain became a solid thing that lies on the floor: " + how for n, how in (
        ("grainy", "dirt read as a heap of gravel"), ("corpsebile", "bile read as a lump of sponge"), ("blastmark", "the scorch had a pale torn rim"), ("machinebits", "bits of metal read as brown stones"))},
}
PUT_RIGHT = {                       # {a picture's path in lower case: the box of its painted part, as parts of the canvas}: it stood out of its place in the running game
    **{"things/building/ancient/shop/smallshelf/smallshelf%s_east" % c: (0, 0, .617, 1) for c in "abc"},      # a stray line in the game's picture had misled the cut
    **{"things/building/production/tablebutcher_" + d: (.071, .167, .929, .927) for d in ("north", "south")},
}
ALSO = {                            # {a picture's path in lower case: [(the end of a side that the game has too, the box or None, how much of the painted part from its top)]}
    # The census of the game's pictures has no south side of these five; the running game has one, and would show it beside our other sides.
    "things/building/misc/mechbanddish": [("_south", None, 1)],                                 # the game's own south side is this very picture
    "things/building/misc/psychofluidpump/psychofluidpump_north": [("_south", None, 1)],        # the same shape from both sides
    "things/pawn/humanlike/hairs/spikes_north": [("_south", None, 1)],                          # one spike, the same from both sides
    **{"things/building/buildingstyles/%s/walltorch/walltorch%s_north" % (s, s): [("_south", (.391, 0, .609, .156), .45)] for s in ("spikecore", "totemic")},    # the end of the log above the wall
}
TINTED = {"things/building/childcare/blackboard/blackboard_north"}      # the running game has a tint mask for it that the census lacks; the game drops a mask of another size than the picture, so ours comes with it
TINTED_BY_GAME = re.compile(r"ideogram/icon|building/statuebase|uniqueweapons/|pawn/insect/(larva|locust)/")       # the game gives these a colour, and the census of the pictures does not say so
COLOUR = {                          # {a family's path in lower case: why}: it keeps its own colour in the game, the painter lost it, and a player knows the thing by it
    **{"things/item/fish/" + n: "the fish of one shape are told apart by their colour" for n in ("flounder", "tilapia", "tuna", "bluefish", "bass")},
    "things/item/resource/medicine/medicineindustrial": "medicine is the blue box, herbal medicine the green one",
    "things/item/resource/plasteel": "plasteel is the blue-green metal; it read as stone",
    "things/item/resource/synthread": "synthread is the light blue cloth; it read as grey cloth",
    "things/building/graybox/graybox": "a gray box was brown",
    "things/filth/flooretchings": "scratches in the floor read as dried blood",
    "things/building/ancient/house/bustedtv": "a dark dead television read as a block of olive stone",
    "things/item/resource/jade": "jade is green; it read as stone",
    "things/item/resource/shell/shell_emp": "the shells are told apart by their colour; the EMP shell is the blue one",
    "things/building/voidmetalmass/medium": "the same black metal as its large and small ones; it was brown",
    "things/building/voidmetalmass/small": "the same black metal as its large and medium ones; it was brown",
    "things/building/twistedarchotechsupport/twistedarchotechsupport_small": "the same dark metal as its large one; it was brown",
    "things/building/cubesculptures/cubesculpture_scrap": "a cube of grey scrap; brown, it was the cube of dirt",
    "things/building/graystatue": "the gray statue was the colour of bone",
    "things/building/misc/loudspeaker/loudspeaker": "a black box became a white one",
    "things/building/fleshmass/fleshbulb": "a bulb that gives light was dull",
    "terrain/surfaces/substructure/substructure": "its frame is the game's own blue-grey; the plates were greenish",
    "things/plant/tinctoria": "a green plant looked dried up",
    "things/plant/cottonplant": "a green plant looked dried up",
    "things/plant/psychoidplant": "a green plant looked dried up",
}
NEAR = .88                          # how bright a painting of a material becomes, as a part of the game's own brightness: the painter's shadows need some room
THICKER = {                         # {a picture's path in lower case: (a box of the canvas, how far the painted part grows in it, as a part of the canvas)}: a line too thin to be seen in play
    **{"things/item/equipment/weaponranged/uniqueweapons/greatbow/uniquegreatbow" + c: ((.33, .09, .43, .92), .014) for c in "abcde"},      # the string of the bow
}
ALL_RED = "a mask that is red at every point: the whole thing takes the colour of its material"
ALL_CLEAR = "all clear"            # for the picture that the game draws under a thing as its black line (line_of)
WRITER = "script:src/RimMandrake/Utils/repaint/repaint_mod.py"
MOST_BYTES = 50_000_000             # GitHub refuses a large file; the rule of this repository
sys.path.insert(0, str(HERE))


def rel_of(file: str) -> str:
    return re.sub(r"^.*?/textures/", "", file, flags=re.I)


def pack_of(file: str) -> str | None:
    m = re.search(r"/ludeon\.rimworld\.(\w+)/", file)
    return m.group(1) if m else None


@functools.lru_cache(None)
def lines_in(folder: str) -> dict[str, str]:
    return {p.stem[:-len("_Outline")].lower(): str(p) for p in Path(folder).rglob("*_Outline.png")}


def line_of(file: str) -> str | None:
    """The black silhouette that the game draws under this picture as its outline (void metal, a flesh base). It has the shape of the game's picture, not of the painting, and
    the painted look has no line."""
    p = Path(file)
    return next((at[p.stem.lower()] for up_ in (p.parent, p.parent.parent) for at in [lines_in(str(up_))] if p.stem.lower() in at), None)


def other_looks(file: str) -> list[str]:
    """The game's pictures of the other looks of this creature (Chimera_A_south: B, C and D). The game gives each animal of a pack one of them at random."""
    p = Path(file)
    m = re.match(r"(.+)_[A-Z](_(?:north|east|south|west))$", p.stem)
    if "things/pawn/" not in rel_of(file).lower() or not m:
        return []
    return [str(q) for q in sorted(p.parent.glob(m[1] + "_[A-Z]" + m[2] + ".png")) if q != p]


def asked(texts) -> dict[str, str]:
    """{a path in lower case: the path with the letters of the game's own def}."""
    return {m.lower(): m for t in texts for m in re.findall(r">\s*([\w ]+(?:/[\w ]+)+?)\s*</", t)}


def asked_by_the_game() -> dict[str, str]:
    sys.path.insert(0, str(HERE.parent))
    import game_paths
    return asked(p.read_text(encoding="utf-8", errors="replace") for p in sorted(Path(game_paths.game_data()).glob("*/Defs/**/*.xml")))


def spelled(rel: str, want: dict[str, str]) -> str:
    """`rel` with the letters that the game's def asks for. The game finds its own picture by any letters, but a mod's picture only by the exact ones."""
    side = re.search(r"(_(?:north|east|south|west)m?)?\.png$", rel)[0]
    return want.get(rel[:-len(side)].lower(), rel[:-len(side)]) + side


def ours() -> set[str]:
    """The texture paths, without their ending, that our other mods ship."""
    got = subprocess.run(["git", "-C", str(ROOT), "ls-files", ":/src/*/Textures/*"], capture_output=True, text=True, check=True, timeout=600).stdout.splitlines()
    return {rel_of("/" + p).rsplit(".", 1)[0].lower() for p in got if not p.startswith("src/RimMandrake/Repaint/")}


def dropped_ids(text: str) -> set[str]:
    return {ln.split("|")[0].strip() for ln in text.splitlines() if "|" in ln}


def why_out(f: dict, have: set[str], taken: set[str], dropped: set[str]) -> str | None:
    """Why no picture of this family goes in; None: it goes in."""
    if any(pack_of(p["file"]) is None for p in f["pics"]):
        return "it is a picture of another mod, not of the game (droids and people of films and games among them)"
    fid = re.sub(r"[^a-z0-9]+", "_", f["path"].replace("things/", "", 1))
    if fid in dropped:
        return "the judge of the contact sheet called it broken"
    if f["path"] in LEAVE_OUT:
        return LEAVE_OUT[f["path"]]
    if DOORS.search(f["path"].rsplit("/", 1)[-1]):
        return "a door: his decision on doors is open"
    if any(rel_of(p["file"])[:-4].lower() in taken for p in f["pics"]):
        return "another mod of ours ships a picture at this path"
    gone = [p["key"].rsplit("/", 1)[-1] for p in f["pics"] if rel_of(p["file"]).lower() not in have]
    if gone:
        return "not every picture of it has passed: %s" % ", ".join(gone)
    looks = [Path(o).stem.lower() for p in f["pics"] for o in other_looks(p["file"]) if rel_of(o).lower() not in have]
    if looks:
        return "a pack would be half painted: other looks of it have not passed: %s" % ", ".join(looks)
    return None


def up(n: float) -> int:
    return 2 ** math.ceil(math.log2(max(n, 1)) - 1e-9)


def size_for(cells: tuple[float, float], sign: bool, old: tuple[int, int], new: tuple[int, int]) -> tuple[int, int]:
    """The stored size. Each edge a power of two, else the game cuts the small copies and the thing flickers when it is seen from afar. The game stretches a
    picture over its place, so another shape than the thing's changes nothing; a sign is drawn by its own shape and keeps it."""
    if sign:
        k = min(up(max(old)) if max(old) > 128 else 128, 256) / max(old)
        return max(4, round(old[0] * k / 4) * 4), max(4, round(old[1] * k / 4) * 4)
    long_ = min(1024, max(256, up(max(cells) * 128)))
    long_ = max(min(long_, up(max(new))), min(1024, up(max(old))))       # no finer than the painting is, no coarser than the game's own
    short = up(long_ * min(new) / max(new) * .99)
    return (long_, short) if new[0] >= new[1] else (short, long_)


def takes_colour(f: dict) -> bool:
    """Whether this family must come out in the colour of the game's own picture: the game multiplies the picture with a colour (a material, a hair colour, a faction), so
    a dark or brown painting gives a wrong material; or COLOUR names it; or it is a mechanoid: the new ones are white and the old ones, the enemy's, green, and the painter made
    both brown."""
    import vanilla_repaint as V
    return bool(V.tint(f)) or bool(TINTED_BY_GAME.search(f["path"])) or f["path"] in COLOUR or f["cat"] == "Machine"


def material(a, where):
    """How much of each point is the material: 1 or 0 by its clearness, and what the tint mask says (red the first colour, green the second)."""
    import numpy as np
    solid = (a[..., 3] > 200).astype(np.float32)
    return solid if where is None else solid * np.asarray(where.convert("RGB")).astype(np.float32)[..., :2].max(-1) / 255


def own_colour(file: str, mask: str | None) -> tuple[float, float, float] | None:
    """The mean colour of the game's own picture where the material is, without its black line; None: too little of it to say."""
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(file).convert("RGBA")).astype(np.float32)
    w = material(a, Image.open(mask).resize(a.shape[1::-1]) if mask else None) * (a[..., :3].max(-1) > 38)
    return tuple(float(v) for v in (a[..., :3] * w[..., None]).sum((0, 1)) / w.sum()) if w.sum() > .01 * w.size else None


def recolour(im, like: tuple[float, float, float], where=None):
    """The painting with its material as bright and as plain as `like`. Each colour is bent (a power curve), so black stays black, white stays white and the grain stays."""
    import numpy as np
    from PIL import Image
    a = np.asarray(im.convert("RGBA")).astype(np.float32)
    w = material(a, where)
    if w.sum() < .001 * w.size:
        return im
    out = a.copy()
    for c in range(3):
        v, want = a[..., c].clip(1, 255) / 255, min(NEAR * like[c], 250) / 255
        lo, hi = -2.5, 2.5                       # the power, as 2 ** x
        for _ in range(14):
            mid = (lo + hi) / 2
            if float(((v ** 2 ** mid) * w).sum() / w.sum()) > want:
                lo = mid
            else:
                hi = mid
        out[..., c] = 255 * v ** 2 ** ((lo + hi) / 2)
    keep = 1.0 if where is None else np.asarray(where.convert("RGB")).astype(np.float32)[..., :2].max(-1)[..., None] / 255       # the soft edge of the thing takes the colour too
    a[..., :3] = a[..., :3] * (1 - keep) + out[..., :3] * keep
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")


def thicker(im, box: tuple[float, float, float, float], by: float):
    """The painted part inside the box of the canvas grows by that part of the canvas, in the colour of its nearest point."""
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    a = np.asarray(im.convert("RGBA")).copy()
    x0, y0, x1, y1 = (round(v * n) for v, n in zip(box, im.size * 2))
    part = a[y0:y1, x0:x1]
    far, (iy, ix) = ndimage.distance_transform_edt(part[..., 3] <= 110, return_indices=True)
    grown = (far <= by * im.width) & (part[..., 3] <= 200)
    part[grown] = part[iy, ix][grown]
    part[grown, 3] = 255
    return Image.fromarray(a, "RGBA")


def few_colours(im):
    """The picture in 256 colours of its own: half the size on disk, 1 to 2 of 255 away from the full one, which is less than the game's own packing changes.
    The clear points near the edge keep their colours in 16 of the 256: the packing program alone would make each clear point black."""
    import imagequant
    import numpy as np
    from PIL import Image
    a = np.asarray(im.convert("RGBA"))
    clear = a[..., 3] == 0
    if not clear.any():
        return imagequant.quantize_pil_image(im.convert("RGBA"), dithering_level=.6, max_colors=256)
    q = imagequant.quantize_pil_image(im, dithering_level=.6, max_colors=240)
    idx, pal, al = np.asarray(q).copy(), np.zeros((256, 3), np.uint8), np.full(256, 0, np.uint8)
    n = int(idx.max()) + 1
    rgba = np.asarray(q.convert("RGBA"))
    first = np.unique(idx, return_index=True)
    for i, at in zip(*first):
        pal[i], al[i] = rgba.reshape(-1, 4)[at][:3], rgba.reshape(-1, 4)[at][3]
    rim, of = np.unique(a[clear][:, :3], axis=0, return_inverse=True)
    if len(rim) > 16:
        few = Image.fromarray(a[clear][:, :3][None].copy(), "RGB").quantize(16, kmeans=2)
        rim, of = np.asarray(few.getpalette()[:48], np.uint8).reshape(-1, 3), np.asarray(few).ravel()
    pal[n:n + len(rim)] = rim
    idx[clear] = n + of.ravel()
    out = Image.fromarray(idx.astype(np.uint8), "P")
    out.putpalette(pal.ravel().tolist())
    out.info["transparency"] = bytes(al.tolist())
    return out


def store(src: str, dst: str, size: tuple[int, int], solid: bool, mask: bool, box: tuple[float, float, float, float] | None = None, top: float = 1,
          like: tuple[float, float, float] | None = None, where: str | None = None, thick: tuple | None = None) -> int:
    """`src` at the stored size into `dst`; with `box`, its painted part, or the `top` of it, is stretched to that box of the canvas; with `like`, its material (where the
    mask `where` says, or all of it) takes that mean colour; with `thick`, a line of it grows (THICKER)."""
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    im = Image.new("RGB", size, (255, 0, 0)) if src == ALL_RED else Image.new("RGBA", size, (0, 0, 0, 0)) if src == ALL_CLEAR else Image.open(src)
    if box:
        im = im.convert("RGBA")
        x0, y0, x1, y1 = (round(v * n) for v, n in zip(box, im.size * 2))
        a, b, c, d = im.getchannel("A").point(lambda v: 255 * (v > 110)).getbbox()
        part = im.crop((a, b, c, b + round((d - b) * top))).resize((x1 - x0, y1 - y0), Image.LANCZOS)
        im = Image.new("RGBA", im.size, (0, 0, 0, 0))
        im.paste(part, (x0, y0))
    if thick:
        im = thicker(im, *thick)
    if like:
        im = recolour(im, like, Image.open(where).convert("RGB").resize(im.size, Image.BILINEAR) if where else None)
    if mask or solid:
        im = im.convert("RGB").resize(size, Image.LANCZOS if not mask else Image.BOX if size[0] <= im.width else Image.BILINEAR)
    else:
        im = im.convert("RGBA").resize(size, Image.LANCZOS)
        a = np.asarray(im).copy()
        a[a[..., 3] < 6, 3] = 0
        seen = a[..., 3] > 100
        if seen.any() and not seen.all():
            far, (iy, ix) = ndimage.distance_transform_edt(~seen, return_indices=True)
            clear = a[..., 3] == 0          # a half-clear point is seen in play: it keeps its own colour
            near = clear & (far <= 12)
            a[..., :3][near] = a[iy, ix][..., :3][near]
            a[..., :3][clear & (far > 12)] = a[..., :3][seen].mean(0)
        im = Image.fromarray(a, "RGBA")
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    few_colours(im).save(dst, optimize=True)
    return Path(dst).stat().st_size


def looks_same(old: Path, new: Path) -> bool:
    """Whether nobody can tell the new picture from the one that stands there: no patch of 8 x 8 points differs by more than 9 of 255 in what is seen (another packing
    of the same picture: 3 in the middle, 7 at 99 of 100 pictures; a mechanoid that takes another colour: 32). A new way to pack or to clean the
    clear points changes the bytes of every picture, and 200 MB more would stay in every clone for good."""
    import numpy as np
    from PIL import Image
    if not old.is_file():
        return False
    a, b = (np.asarray(Image.open(p).convert("RGBA")).astype(np.float32) for p in (old, new))
    if a.shape != b.shape:
        return False
    a, b = (np.dstack([x[..., :3] * x[..., 3:] / 255, x[..., 3]]) for x in (a, b))
    d, h, w = a - b, a.shape[0] // 8 * 8, a.shape[1] // 8 * 8
    return float(abs(d[:h, :w].reshape(h // 8, 8, w // 8, 8, 4).mean((1, 3))).max(initial=0)) <= 9


def put_in(mod: Path, made: dict[Path, Path]) -> dict:
    """The made pictures into the mod through the art ledger, the only door into a Textures folder: a picture that is no longer wanted leaves by it too."""
    sys.path.insert(0, str(HERE.parent / "art"))
    import artledger
    done = Counter()
    for p in sorted(mod.rglob("Textures/**/*.png")):
        if p not in made:
            done[artledger.retire(p, reason=WRITER)["status"]] += 1
    with ProcessPoolExecutor() as pool:
        same = {dst for dst, yes in zip(made, pool.map(looks_same, made.keys(), made.values(), chunksize=32)) if yes}
    done["looks the same, left"] = len(same)
    for dst, src in sorted((d, s) for d, s in made.items() if d not in same):
        done[artledger.install_bytes(dst, src.read_bytes(), reason=WRITER)["status"]] += 1
    return dict(done)


def their_mask(p: dict) -> str:
    return p["mask"]


def mask_from(f: dict, p: dict, have: dict[str, Path]) -> tuple[str, bool]:
    """The mask of this picture, and whether it is solid. The shader CutoutComplexBlend lays the red of the obelisks on by the CLEARNESS of the mask: a solid mask makes the
    whole obelisk red, so the game's own mask goes in with its clear parts. Every other shader reads the colours of the mask only."""
    return (their_mask(p), False) if f["shader"] == "CutoutComplexBlend" else (str(have[rel_of(p["mask"]).lower()]), True)


def build(mod: Path = MOD, out: Path = OUT) -> dict:
    from PIL import Image
    import vanilla_repaint as V
    work = V.WORK / "passed"
    have = {str(p.relative_to(work)).lower(): p for p in work.rglob("*.png")}
    if not have:
        raise SystemExit("no passed pictures in %s" % work)
    taken, dropped = ours(), dropped_ids(DROPPED.read_text())
    jobs, left, seen = {}, [], set()
    for f in V.read_census():
        got = [p for p in f["pics"] if rel_of(p["file"]).lower() in have]
        if not got or f["path"] in seen:
            continue
        seen.add(f["path"])
        why = why_out(f, set(have), taken, dropped)
        if why:
            left.append((f["path"], f["label"] or f["names"][0], len(got), why))
            continue
        coloured = takes_colour(f)
        for p in f["pics"]:
            rel = rel_of(p["file"])
            src = have[rel.lower()]
            masked = coloured and p["mask"] and f["path"] not in COLOUR
            like = own_colour(p["file"], p["mask"] if masked else None) if coloured else None
            where = str(have[rel_of(p["mask"]).lower()]) if masked else None
            thick = THICKER.get(rel[:-4].lower())
            with Image.open(src) as a, Image.open(p["file"]) as b:
                size = size_for(V.cells(p, f), f["cat"] == "Icon", b.size, a.size)
            folder = mod / PACKS[pack_of(p["file"])] / "Textures"
            jobs[str(folder / rel)] = (str(src), str(folder / rel), size, f["cat"] == "ground", False, PUT_RIGHT.get(rel[:-4].lower()), 1, like, where, thick)
            line = line_of(p["file"])
            if line:
                jobs[str(folder / rel_of(line))] = (ALL_CLEAR, str(folder / rel_of(line)), (128, 128), False, False, None, 1, None, None, None)
            for end, box, top in ALSO.get(rel[:-4].lower(), ()):
                other = str(folder / (re.sub(r"_(north|east|west)$", "", rel[:-4]) + end + ".png"))
                jobs[other] = (str(src), other, size, False, False, box, top, like, where, None)
            if rel[:-4].lower() in TINTED:
                other = str(folder / (rel[:-4] + "m.png"))
                jobs[other] = (ALL_RED, other, size, False, True, None, 1, None, None, None)
            if p["mask"]:          # the game takes a mask only at the size of its picture
                m = rel_of(p["mask"])
                from_, solid = mask_from(f, p, have)
                jobs[str(folder / m)] = (from_, str(folder / m), size, False, solid, None, 1, None, None, None)
    want = asked_by_the_game()
    if not want:
        raise SystemExit("no def of the game could be read, so the letters of the paths cannot be checked")
    jobs = {(to := j[1][:at] + spelled(j[1][at:], want)): (j[0], to, *j[2:]) for j in jobs.values() for at in [j[1].index("/Textures/") + 10]}
    with tempfile.TemporaryDirectory(prefix="repaint-") as room, ProcessPoolExecutor() as pool:
        made = {j[1]: (j[0], str(Path(room) / Path(j[1]).relative_to(mod)), *j[2:]) for j in jobs.values()}
        total = sum(pool.map(store, *zip(*made.values()), chunksize=8))
        changed = put_in(mod, {Path(dst): Path(j[1]) for dst, j in made.items()})
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("Passed paintings that are NOT in the mod Repaint, written by src/RimMandrake/Utils/repaint/repaint_mod.py build.\n"
                   "the game's picture path | the thing | pictures | why\n\n" + "".join("%s | %s | %d | %s\n" % x for x in sorted(left, key=lambda x: (x[3], x[0]))))
    px = sum(w * h for _, _, (w, h), *_ in jobs.values())
    return dict(changed=changed, files=len(jobs), masks=sum(j[4] for j in jobs.values()), things=len(seen) - len(left), left_things=len(left), left_pictures=sum(x[2] for x in left),
                MB_on_disk=round(total / 1e6, 1), MB_in_video_memory=round(px * 4 / 3 / 1e6), MB_in_video_memory_with_compression_off=round(px * 16 / 3 / 1e6))


def faults(mod: Path = MOD, taken: set[str] | None = None) -> list[str]:
    """What is wrong with the pictures that stand in the mod."""
    from PIL import Image
    out, at, size = [], {}, {}
    taken = ours() if taken is None else taken
    for pack, d in PACKS.items():
        base = mod / d / "Textures"
        for p in sorted(base.rglob("*")) if base.is_dir() else ():
            if not p.is_file():
                continue
            rel = str(p.relative_to(base))
            if p.suffix != ".png":
                out.append("%s: no picture" % p)
                continue
            key = rel[:-4].lower()
            if key in at:
                out.append("%s stands in %s and in %s" % (rel, at[key], d or "Core"))
            at[key] = d or "Core"
            if key in taken:
                out.append("%s: another mod of ours ships this path" % rel)
            if p.stat().st_size > MOST_BYTES:
                out.append("%s: over 50 MB" % rel)
            with Image.open(p) as im:
                size[key] = im.size
            w, h = size[key]
            if key.startswith(("things/", "terrain/")) and (w & (w - 1) or h & (h - 1)) or w % 4 or h % 4 or max(w, h) > 1024:
                out.append("%s: a size of %d x %d" % (rel, w, h))
    if not at:
        return ["COULD NOT LOOK: no picture stands in %s (a slim clone? scratch_clone.py shape . --media src/RimMandrake/Repaint)" % mod]
    for k, s in size.items():
        for m in (k + "_m", k + "m"):
            if m in size and size[m] != s:
                out.append("%s: its mask has another size" % k)
    folders = mod / "LoadFolders.xml"
    text = folders.read_text() if folders.is_file() else ""
    for d in PACKS.values():
        if d and text.count('<li IfModActive="Ludeon.RimWorld.%s">%s</li>' % (d, d)) != 2:
            out.append("LoadFolders.xml does not open %s with its expansion alone, on 1.6 and on 1.7" % d)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("act", choices=("build", "check"))
    if ap.parse_args().act == "build":
        print(json.dumps(build(), indent=1))
    bad = faults()
    print("\n".join("FAULT  " + b for b in bad) or "no fault")
    print(dict(Counter((p.relative_to(MOD).parts[0] if p.relative_to(MOD).parts[0] != "Textures" else "Core") for p in MOD.rglob("Textures/**/*.png"))))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
