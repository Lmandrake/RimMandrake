#!/usr/bin/env python3
"""orders.py: the guide sheets and orders of the painted clothes, for the art queue.

    orders.py file <garment slug>... [--v v1] [--priority 15]     draw the guides and put the orders in the queue
    orders.py state [<slug>...] [--v v1]                          which are here, which wait, which failed

`<slug>@Fat` orders one body on its own, after the Male painting is here: for a garment that cannot be fitted by program.

A sheet is 1536 x 1024: three columns (front, side facing right, back) and two rows of 512. The top row shows one garment as a flat
cut-out without its black line (unline.py), the bottom row the painted man who wears it: the sample of the hand. The window that was
cut from the 512 canvas is written beside the guide, so that fit.py lays the painting back where the game's picture lies.
"""
from __future__ import annotations
import argparse, json, os, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as N
sys.path.insert(0, str(Path(__file__).parent))
from looks import LOOKS, VERSION, version
from own_cuts import cut
from own_looks import OWN, OWN_VERSION, rows as own_rows
from unline import unline, upscale

HERE = Path(__file__).resolve().parent
VERSION.update({s: OWN_VERSION.get(s, "v1") for s in OWN})
ALL = {**LOOKS, **OWN}                     # the garments of the game and our own
WORK = Path("/mnt/d/ClaudeWork/rimmandrake/scratch/clothes")
QUEUE = Path("/mnt/d/ClaudeWork/rimmandrake/artpipe")
VIEWS = ("south", "east", "north")
HOST = os.environ.get("RM_ART_QUEUE_HOST")                    # the machine with the art queue, when it is another one (an ssh name)
TREE = os.environ.get("RM_ART_QUEUE_TREE", "rm/roles/artpiped")  # the clone there whose fill_queue.py takes the orders
ITEM = "RIMMANDRAKE_REPAINT_EVERY_GARMENT_OF_THE_GAME_AND_ITS"
OWN_ITEM = "RIMMANDRAKE_MAKE_OUR_OWN_GARMENTS_FROM_HIS_APPARELLO_PICKS"

HEAD = ("This guide sheet has three columns and two rows: front view, side view facing right, back view. The top row shows one {kind} as flat plain "
        "cut-outs, empty, as a layer that a small game piece wears. The bottom row shows the man who will wear it, already painted: he is the sample of the hand, "
        "the light and the finish. Leave the bottom row unchanged. Paint over the three pictures of the top row so that they become the same {kind}, painted by the same painter: ")
HAND = ("Broad matte planes, soft visible brushstrokes that follow the form, soft light from the upper left, a few big folds and seams that show what it is made of and how it "
        "hangs on a round body, deep soft shade where one layer lies over another. Its edge is only the material turning away from the light, a little darker: no drawn outline and "
        "no black line anywhere. True and serious, like the costume of a good adventure film, never a cartoon. The parts that tell what it is are large and clear, "
        "because it is seen from far away. ")
HARD = ("Everything is hard metal: flat plates, sharp bevels, bolts, joints; no cloth, no folds, no creases. ")
KEEP = ("Each picture of the top row keeps its outline, its openings and its size and stays at exactly the same place. An opening stays empty and see-through, and a place of the top row that is empty in this sheet stays empty. Nobody is inside: no skin, "
        "no head, no hands, no legs. Transparent background. No text.")
PIECE = ("The game piece has a trunk only, without arms and legs, and the garment ends where the outline ends. ")
SLEEVES = ("The game piece has a trunk without arms and legs. Only hint at the sleeves: a clear armhole seam round each shoulder and one long soft fold down each flank, where the sleeve lies "
           "close to the body; it runs on down to the lower hem and is lost in it. No cuff, no end of a sleeve and no empty sleeve shows in any view. ")
PLAN = ("The cut-outs are a rough plan: each flat colour marks one part and says where it lies and how big it is. Make of every part the true thing, with its thickness, its true edge and its wear; "
        "the places of the parts and the outline of the whole stay. ")
PALE = "The {stuff} is pale, plain light neutral grey, almost white in the light, because the game dyes it later; "


def window(looks):
    """One square window of the 512 canvas for the three views of a garment."""
    x0, y0, x1, y1 = 512, 512, 0, 0
    for im in looks:
        b = im.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
        x0, y0, x1, y1 = min(x0, b[0]), min(y0, b[1]), max(x1, b[2]), max(y1, b[3])
    side = min(512, round(max(x1 - x0, y1 - y0) * 1.16))
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    return (max(0, min(512 - side, cx - side // 2)), max(0, min(512 - side, cy - side // 2)), side)


def plain(im, size):
    a = upscale(im, size).astype("uint8"); return Image.fromarray(a, "RGBA")


def vest(name, facing):
    """An outline of our own for the flak vest, from the outline of the body: the game's is a bib on two straps. It covers the trunk from the shoulders
    to under the waist and closes round the flanks; the shoulders and the belly's end stay bare. On a fat
    body it narrows less to the neck, or its straps are behind the head."""
    body = body_mask(name, facing); slope = .40 if name == "Fat" else .60; y, x = np.mgrid[0:512, 0:512]; ys = np.where(body.any(1))[0]; y0, h = ys[0], ys[-1] - ys[0]; u = (y - y0) / h
    left = np.array([np.argmax(r) if r.any() else 256 for r in body]); wide = np.maximum(body.sum(1), 1)
    t = (x - left[:, None]) / wide[:, None]; side = np.abs(2 * t - 1)
    low = .80 - .05 * side ** 3                                                  # the lower edge is round
    on = N.binary_dilation(body, iterations=5) & (u > .07) & (u < low)
    if facing == "east": on &= ((t - .5) / .25) ** 2 + ((u - .19) / .21) ** 2 > 1    # the arm
    else:
        up = np.clip((.52 - u) / .45, 0, 1)
        on &= (side < 1.12 - slope * up ** .6) & ~((side < .30) & (u < (.30 if facing == "south" else .17) - .16 * (side / .30) ** 2))
    return N.binary_opening(N.gaussian_filter(on.astype(np.float32), 2.5) > .5, iterations=3)


def body_mask(body, facing, faces=False):
    f = HERE / "people" / ("bodies_faces" if faces else "bodies") / f"{body}_{facing}.png"
    return np.asarray(Image.open(f).convert("RGBA").resize((512, 512), Image.LANCZOS))[..., 3] > 90 if f.exists() else None


def own_cut(body, facing, slug="flakvest"):
    if slug in OWN: return cut(OWN[slug]["cut"], body, facing)
    m = vest(body, facing); a = np.zeros((512, 512, 4), np.uint8); a[..., :3] = (196, 190, 172); a[..., 3] = m * 255
    return Image.fromarray(a, "RGBA")


def flats(pics, size=512, raw=False):
    """raw: a thing of many colours or dark parts keeps its lines in the guide, and the order says that they are none."""
    return [(plain if raw else lambda i, z: unline(i, z)[0])(Image.open(pics[v]["file"]), size) if v in pics else None for v in VIEWS]


SAME = ("The man in the bottom row already wears the same {kind}: the top row is this very {kind} again, same colours, same parts, same brush, made for a {size} man, so it is wider. ")
SIZE = dict(Fat="very fat", Hulk="huge broad-shouldered", Thin="thin", Female="slim")


def guide(slug, garments, body, out, wears=None):
    pics = garments[ALL[slug]["name"]]["pictures"]
    fl = [own_cut(body, v, slug) for v in VIEWS] if ALL[slug].get("own_cut") else flats(pics[body], raw=ALL[slug].get("raw", False))
    x, y, s = window([f for f in fl if f])
    sheet = Image.new("RGBA", (1536, 1024), (0, 0, 0, 0))
    for i, f in enumerate(fl):
        if f:
            sheet.alpha_composite(f.crop((x, y, x + s, y + s)).resize((512, 512), Image.LANCZOS), (i * 512, 0))
        man = wears[i] if wears else Image.open(HERE / "people" / f"{ALL[slug].get('wearer', 'sample')}_{VIEWS[i]}.png")
        k = 490 / man.height
        man = man.resize((round(man.width * k), 490), Image.LANCZOS)
        sheet.alpha_composite(man, (i * 512 + (512 - man.width) // 2, 512 + 16))
    sheet.save(out)
    return x, y, s


def prompt(slug, body=None):
    k = ALL[slug]
    how = ("The thick black lines of the cut-outs are only a drawing aid and are gone in the painting. " if k.get("raw") else "") if k.get("head") or k.get("raw") else SLEEVES if k.get("sleeves") else PIECE
    colour = k["colour"] if k.get("colour") else PALE.format(stuff=k.get("stuff", "cloth")) + (k.get("accents") or "nothing on it has another colour") + ". "
    if slug in OWN: how = PLAN + how.replace("The thick black lines of the cut-outs are only a drawing aid and are gone in the painting. ", "")
    if body: how += SAME.format(kind=k["kind"], size=SIZE[body])
    head = HEAD if not k.get("wearer") else HEAD.replace("The bottom row shows the man who will wear it, already painted: he is", "The bottom row shows the painted head of the pig-faced guard to whom it belongs: it is")
    return head.format(kind=k["kind"]) + k["what"].strip() + " " + how + colour + (HAND.replace("a few big folds and seams that show what it is made of and how it hangs on a round body, ", "") + HARD if k.get("hard") else HAND) + KEEP


def garments():
    f = WORK / "garments.json"; rows = json.loads(f.read_text()) if f.exists() else []
    out = own_rows()
    for r in rows:
        out.setdefault(r["name"], r)
        out.setdefault(r["path"].split("/")[-1], r)
    return out


def file(slugs, ver, priority):
    if any(k.partition("@")[0] not in OWN for k in slugs):      # a garment of the game: its repaint waits while art:vanilla is held
        sys.path.append(str(HERE.parent / "artpipe"))
        import vanilla_hold
        vanilla_hold.refuse()
    g, rows, todo = garments(), [], []
    (WORK / "guides").mkdir(parents=True, exist_ok=True)
    for key in slugs:
        s, _, only = key.partition("@"); v = ver or version(key); i = f"clothes_{key.replace('@', '_').lower()}_{v}"
        wears = None
        if only:
            import dress
            wears = [dress.person(f"man/Male:{s}", view, g, WORK / "fit", False) for view in VIEWS]
        body = only or (""  if ALL[s].get("head") or "" in g[ALL[s]["name"]]["pictures"] else "Child" if "Child" in g[ALL[s]["name"]]["pictures"] else ALL[s].get("first", "Male"))
        f = WORK / "guides" / f"{i}.png"
        todo.append((s, g, body, f, wears))
        rows.append(dict(id=i, rimflow_item_id=OWN_ITEM if s in OWN else ITEM, prompt=prompt(s, only), canvas_w=1536, canvas_h=1024, reference=str(f), background="transparent",
                         biome_neutral=True, drawsize=1.5, priority=priority, no_subject="a sheet of one garment in three views for the painted clothes",
                         style_notes="Realistic painted rendering, soft painted edges, never cartoonish, no outlines.",
                         oversize_reason="one sheet holds six pictures"))
    from multiprocessing import Pool
    with Pool(min(6, len(todo))) as pool: wins = pool.starmap(guide, todo)
    for (s, _, body, f, _), win in zip(todo, wins): f.with_suffix(".json").write_text(json.dumps({"slug": s, "window": win, "body": body}))
    f = WORK / "guides" / f"rows_{rows[0]['id']}_{len(rows)}.json"
    f.write_text(json.dumps(rows))
    return send(rows, f)


def send(rows, f):
    """The orders go into the queue; the pictures that they name go along when the queue is on another machine."""
    if HOST:
        files = sorted({r["reference"] for r in rows if r.get("reference")}) + [str(f)]
        subprocess.run(["rsync", "-rtR", "--omit-dir-times", "--no-implied-dirs", *files, f"{HOST}:/"], check=True, timeout=3600)
        do = ["ssh", HOST, f"cd {TREE} && python3 src/RimMandrake/Utils/artpipe/fill_queue.py --input {f}"]
    else: do = [sys.executable, str(HERE.parent / "artpipe" / "fill_queue.py"), "--input", str(f)]
    r = subprocess.run(do, capture_output=True, text=True, timeout=3600)
    print((r.stdout + r.stderr)[-1500:]); return r.returncode


def fetch():
    """The finished paintings and their records of our orders, from the other machine to the same places here."""
    if not HOST: return
    ids = [f.stem for f in (WORK / "guides").glob("clothes*.json") if not ((QUEUE / "done" / f"{f.stem}.manifest.json").exists() and (QUEUE / "_artsrc" / f.stem / f"{f.stem}.png").exists())]
    for sub, name in (("_artsrc", "{}/"), ("done", "{}.manifest.json"), ("failed", "{}.manifest.json"), ("failed", "{}.json")):
        (QUEUE / sub).mkdir(parents=True, exist_ok=True)
        subprocess.run(["rsync", "-a", "--ignore-missing-args", "-r", "--files-from=-", f"{HOST}:{QUEUE / sub}/", f"{QUEUE / sub}/"], input="\n".join(name.format(i) for i in ids), text=True, timeout=3600)


ON_GROUND = ("This sheet shows one {kind} from the front, the side and the back, painted. Paint the same {kind} once more, by the same painter, as it lies on the ground when nobody wears it: {item}. "
             "One thing alone in the middle of an empty transparent picture, seen a little from above, large, filling four fifths of the picture, compact, clear when it is very small. Same material, same parts, same colours{pale}. "
             "Broad matte planes, soft visible brushstrokes, soft light from the upper left. Its edge is only the material turning away from the light: no drawn outline and no black line. "
             "Nobody is in it: no skin, no head, no hands. No ground, no shadow under it. No text.")


def items(slugs, ver, priority):
    """Our own garments once more as they lie on the ground, after their sheet: its top row is the sample."""
    rows = []; fetch()
    for s in slugs:
        i = f"clothes_{s}_{version(s)}"; a = Image.open(QUEUE / "_artsrc" / i / f"{i}.png").convert("RGBA").resize((1536, 1024), Image.LANCZOS).crop((0, 0, 1536, 512))
        f = WORK / "guides" / f"clothes_item_{s}_{ver}.png"; a.save(f); f.with_suffix(".json").write_text(json.dumps({"slug": s, "item": True}))
        k = OWN[s]; pale = "" if k.get("colour") else f"; the {k.get('stuff', 'cloth')} stays as pale as in the sample"
        rows.append(dict(id=f.stem, rimflow_item_id=OWN_ITEM, prompt=ON_GROUND.format(kind=k["kind"], item=k["item"], pale=pale), canvas_w=1024, canvas_h=1024, reference=str(f), background="transparent",
                         biome_neutral=True, drawsize=1.0, priority=priority, no_subject="the ground picture of one of our own garments", oversize_reason="scaled down to 256 by fit.py",
                         style_notes="Realistic painted rendering, soft painted edges, never cartoonish, no outlines."))
    f = WORK / "guides" / f"rows_items_{rows[0]['id']}_{len(rows)}.json"; f.write_text(json.dumps(rows)); return send(rows, f)


def state(slugs, v):
    fetch(); out = {}
    for s in slugs:
        i = f"clothes_{s.replace('@', '_').lower()}_{v or version(s)}"
        out[s] = next((d for d in ("done", "failed", "active", "pending") if (QUEUE / d / f"{i}.json").exists() or (QUEUE / d / f"{i}.manifest.json").exists()), "absent")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("do", choices=("file", "items", "state", "prompt")); ap.add_argument("slug", nargs="*"); ap.add_argument("--v"); ap.add_argument("--priority", type=int, default=15)
    a = ap.parse_args(); sl = a.slug or list(OWN if a.do == "items" else LOOKS); sl = list(OWN) if sl == ["own"] else sl
    if a.do == "file": sys.exit(file(sl, a.v, a.priority))
    if a.do == "items": sys.exit(items(sl, a.v or "v1", a.priority))
    if a.do == "prompt": print("\n\n".join(prompt(s) for s in sl))
    if a.do == "state": print("\n".join("%-28s %s" % kv for kv in state(sl, a.v).items()))
