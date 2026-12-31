#!/usr/bin/env python3
"""looks.py: twelve things of a room, painted in each of the four looks of Baroque Basics (Scrapper, Industrial, Modern, Futuristic).

    looks.py order [LOOK] [THING..]   file one guide sheet for each thing that is not ordered yet
    looks.py tick                     cut and judge what is drawn; draw a refused thing again; when all is settled, the sheet of four rooms, its
                                      judge, and one line to the Conductor (rm-artpipe-idle-fill.service calls this every 30 minutes)
    looks.py state                    each thing with its rounds and its verdict
    looks.py words LOOK THING         the order for one thing, to read
    looks.py rooms OUT.png            the sheet of four rooms from what is painted now

What a look is stands on design/concepts/BaroqueBasics/looks.md alone; this program copies its words into the orders. The painter marks the part
that takes the material with magenta and a bed's blanket with green; `unmark` turns the marks into the game's tint mask (red and green), so the mask
follows the painted edges. Page: design/specs/2026-12-31-baroque-looks/boundary.md. Needs scipy: ~/.venvs/rwgfx/bin/python3.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE))
import vanilla_repaint as V  # noqa: E402  (it also puts Utils/artpipe, Utils/art and rimflow on the path)

CENSUS = V.WORK / "census.json"             # the game's pictures, read by vanilla_repaint.py census
WORK = V.WORK = Path(os.environ.get("RM_LOOKS_WORK") or V.WORK.parent / "baroque_looks")        # V's book, lock and cut work in this folder
PAGE = ROOT / "design/concepts/BaroqueBasics/looks.md"
ITEM = "RIMMANDRAKE_BAROQUE_BASICS_LOOKS_THE_PAINTER_S_PAGE_FOR_THE"
PRIORITY = 20                               # before every other picture that waits (40 and more), after what he orders by name (0 to 9)
LOOKS = ("Scrapper", "Industrial", "Modern", "Futuristic")
KEYS = ("Materials", "Colours", "Wear", "Light", "Shapes", "Never", "Like", "Beside the strip")
THINGS = {                                  # {the game's def: (what it is, what the game does with it)}
    "Bed": ("a bed for one", "The pillow lies at the end where the draft has it. "),
    "DoubleBed": ("a bed for two", "The two pillows lie side by side at the end where the draft has them. "),
    "EndTable": ("a small bedside table", ""),
    "Dresser": ("a chest of drawers", ""),
    "Table1x2c": ("a table for two", "The top is free and empty, because the game lays meals on it. "),
    "DiningChair": ("a chair at a table", "A person sits on it in the game, so the seat is free. "),
    "Armchair": ("an armchair", "A person sits in it in the game, so the seat is free. "),
    "Shelf": ("a low storage shelf", "Its two bays are empty and wide open to the view from above, because the game lays goods in them. "),
    "ElectricSmithy": ("a smith's workbench that runs on electricity", ""),
    "ElectricStove": ("a cooking stove that runs on electricity", ""),
    "ToolCabinet": ("a chest for tools", ""),
    "PlantPot": ("a plant pot", "The dark earth lies open to the view from above, because the game draws the plant on it. ")}
BEDS = ("Bed", "DoubleBed")
SIDES = {"south": "from the front", "east": "from its right side", "north": "from behind"}
SIDE_OF = {("ToolCabinet", "north"): "from the front", ("Table1x2c", "north"): "with its short end to the viewer", ("Table1x2c", "east"): "with its long side to the viewer"}
GSS, FW = "src/RimMandrake/GimmeSomeSlack/Textures/RimMandrake/GimmeSomeSlack/Styles/%s/", "src/RimMandrake/FlowWorks/Textures/"
TANK, BARREL = FW + "RimMandrake/FlowWorks/Tank/%s/RM_LiquidTank.png", FW + "Things/Item/Resource/FlowWorks/%s/RM_Barrel.png"
BENCH = "src/RimMandrake/Repaint/Textures/Things/Building/Production/FabricationBench_%s.png"
STRIP = {"Industrial": [BENCH % "south", BENCH % "north"],      # the workbench that he loves, and nothing of the older black iron with stripes
         **{k: [TANK % k, BARREL % k, GSS % k + "StandingLamp.png", GSS % k + "Battery_north.png"] for k in ("Scrapper", "Modern", "Futuristic")}}
SHEET, TOP = (1536, 1024), 680              # the drafts stand above TOP, the strip below it
COLOUR = {"wood": (133, 97, 67), "steel": (102, 102, 105), "sandstone": (126, 104, 94), "plasteel": (102, 138, 153)}
ROOM_OF = {"Scrapper": "steel", "Industrial": "sandstone", "Modern": "wood", "Futuristic": "plasteel"}
BLANKET, CLOTH = (96, 112, 132), (150, 132, 108)


# ------------------------------------------------------------------ the page and the list
def page() -> dict:
    """{look: {key: words, "things": {def: (what is painted, the part that takes the material or '')}}}, read from looks.md."""
    out, text = {}, PAGE.read_text(encoding="utf-8")
    for look in LOOKS:
        m = re.search(r"^## %s$(.*?)(?=^## |\Z)" % look, text, re.S | re.M)
        part = m.group(1) if m else ""
        r = {k: (re.search(r"^%s: (.+)$" % k, part, re.M) or [None, ""])[1].strip().rstrip(".") for k in KEYS}
        r["things"] = {c[0]: (c[1], "" if c[2] == "nothing" else c[2]) for c in ([x.strip() for x in li.strip("|").split("|")] for li in part.splitlines() if li.startswith("|")) if len(c) == 3 and c[0] in THINGS}
        gone = [k for k in KEYS if not r[k]] + [t for t in THINGS if t not in r["things"]]
        if gone:
            raise SystemExit("%s: the look %s has no %s" % (PAGE, look, ", ".join(gone)))
        out[look] = r
    return out


def things() -> dict:
    """{id: the game's family, with `look`, `name` and pictures whose keys begin with the look}. The same list is V's census, which its cut reads."""
    if not CENSUS.is_file():
        raise SystemExit("no census of the game's pictures at %s: run vanilla_repaint.py census" % CENSUS)
    game = {n: f for f in reversed(json.loads(CENSUS.read_text())) for n in f["names"]}
    gone = [t for t in THINGS if t not in game]
    if gone:
        raise SystemExit("the census of the game's pictures has no %s" % ", ".join(gone))
    out = {}
    for look in LOOKS:
        for t in THINGS:
            ends = [re.search(r"_(north|east|south)$", p["key"]) for p in game[t]["pics"]]
            pics = [dict(key="%s/%s%s" % (look, t, e.group(0) if e else ""), file=p["file"], mask=None) for e, p in zip(ends, game[t]["pics"])]
            i = "%s_%s" % (look.lower(), t.lower())
            out[i] = dict(game[t], id=i, look=look, name=t, pics=sorted(pics, key=lambda p: ("south", "east", "north", "").index(_side(p["key"]))))
    WORK.mkdir(parents=True, exist_ok=True)
    text = json.dumps(list(out.values()), indent=1)
    if not (WORK / "census.json").is_file() or (WORK / "census.json").read_text() != text:
        (WORK / "census.json").write_text(text)
    return out


def _side(key: str) -> str:
    return key.rsplit("_", 1)[-1] if "_" in key else ""


def painted(f: dict, key: str) -> Path:
    return WORK / "painted" / (key + ".png")


def mask_of(p: Path) -> Path:
    return p.with_name(p.stem + ("m" if "_" in p.stem else "_m") + ".png")          # the name under which the game finds it


# ------------------------------------------------------------------ the guide sheet and the words
def strip_pictures(look: str, fams: dict, b: dict) -> list:
    """Finished pictures of the look: the things that passed already, when there are three; else the ones we had before."""
    from PIL import Image
    done = [f for i, f in fams.items() if f["look"] == look and (b["things"].get(i) or {}).get("verdict") == "PASS"]
    if len(done) >= 3:
        return [shown(f, f["pics"][0]["key"]) for f in sorted(done, key=lambda f: -max(f["draw"]))[:5]]
    paths = [ROOT / p for p in STRIP[look]]
    gone = [str(p) for p in paths if not p.is_file()]
    if gone:
        raise SystemExit("not on this disk: %s (a slim clone holds no pictures: scratch_clone.py shape . --media <folder>)" % ", ".join(gone))
    ims = [Image.open(p).convert("RGBA") for p in paths]
    return [im.resize((im.height * 7 // 4, im.height), Image.LANCZOS) if "FabricationBench" in p.name else im for p, im in zip(paths, ims)]      # stored square; the game draws it 7 by 4 cells


def guide(f: dict, strip: list, out: Path) -> list[dict]:
    """The drafts above, pale; finished pictures of the look below. -> the place of each draft, as V.cut wants it."""
    from PIL import Image
    n = len(f["pics"])
    cw, board, places = SHEET[0] // n, Image.new("RGBA", SHEET, (0, 0, 0, 0)), []
    ims = [Image.open(p["file"]).convert("RGBA") for p in f["pics"]]
    boxes = [V._box(i) or (0, 0, *i.size) for i in ims]
    per = [max(V.cells(p, f)) / max(i.size) for p, i in zip(f["pics"], ims)]
    scale = min(min(cw * V.FILL / ((b[2] - b[0]) * k), TOP * V.FILL / ((b[3] - b[1]) * k)) for b, k in zip(boxes, per))      # one scale, so that the sides agree in size
    for i, (p, im, b, k) in enumerate(zip(f["pics"], ims, boxes, per)):
        s = im.crop(b)
        s = s.resize((max(1, round(s.width * k * scale)), max(1, round(s.height * k * scale))), Image.LANCZOS)
        pale = Image.blend(s.convert("RGB"), Image.new("RGB", s.size, (196, 196, 196)), .55)
        pale.putalpha(s.getchannel("A"))
        x, y = i * cw + (cw - s.width) // 2, (TOP - s.height) // 2
        board.alpha_composite(pale, (x, y))
        places.append(dict(thing=f["id"], key=p["key"], cell=[i * cw, 0, cw, TOP], box=[x, y, x + s.width, y + s.height]))
    wide, high = SHEET[0] // len(strip), SHEET[1] - TOP - 40
    for i, im in enumerate(strip):
        im = im.crop(V._box(im) or (0, 0, *im.size))
        k = min(wide * .86 / im.width, high / im.height)
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
        board.alpha_composite(im, (i * wide + (wide - im.width) // 2, TOP + 30 + (high - im.height) // 2))
    board.save(out)
    return places


HAND = ("The hand: a true painting by one fine painter, broad matte planes, soft visible brushstrokes that follow the form, real materials with their weight, soft light from the upper left, "
        "soft deep shade where one part lies over another; an edge is the material turning away from the light. The large parts are clear and few, because the player sees the thing very small, "
        "and light parts stand against dark ones, so that the thing stands clear of middle brown ground. ")
KEEP = ("Each painting stands exactly in the place of its draft, on the same footprint, in the same size and from the same high angle, whole and with empty space all round it. "
        "Fully transparent background, no ground, no shadow on the ground, no text, no letters, no numbers.")


def words(f: dict, look: dict, fix: str = "") -> str:
    what, dyed_part = look["things"][f["name"]]
    label, use = THINGS[f["name"]]
    sides = [SIDE_OF.get((f["name"], _side(p["key"])), SIDES.get(_side(p["key"]), "")) for p in f["pics"]]
    n = len(sides)
    s = "This guide sheet is for the art of a video game that is seen from high above at a steep angle. "
    s += ("In its upper part stands one pale draft" if n == 1 else "In its upper part stand %d pale drafts" % n) + " of one thing, %s" % label
    s += (", from left to right: %s. " % "; ".join(sides) if n > 1 else ". ")
    s += ("%s only where the thing stands, how large it is, from which angle it is seen and which end is which. Paint a new design of the thing over %s: %s. " % (
        "The draft shows" if n == 1 else "The drafts show", "it" if n == 1 else "each of them, the same design from each side, equal in colours, parts and size", what))
    s += use + ("This time: %s " % fix.strip() if fix else "")
    s += "Materials: %s. Colours: %s. Wear: %s. Light: %s. Shapes: %s. It belongs with these real things: %s. " % tuple(look[k] for k in ("Materials", "Colours", "Wear", "Light", "Shapes", "Like"))
    s += "The lower strip of the sheet shows finished paintings of other things and stays exactly as it is. " + look["Beside the strip"][0].upper() + look["Beside the strip"][1:] + ". "
    if dyed_part:
        s += ("One mark for the game, in every view: this part is painted in pure magenta (255, 0, 255), because the game dyes it later with the colour of its material: %s. It is painted with full form, "
              "grain and wear, in one hue alone: bright pure magenta in the light, darker magenta in the shade. " % dyed_part)
        if f["name"] in BEDS:
            s += "The blanket is painted in the same way in pure green (0, 255, 0): bright pure green in the light, darker green in its folds. The mattress, the pillow and the turned-down sheet keep their own pale colours. "
        s += "The marked colour ends sharply at the edge of its part and throws no coloured light on the parts beside it. "
    else:
        s += "The thing keeps its own colours in all its parts. "
    return s + HAND + KEEP


# ------------------------------------------------------------------ the marks become the mask
def unmark(im, blanket: bool = True):
    """-> (the picture with its marks as grey light and shade, the mask: red = takes the material, green = the blanket)."""
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    a = np.asarray(im.convert("RGBA")).astype(np.float32)
    r, g, bl, al = (a[..., i] for i in range(4))
    top, solid = np.maximum(a[..., :3].max(-1), 1), al > 30
    out, mask, taken = a.copy(), np.zeros((*r.shape, 3), np.float32), np.zeros(r.shape, bool)
    channels = ((0, np.minimum(r, bl) - g, np.abs(r - bl) < .38 * top),) + (((1, g - np.maximum(r, bl), np.abs(r - bl) < .45 * top),) if blanket else ())
    for at, more, even in channels:
        pure = more / top
        sure = (pure > .5) & even & solid & (top > 24)
        sure = ndimage.binary_opening(sure, iterations=1)                       # a stray point is no part
        near = ndimage.binary_dilation(sure, iterations=8)
        may = (pure > .12) & even & solid & near                                # a bright or a very dark place of the part is paler in hue
        part = ndimage.binary_propagation(sure, mask=sure | may) & ~taken if sure.any() else sure
        part = ndimage.binary_closing(part, iterations=1) & solid & ~taken if part.any() else part
        taken |= part
        mask[..., at] = part * 255.
        value = ((r + bl) / 2 if at == 0 else g) * .96
        out[..., :3] = np.where(part[..., None], np.maximum(value, top * .8 * (pure < .5))[..., None], out[..., :3])
        spill = near & ~taken & (more > 0) & even                               # coloured light on the parts beside it
        for c in ((0, 2) if at == 0 else (1,)):
            out[..., c] = np.where(spill, out[..., c] - more, out[..., c])
        left = (pure > .3) & even & solid & ~taken                              # a thread of the mark that is too thin to be a part
        out[..., :3] = np.where(left[..., None], np.minimum(out[..., :3], np.where(at == 0, g, np.maximum(r, bl))[..., None] + 20), out[..., :3])
    soft = np.stack([ndimage.gaussian_filter(mask[..., i], .7) for i in range(3)], -1)
    return Image.fromarray(out.clip(0, 255).round().astype(np.uint8), "RGBA"), Image.fromarray(soft.clip(0, 255).round().astype(np.uint8), "RGB")


def dye(im, mask, stuff, blanket=BLANKET):
    """The picture as the game shows it: CutoutComplex multiplies the red part of the mask with colour one and the green part with colour two."""
    import numpy as np
    from PIL import Image
    a, m = np.asarray(im).astype(np.float32), np.asarray(mask).astype(np.float32)[..., :2] / 255
    k = 1 - m.sum(-1, keepdims=True).clip(0, 1) + m[..., :1] * np.array(stuff, np.float32) / 255 + m[..., 1:] * np.array(blanket, np.float32) / 255
    a[..., :3] *= k
    return Image.fromarray(a.clip(0, 255).round().astype(np.uint8), "RGBA")


def share(im, mask, at: int) -> float:
    """How much of the painted part the mask covers."""
    import numpy as np
    al = np.asarray(im)[..., 3] > 30
    return float((np.asarray(mask)[..., at][al] > 127).mean()) if al.any() else 0.


def shown(f: dict, key: str, stuff=None):
    """A painted side in the colour of its room; the thing as the game draws it when it was never painted."""
    from PIL import Image
    p = painted(f, key)
    if not p.is_file():
        return Image.open(next(x["file"] for x in f["pics"] if x["key"] == key)).convert("RGBA")
    im = Image.open(p).convert("RGBA")
    m = mask_of(p)
    return dye(im, Image.open(m).convert("RGB"), stuff or (CLOTH if f["name"] == "Armchair" else COLOUR[ROOM_OF[f["look"]]])) if m.is_file() else im


# ------------------------------------------------------------------ orders
def file_things(todo: list, b: dict, fams: dict, fixes: dict) -> int:
    import state_dir
    from builder_wishes import file_rows
    if not todo:
        return 0
    import vanilla_hold
    vanilla_hold.refuse()
    (WORK / "guides").mkdir(parents=True, exist_ok=True)
    looks, rows, recs = page(), [], {}
    strips = {look: strip_pictures(look, fams, b) for look in {f["look"] for f in todo}}
    for f in todo:
        name = "bbl_%s_r%d" % (f["id"], (b["things"].get(f["id"]) or {"rounds": 0})["rounds"] + 1)
        to = WORK / "guides" / (name + ".png")
        recs[name] = dict(thing=f["id"], size=list(SHEET), places=guide(f, strips[f["look"]], to), at=time.strftime("%Y-%m-%dT%H:%M:%S%z"), judged=False)
        rows.append(dict(id=name, rimflow_item_id=ITEM, prompt=words(f, looks[f["look"]], fixes.get(f["id"], "")), canvas_w=SHEET[0], canvas_h=SHEET[1], reference=str(to), background="transparent",
                         biome_neutral=True, drawsize=max(f["draw"]), priority=PRIORITY, no_subject="Baroque Basics, the %s look of %s" % (f["look"], f["name"]),
                         style_notes="Realistic painted rendering, soft painted edges, never cartoonish, no outlines.", oversize_reason="one sheet holds all sides of a thing"))
    rc, n, said = file_rows(state_dir.require(state_dir.STATE_ROOT), rows, False)
    whole = not rc and n == len(rows)
    for r in rows:                              # what was filed is in the book even when a part was refused, else its painting has no home
        if whole or "/%s.json" % r["id"] in said:
            t = b["things"].setdefault(recs[r["id"]]["thing"], dict(rounds=0))
            t.update(rounds=t["rounds"] + 1, sheet=r["id"], verdict=None)
            b["sheets"][r["id"]] = recs[r["id"]]
    V.keep(b)
    if not whole:
        raise RuntimeError("fill_queue.py rc=%d filed %d of %d: %s" % (rc, n, len(rows), said[-1500:]))
    return n


def order(only: list[str]) -> int:
    fams, b, want = things(), V.book(), {x.lower() for x in only}
    known = {x.lower() for x in (*LOOKS, *THINGS)}
    if want - known:
        raise SystemExit("no look and no thing of this list: %s" % ", ".join(sorted(want - known)))
    looks, names = want & {x.lower() for x in LOOKS}, want & {x.lower() for x in THINGS}
    todo = [f for i, f in fams.items() if i not in b["things"] and (not looks or f["look"].lower() in looks) and (not names or f["name"].lower() in names)]
    return file_things(todo, b, fams, {})


# ------------------------------------------------------------------ the judge of one thing
RULES = """You judge new game pictures that you did not make, for a game seen from above. The first picture is a sheet: each row is one side of the same thing,
%(label)s. DRAFT is the game's own drawing, which gives only the place, the size and the angle of view. Then OURS, twice when the game dyes a part of it: built
from wood, then from steel; MASK shows in red what takes the material and in green a bed's blanket. At the right it stands beside a human at 64 and at 32 pixels a cell,
which is how small the player sees it. The second picture shows finished things of the same look.
The thing was ordered as: %(what)s.
Its look is called %(look)s. Materials: %(Materials)s. Colours: %(Colours)s. Wear: %(Wear)s. Light: %(Light)s. Shapes: %(Shapes)s. It never has: %(Never)s.
%(dye)s
A new design is wanted: another shape than the draft is right. Give PASS or REDO. REDO only for one of these:
- a player would not know at once what thing it is, or could not say which look it has;
- it has something that the look never has, or it is the cosy, clean or plain version of a look that is meant to be nasty, sleek or of today's factory;
- a side is missing, cut off, holds a piece of its neighbour, or has a backdrop, a halo, a ground shadow or letters;
- a heavy drawn black outline all round it, or a flat cartoon or toy look;
- at 32 pixels a cell it is mud: no clear shape, or it sinks into the ground;
- its sides differ in design, colours or size, or a side shows another angle of view than its draft;
- the dye lies over a part that should keep its own colour, or misses a part of what it should cover; or a magenta or bright green stain is left.
A wish of your own that none of these lines names is no reason for REDO.
Answer with verdict, why (one sentence on what you saw) and fix (for REDO: one or two sentences that say what the next painting shows, as a state that is there; else empty)."""
ANSWER = {"type": "object", "required": ["verdict", "why", "fix"], "additionalProperties": False,
          "properties": {"verdict": {"enum": ["PASS", "REDO"]}, "why": {"type": "string"}, "fix": {"type": "string"}}}


def ask(text: str, pictures: list[Path], schema: dict, name: str) -> dict:
    """The judge's answer in the form of `schema`; RuntimeError when it gave none."""
    import picture_judge
    a = picture_judge.ask(text, pictures, name=name, schema=schema)
    m = re.search(r"\{.*\}", a, re.S)
    got = json.loads(m.group(0)) if m else {}
    if set(schema["required"]) - set(got):
        raise RuntimeError("the judge left out %s: %s" % (sorted(set(schema["required"]) - set(got)), str(a)[:300]))
    return dict(got, judge="%s %s" % (a.provider, a.model))


def board(f: dict, new: dict, out: Path) -> Path:
    """One row a side: the draft, ours in wood and in steel, the mask, and ours small beside a human."""
    import scale_panel
    from PIL import Image, ImageDraw
    sand, big, rows = (150, 128, 98), 330, []
    for p in f["pics"]:
        im, mask = new[p["key"]] or (None, None)
        dyed = [dye(im, mask, COLOUR[c]) for c in ("wood", "steel")] if mask else [im] if im else []
        tiles = [("DRAFT", Image.open(p["file"]).convert("RGBA"))] + [("OURS", s) for s in dyed] + ([("MASK", mask.convert("RGBA"))] if mask else [])
        row = Image.new("RGB", (4 * big + 620, big + 26), sand)
        d = ImageDraw.Draw(row)
        d.text((6, 4), "%s  %s  %s%s" % (f["look"], f["name"], _side(p["key"]), "" if im else "  MISSING"), fill=(0, 0, 0))
        for x, (name, s) in enumerate(tiles):
            k = big / max(s.size)
            s = s.resize((max(1, round(s.width * k)), max(1, round(s.height * k))), Image.LANCZOS)
            row.paste(s, (x * big, 24), s)
            d.text((x * big + 6, big + 10), name, fill=(0, 0, 0))
        x, w = 4 * big + 8, max(V.cells(p, f))
        for ppc in (64, 32) if dyed else ():
            man, mesh, _ = scale_panel.human_sprite(ppc)
            row.paste(man, (x, row.height - man.height - 4), man)
            k = w * ppc / max(dyed[0].size)
            s = dyed[0].resize((max(1, round(dyed[0].width * k)), max(1, round(dyed[0].height * k))), Image.LANCZOS)
            row.paste(s, (x + mesh, row.height - s.height - 4), s)
            x += mesh + s.width + 12
        rows.append(row)
    b = Image.new("RGB", (rows[0].width, sum(r.height + 6 for r in rows)), (90, 76, 58))
    for i, r in enumerate(rows):
        b.paste(r, (0, i * (r.height + 6)))
    b.save(out)
    return out


def missing(f: dict, dyed_part: str, new: dict) -> str:
    """What a program can see without a judge: '' or what the next painting must have."""
    if any(v is None for v in new.values()):
        return "every side of the thing is there, each whole in its own place."
    if dyed_part and min(share(im, m, 0) for im, m in new.values()) < .04:
        return "in every view this part is painted in bright pure magenta, with its light and shade: %s." % dyed_part
    if f["name"] in BEDS and min(share(im, m, 1) for im, m in new.values()) < .08:
        return "in every view the whole blanket is painted in bright pure green, with its light and shade."
    return ""


def judge_thing(name: str, rec: dict, f: dict, looks: dict, asker) -> dict | None:
    """The verdict on one drawn sheet; None while it waits for the painter. What came back is kept in <work>/painted whatever the verdict."""
    import state_dir
    from PIL import Image
    root = state_dir.require(state_dir.STATE_ROOT)
    at, pic = V.drawn(name, root)
    if at == "wait":
        return None
    if at == "failed":
        return dict(verdict="REFUSED", why="the image service's safety system refused the sheet; the refusal stands", fix="", judge="the image service") if V.refused_by_service(name, root) else \
            dict(verdict="REDO", why="the drawing failed", fix="", judge="the art queue")
    look = looks[f["look"]]
    what, dyed_part = look["things"][f["name"]]
    new = {k: (unmark(im, f["name"] in BEDS) if dyed_part else (im, None)) if im else None for k, im in V.cut(name, rec, pic).items()}
    for k, v in new.items():
        if v:
            to = painted(f, k)
            to.parent.mkdir(parents=True, exist_ok=True)
            v[0].save(to)
            if v[1]:
                v[1].save(mask_of(to))
    lack = missing(f, dyed_part, new)
    if lack:
        return dict(verdict="REDO", why="not there: " + lack, fix=lack, judge="the program")
    (WORK / "boards").mkdir(parents=True, exist_ok=True)
    strip = WORK / "boards" / (name + "_look.png")
    low = Image.open(WORK / "guides" / (name + ".png")).convert("RGBA").crop((0, TOP, *SHEET))
    ground = Image.new("RGB", low.size, (150, 128, 98))
    ground.paste(low, (0, 0), low)
    ground.save(strip)
    said = "The game dyes this part: %s.%s" % (dyed_part, " The blanket has a second dye of its own." if f["name"] in BEDS else "") if dyed_part else "The game dyes no part of it."
    return asker(RULES % dict(look, label=THINGS[f["name"]][0], what=what, look=f["look"], dye=said), [board(f, new, WORK / "boards" / (name + ".png")), strip], ANSWER, "a look of Baroque Basics")


# ------------------------------------------------------------------ the four rooms
W, H, C = 13, 10, 72        # a room in cells, walls included; pixels a cell
FLOOR = {"Scrapper": (118, 100, 80), "Industrial": (112, 104, 94), "Modern": (150, 140, 124), "Futuristic": (112, 116, 122)}
PLACES = [("Bed_south", 2, 2.6), ("EndTable_south", 3.2, 1.8), ("DoubleBed_south", 5, 2.6), ("Dresser_south", 7.6, 1.7), ("PlantPot", 10.1, 1.7), ("Table1x2c_north", 2, 5.6),
          ("DiningChair_east", 3.3, 5.2), ("DiningChair_south", 4.6, 5), ("Armchair_south", 6.2, 5.1), ("Shelf_south", 8.6, 5.1), ("ElectricStove_south", 3, 8), ("ElectricSmithy_south", 6.8, 8),
          ("ToolCabinet_north", 10.6, 8)]
BESIDE = [(GSS + "StandingLamp.png", 9.1, 1.7, 1.5), (GSS + "Battery_north.png", 11.3, 2.6, 2), (TANK, 10.9, 5.4, 2)]      # what we had before
SMALL = "The furniture and the machines are new. The standing lamp, the battery and the tank are older pictures. Floors and walls are flat colour: they get no look."


def rooms(out: Path) -> Path:
    """The four rooms, each with its twelve things; the names of what did not pass stand under the room."""
    from PIL import Image, ImageDraw, ImageFont
    fams, b = things(), V.book()
    font, small = (ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf" % n, s) for n, s in (("-Bold", 30), ("", 17)))
    sheet = Image.new("RGB", (2 * W * C + 60, 2 * (H * C + 80) + 90), (28, 28, 30))
    sd = ImageDraw.Draw(sheet)
    sd.text((20, 12), "Baroque Basics: one room in each look", font=font, fill=(255, 255, 255))
    sd.text((20, 54), SMALL, font=small, fill=(220, 220, 220))
    for i, look in enumerate(LOOKS):
        room = Image.new("RGBA", (W * C, H * C), (58, 54, 50, 255))
        d = ImageDraw.Draw(room)
        for x in range(1, W - 1):
            for y in range(1, H - 1):
                d.rectangle((x * C, y * C, x * C + C, y * C + C), fill=FLOOR[look], outline=tuple(v - 10 for v in FLOOR[look]))

        def put(im, cx, cy, cells):
            k = cells * C / max(im.size)
            im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
            room.alpha_composite(im, (max(0, round(cx * C - im.width / 2)), max(0, round(cy * C - im.height / 2))))
        for path, cx, cy, cells in BESIDE:
            put(Image.open(ROOT / path.replace("%s", look)).convert("RGBA"), cx, cy, cells)
        for name, cx, cy in PLACES:
            f = fams["%s_%s" % (look.lower(), name.split("_")[0].lower())]
            p = next(p for p in f["pics"] if p["key"].endswith("/" + name))
            put(shown(f, p["key"]), cx, cy, max(V.cells(p, f)))
        ox, oy = 20 + (i % 2) * (W * C + 20), 90 + (i // 2) * (H * C + 80)
        bad = [THINGS[t][0] for t in not_passed(fams, b, look)]
        sd.text((ox, oy), look, font=font, fill=(240, 240, 240))
        sd.text((ox + 230, oy + 10), "still without a pass: " + (", ".join(bad) if len(bad) < 4 else "%d of the twelve things" % len(bad)) if bad else "", font=small, fill=(255, 200, 0))
        sheet.paste(room, (ox, oy + 42), room)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def not_passed(fams: dict, b: dict, look: str) -> list[str]:
    return [f["name"] for i, f in fams.items() if f["look"] == look and (b["things"].get(i) or {}).get("verdict") != "PASS"]


ROOM_RULES = """The picture shows four rooms of a game that is seen from above, each furnished in one look. You made none of it. The player who ordered it said: "I LOVE the
sandstone/patina look of that workbench for industrial. The scrapper version should be nastier, the modern one should look like you can see it in a modern day factory, and the
futuristic one should look sleek and cyberpunk. Each of these looks should have their own furniture too. The modern one should look like things you could find in a living room."
%s
The standing lamp, the battery and the tank in each room are older pictures and are not judged.
Name every thing that must be painted again before he looks: it looks broken, wrongly coloured, out of scale or cut; or it does not belong to its room's look; or its room and another
room show the same design. A thing that is merely not your taste is not named. Names of things: %s.
Answer with redo (one entry a thing: look, thing, fix = one or two sentences that say what the next painting shows, as a state that is there; an empty list when all may be shown) and
say (two or three sentences: how well each room holds together and whether the four tell apart at a glance)."""
ROOM_ANSWER = {"type": "object", "required": ["redo", "say"], "additionalProperties": False, "properties": {"say": {"type": "string"}, "redo": {"type": "array", "items": {
    "type": "object", "required": ["look", "thing", "fix"], "additionalProperties": False, "properties": {"look": {"enum": list(LOOKS)}, "thing": {"enum": list(THINGS)}, "fix": {"type": "string"}}}}}}


def tell(text: str) -> None:
    import detached_helper
    detached_helper.conductor_line(text, time.time(), head="NEEDS CONDUCTOR")


def tick(judges: int = 4, asker=ask, teller=tell) -> dict:
    import vanilla_hold
    from builder_wishes import rounds
    b, res = V.book(), dict(passed=0, refused=0, unjudged=0, waiting=0, ordered_again=0)
    if not b["things"]:
        return dict(res, says="nothing is ordered")
    fams, looks, most = things(), page(), rounds()
    todo = [n for n, r in b["sheets"].items() if not r["judged"]]
    with ThreadPoolExecutor(judges) as pool:
        for n, job in [(n, pool.submit(judge_thing, n, b["sheets"][n], fams[b["sheets"][n]["thing"]], looks, asker)) for n in todo]:
            try:
                got = job.result()
            except Exception as e:  # noqa: BLE001 - no verdict: the next tick asks again
                res["unjudged"] += 1
                print("NOT JUDGED %s: %s: %s" % (n, type(e).__name__, str(e)[:300]), file=sys.stderr)
                continue
            if got is None:
                res["waiting"] += 1
                continue
            b["sheets"][n].update(judged=True, said=got)
            b["things"][b["sheets"][n]["thing"]].update({k: got[k] for k in ("verdict", "why", "fix", "judge")})
            res["passed" if got["verdict"] == "PASS" else "refused"] += 1
            V.keep(b)

    def again(ids) -> int:
        ids = [i for i in ids if b["things"][i]["verdict"] == "REDO" and b["things"][i]["rounds"] < most]
        held = vanilla_hold.why() if ids else None
        if held:                    # they stay REDO in the book, so the first tick after the lift orders them
            res["says"] = "%d thing(s) wait to be drawn again: %s" % (len(ids), held)
            return 0
        return file_things([fams[i] for i in ids], b, fams, {i: b["things"][i]["fix"] for i in ids})
    res["ordered_again"] = again(b["things"])
    if "says" in res or any(t["verdict"] is None for t in b["things"].values()) or len(b["things"]) < len(fams):
        return res
    state = "%s" % sorted((i, t["sheet"], t["verdict"]) for i, t in b["things"].items())
    if (b.get("rooms") or {}).get("state") == state:
        return dict(res, says="the sheet of the four rooms is told already: %s" % b["rooms"]["sheet"])
    out = rooms(WORK.parent.parent / "art" / ("baroque-basics-four-rooms-" + time.strftime("%Y-%m-%d")) / "rooms_in_four_looks.png")
    try:
        got = asker(ROOM_RULES % ("\n".join("%s: %s. It never has: %s." % (k, looks[k]["Shapes"], looks[k]["Never"]) for k in LOOKS), ", ".join(THINGS)), [out], ROOM_ANSWER, "the four rooms of Baroque Basics")
    except Exception as e:  # noqa: BLE001 - no verdict: the next tick asks again
        print("NOT JUDGED the four rooms: %s: %s" % (type(e).__name__, str(e)[:300]), file=sys.stderr)
        return dict(res, unjudged=res["unjudged"] + 1)
    named = {"%s_%s" % (x["look"].lower(), x["thing"].lower()): x["fix"] for x in got["redo"]}
    for i, fix in named.items():
        if b["things"][i]["verdict"] != "REFUSED":
            b["things"][i].update(verdict="REDO", why="the judge of the four rooms: " + fix, fix=fix, judge=got["judge"])
    V.keep(b)
    n = again(named)
    if "says" in res:
        return res
    if n:
        return dict(res, ordered_again=res["ordered_again"] + n, says="the judge of the four rooms sent %d thing(s) back" % n)
    bad = ["%s %s (%s)" % (k, x, b["things"]["%s_%s" % (k.lower(), x.lower())]["why"][:160]) for k in LOOKS for x in not_passed(fams, b, k)]
    if named:
        rooms(out)              # the names under the rooms are those of now
    teller("The four rooms of Baroque Basics are painted and judged; the user asked for this look on 2026-12-31. Show the user %s (open_front.py). The judge said: %s Without a pass after %d rounds: %s." % (
        out, got["say"], most, "; ".join(bad) or "none"))
    state = "%s" % sorted((i, t["sheet"], t["verdict"]) for i, t in b["things"].items())
    b["rooms"] = dict(state=state, sheet=str(out), say=got["say"], judge=got["judge"], at=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    V.keep(b)
    return dict(res, says="told the Conductor: %s" % out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("order"); p.add_argument("only", nargs="*")
    p = sub.add_parser("tick"); p.add_argument("--judges", type=int, default=4)
    sub.add_parser("state")
    p = sub.add_parser("words"); p.add_argument("look", choices=LOOKS); p.add_argument("thing", choices=list(THINGS))
    p = sub.add_parser("rooms"); p.add_argument("out", type=Path)
    a = ap.parse_args(argv)
    WORK.mkdir(parents=True, exist_ok=True)
    if a.cmd == "words":
        print(words(things()["%s_%s" % (a.look.lower(), a.thing.lower())], page()[a.look]))
    if a.cmd == "rooms":
        print(rooms(a.out))
    if a.cmd in ("order", "tick"):
        with V.alone():
            print("%d sheet(s) filed" % order(a.only) if a.cmd == "order" else json.dumps(tick(a.judges)))
    if a.cmd == "state":
        b = V.book()
        for i, f in things().items():
            t = b["things"].get(i)
            print("%-11s %-15s %d side(s)  %s" % (f["look"], f["name"], len(f["pics"]), "round %d  %s  %s" % (t["rounds"], t["verdict"] or "with the painter", (t.get("why") or "")[:120]) if t else "not ordered"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
