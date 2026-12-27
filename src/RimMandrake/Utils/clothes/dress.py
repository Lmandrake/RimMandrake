#!/usr/bin/env python3
"""dress.py: painted people wear the garments, outside the game: front, side, back, big and at play size.

    python3 src/RimMandrake/Utils/clothes/dress.py out.png <person>/<Body>:<slug>[=r,g,b][+<slug>...] ... [--tex <Textures folder>] [--game]

Layers as in the game: body, garments, head and hair, headgear; a garment of the Shell layer lies over the head in the back view.
`--game` shows the game's own pictures in place of ours. This look never replaces the look in the game."""
from __future__ import annotations
import argparse, sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent))
from looks import LOOKS
from orders import VIEWS, WORK, garments
P = Path(__file__).parent / "people"
SKIN = dict(man=(222, 178, 142), shaved=(150, 104, 74), woman=(228, 186, 152))
LAYERS = {layer: order for order, layer in enumerate(("OnSkin", "Middle", "Shell", "Belt", "Overhead", "EyeCover"))}


def tint(im, rgb, mask=None):
    a = np.asarray(im.convert("RGBA")).astype(np.float32); k = np.array(rgb, np.float32) / 255
    if mask is not None:
        m = np.asarray(mask.convert("RGB").resize(im.size)).astype(np.float32)[..., :1] / 255; k = 1 - m * (1 - k)
    a[..., :3] *= k; return Image.fromarray(a.astype(np.uint8), "RGBA")


def big(p): return Image.open(p).convert("RGBA").resize((512, 512), Image.LANCZOS)


def person(spec, v, g, tex, game):
    who, wear = (spec.split(":") + [""])[:2]; who, body = who.split("/"); o = Image.new("RGBA", (512, 660))
    o.alpha_composite(tint(big(next(f for f in (P / d / f"{body}_{v}.png" for d in ("bodies_faces", "bodies")) if f.exists())), SKIN[who]), (0, 136)); hats, over = [], []; bald = False
    worn = []
    for w in filter(None, wear.split("+")):
        slug, _, c = w.partition("=")
        look = LOOKS[slug]
        worn.append((look, g[look["name"]], c))
    for look, r, c in sorted(worn, key=lambda item: max(
            (LAYERS.get(layer, -1) for layer in item[1].get("layers", [])), default=-1)):
        b = body if body in r["pictures"] else next(iter(r["pictures"]))
        if v not in r["pictures"][b]: continue
        f = Path(r["pictures"][b][v]["file"]) if game else Path(tex) / f"{r['path']}{'_' + b if b else ''}_{v}.png"
        own = Path(tex) / "OnPaintedBodies" / f.relative_to(tex) if not game else f
        if own.exists(): f = own                 # these people are the painted ones of the mod Faces
        if not f.exists(): continue
        m = f.with_name(f.stem + "m.png"); im = tint(big(f), tuple(map(int, c.split(","))) if c else (255, 255, 255), Image.open(m) if m.exists() else None)
        if r["head"] or r["kind"] == "style" and "" in r["pictures"]: hats.append(im); bald = bald or not look.get("hair")
        elif v == "north" and "Shell" in (r.get("layers") or ()): over.append(im)
        else: o.alpha_composite(im, (0, 136))
    x = 14 if v == "east" else 0
    head = big(P / f"{who}{'_bald' if bald else ''}_{v}.png")
    for h in hats: head.alpha_composite(h)
    if body == "Female": k = .86; head = head.transform((512, 512), Image.AFFINE, (1 / k, 0, 256 - 256 / k, 0, 1 / k, 350 - 350 / k), Image.BICUBIC); x -= 14 if v == "east" else 0      # as Faces does: smaller about the chin
    o.alpha_composite(head, (x, 20))
    for h in over: o.alpha_composite(h, (0, 136))
    return o.crop((70, 70, 442, 620))


def look(specs, out, tex, game=False, cols=3, bg=(118, 105, 84)):
    g = garments(); w, h = 372 * 3, 550 + 130; rows = (len(specs) + cols - 1) // cols
    sh = Image.new("RGB", (w * cols, h * rows), bg)
    for i, s in enumerate(specs):
        x, y = i % cols * w, i // cols * h
        for c, v in enumerate(VIEWS):
            im = person(s, v, g, tex, game); sh.paste(im, (x + c * 372, y), im)
            for cell, dx, st in ((48, 20, 70), (80, 300, 110)):
                m = im.resize((round(372 * cell * 1.5 / 512), round(550 * cell * 1.5 / 512)), Image.LANCZOS); sh.paste(m, (x + dx + c * st, y + 548), m)
    sh.save(out); return sh.size


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("spec", nargs="+"); ap.add_argument("--tex", default=str(WORK / "fit")); ap.add_argument("--game", action="store_true"); ap.add_argument("--cols", type=int, default=3)
    a = ap.parse_args(); print(look(a.spec, a.out, a.tex, a.game, a.cols))
