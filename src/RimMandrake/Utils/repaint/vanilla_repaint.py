#!/usr/bin/env python3
"""vanilla_repaint.py: the base game's own pictures (Core and the five expansions), painted again in our hand, through the art queue.

The user, Dec 30 2026: "We will absolutely be repainting all of vanilla for our total conversion".

    vanilla_repaint.py census                     read the game's defs and pictures again into <work>/census.json
    vanilla_repaint.py list [--tier N]            every thing that this program would paint, in its order, with its state
    vanilla_repaint.py order --sheets N [THING..] file the next N guide sheets (a family of pictures never splits over two)
    vanilla_repaint.py judge                      cut, fit and judge what is drawn; a refused thing is ordered again with the judge's words
    vanilla_repaint.py state                      counts
    vanilla_repaint.py look OUT.png [THING..]     passed things on one sheet, the game's picture beside ours, in the colour of a material

A FAMILY is one picture path of the game with all its pictures: the sides of a bench, the three sizes of a stack. A guide SHEET holds one to six
pictures of the game (twelve small signs), each in its own place of a grid; the painter paints over them, so the outline, the size and the parts stay
and the game's tint masks still fit. Three sides painted at once by one hand agree in colour and parts, and one drawing gives up to twelve pictures.
`judge` cuts the sheet, lays each picture back on the place of the game's own, and has picture_judge.py (never the painter) compare them.
Passed pictures lie in <work>/passed/<the game's texture path>.png with the game's mask beside them. This program installs nothing:
repaint_mod.py makes the mod src/RimMandrake/Repaint (a part of Baroque Basics) from that folder.
Page: design/specs/2026-12-30-vanilla-repaint/boundary.md.

Left out: doors (his decision of Dec 30 2026 is open), walls and all that joins (linked atlases), living beasts ("No vanilla beasts in Utinni
scenario"), clothes (done: Utils/clothes), effects, marks on the floor, and each path that one of our mods already ships.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import math
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
UTILS = HERE.parent
for _p in ("artpipe", "art", "clothes", "", "../rimflow"):
    sys.path.append(str(UTILS / _p))

ITEM = "RIMMANDRAKE_FILL_THE_CODEX_ART_QUEUE_BEFORE_ITS_REFILL"
WORK = Path(os.environ.get("RM_REPAINT_WORK") or Path(os.environ.get("RM_DATA_ROOT") or "/mnt/d/ClaudeWork/rimmandrake") / "vanilla_repaint")
SHEET, FILL = (1536, 1024), 0.84
STUFFS = {"wood": (133, 97, 67), "steel": (102, 102, 105), "granite": (105, 95, 97)}
SKIP = re.compile(r"Spot$|^Snowman|Marriage|^Unfinished|^Mineable|^PowerSwitch$|^Frame|Blueprint|Skyfaller|Incoming|Leaving|^DropPod|^ActiveDropPod|Egg.*ertilized|"
                  r"^MeteoriteCrater|^Corpse|Cocoon|FirefoamPuff|^Plant_Rat|Shadow|Monument|^ChristmasTree")
LINKS = ("", "None")
OUR_PLANTS = {"Plant_Brambles", "Plant_Bush", "Plant_HealrootWild", "Plant_Healroot", "Plant_Ripthorn", "Plant_ShrubLow", "Plant_Berry", "Plant_Reeds", "Plant_Grass",
              "Plant_GrayGrass", "Plant_TallGrass", "Plant_TreeDrago", "Plant_Agave", "Plant_Dandelion", "Plant_PincushionCactus", "Plant_MagmaCactus",
              "Plant_Toxipotato", "Plant_TreePolux", "Plant_Ambrosia", "Plant_TreePalm"}      # the biomes of ours that keep a plant of the game (2026-12-30)
CROPS = {"Plant_Rice", "Plant_Potato", "Plant_Corn", "Plant_Strawberry", "Plant_Haygrass", "Plant_Cotton", "Plant_Devilstrand", "Plant_Hops", "Plant_Smokeleaf",
         "Plant_Psychoid", "Plant_TreeCocoa", "Plant_Tinctoria", "BurnedTree", "ChoppedStump", "SmashedStump", "Plant_SaguaroCactus"}


# ------------------------------------------------------------------ what there is
def read_game() -> list[dict]:
    import census
    import time_budget
    idx, ours = census.picture_index(), {re.sub(r".*Textures/", "", p)[:-4].lower() for p in subprocess.run(
        ["git", "-C", str(HERE), "ls-files", "--full-name", ":/src/*/Textures/*.png"], capture_output=True, text=True, check=True, timeout=time_budget.CALL_S).stdout.splitlines()
                                       if not p.startswith("src/RimMandrake/Repaint/")}       # the mod that ships these paintings keeps nothing from being painted
    if len(ours) < 1000:
        raise RuntimeError("git names only %d pictures of ours: that is not this repository" % len(ours))
    txt = lambda e, t: (e.findtext(t) or "").strip()
    fams: dict[str, dict] = {}
    for pack, d in census.load_defs({"ThingDef"}):
        g = d.find("graphicData")
        p = txt(d, "graphicData/texPath").lower()
        if g is None or not p:
            continue
        stem = re.escape(p)
        pics = sorted(k for k in idx if k == p or k.startswith(p + "/") and "/" not in k[len(p) + 1:]
                      or re.fullmatch(stem + r"_?(north|south|east|west|[a-z]|\d+)m?", k))
        mask_of = {o: k for k in pics for o in (k[:-2] if k.endswith("_m") else k[:-1],) if k.endswith("m") and o in pics}      # bed_southm; hoopstonering_m
        r = fams.setdefault(p, dict(path=p, names=[], pack=pack, pics=[], stuff=False, colours=[], ours=False, plant=False, apparel=False, link="", weapon=False))
        r["names"].append(txt(d, "defName"))
        r["ours"] |= any(k in ours for k in pics)
        r["stuff"] |= bool(d.findall("stuffCategories/li"))
        c = [float(v) for v in re.findall(r"[\d.]+", txt(g, "color"))[:3]]
        if len(c) == 3:
            c = [v * 255 for v in c] if max(c) <= 1 else c
            r["colours"].append([round(v) for v in c])
        r["plant"] |= d.find("plant") is not None
        r["apparel"] |= d.find("apparel") is not None
        r["weapon"] |= bool(d.findall("weaponTags/li"))
        r["link"] = r["link"] or txt(g, "linkType").replace("None", "")
        if len(r["names"]) == 1:
            ds = [float(v) for v in re.findall(r"[\d.]+", txt(g, "drawSize"))] or [1.0]
            grow = [float(v) for v in re.findall(r"[\d.]+", txt(d, "plant/visualSizeRange"))]
            r.update(label=txt(d, "label"), desc=re.sub(r"\s+", " ", txt(d, "description").replace("\\n", " ")), cat=txt(d, "category"), cls=txt(d, "thingClass"),
                     gc=txt(g, "graphicClass"), shader=txt(g, "shaderType"), draw=[ds[0], ds[-1]], grown=grow[-1] if grow else None, desig=txt(d, "designationCategory"),
                     tcat=[x.text for x in d.findall("thingCategories/li")],
                     pics=[dict(key=k, file=idx[k], mask=idx[mask_of[k]] if k in mask_of else None) for k in pics if k not in mask_of.values()])
    more(fams, census, idx, ours, txt)
    signs(fams, idx, ours)
    return list(fams.values())


ICONS = {"GeneDef": ["iconPath"], "XenotypeDef": ["iconPath"], "AbilityDef": ["iconPath"], "WorldObjectDef": ["expandingIconTexture"], "FactionDef": ["factionIconPath"]}
SIGNS = re.compile(r"ui/(commands|designators|icons/(rituals|workmode|animal|colonistbar|hostilityresponse|medical|thingcategories|trainables|learning|drugpolicy|animaltrainingicons|pregnancyapproaches)|"
                   r"buttons/mainbuttons)/|world/worldobjects/")
NO_SIGN = re.compile(r"_m$|carried(pawn|thing)$|selectshelf$|_bottom$|_top$|atlas|line|ring|path|/sky|orbit|debris|_mask", re.I)
REAL_FAITHS = re.compile(r"Christian|Islamic|Buddhist|Hindu", re.I)
NO_GROUND = re.compile(r"Ramp|/Marsh$|Lava|Flesh|GrayFloor|Underwall|MindbendCarpet", re.I)       # water and lava move by a shader of their own


def more(fams: dict, census, idx: dict, ours: set, txt) -> None:
    """What is no ThingDef: the machines of the Forgotten Arsenal ("Mechanoids are absolutely ON"), the looks of furniture, the floors and grounds."""
    defs = census.load_defs({"ThingDef", "ThingStyleDef", "StyleCategoryDef", "TerrainDef", "PawnKindDef", "HairDef", "BeardDef", *ICONS})
    things = {txt(d, "defName"): d for _, d in defs if d.tag == "ThingDef"}
    style_of = {txt(li, "styleDef"): (txt(li, "thingDef"), txt(d, "label")) for _, d in defs if d.tag == "StyleCategoryDef" for li in d.findall("thingDefStyles/li")}

    def add(path, name, kind, pack, label, desc, draw, stuff=False, colours=(), shader="", gc=""):
        p = path.lower()
        pics = sorted(k for k in idx if k == p or k.startswith(p + "/") and "/" not in k[len(p) + 1:] or re.fullmatch(re.escape(p) + r"_?(north|south|east|west|[a-z]|\d+)m?", k))
        if kind == "ground":
            pics = [k for k in pics if k == p]
        mask_of = {o: k for k in pics for o in (k[:-2] if k.endswith("_m") else k[:-1],) if k.endswith("m") and o in pics}
        pics = [dict(key=k, file=idx[k], mask=idx[mask_of[k]] if k in mask_of else None) for k in pics if k not in mask_of.values()]
        if p not in fams and pics:
            fams[p] = dict(path=p, names=[name], pack=pack, stuff=stuff, colours=list(colours), ours=any(k["key"] in ours for k in pics), plant=False, apparel=False, link="", weapon=False,
                           label=label, desc=re.sub(r"\s+", " ", desc), cat=kind, cls="", gc=gc, shader=shader, draw=draw, grown=None, desig="", tcat=[], pics=pics)

    for pack, d in defs:
        nums = lambda e, t: [float(v) for v in re.findall(r"[\d.]+", txt(e, t))]
        if d.tag in ("HairDef", "BeardDef"):
            if txt(d, "texPath"):
                add(txt(d, "texPath"), txt(d, "defName"), "Hair", pack, "%s \"%s\"" % ("a hair style called" if d.tag == "HairDef" else "a beard called", txt(d, "label")), "", [1.5, 1.5], stuff=True, gc="Graphic_Multi")
        elif d.tag in ICONS:
            for t in ICONS[d.tag]:
                if txt(d, t) and not REAL_FAITHS.search(txt(d, t)):
                    add(txt(d, t), txt(d, "defName"), "Icon", pack, "the sign of %s" % (txt(d, "label") or txt(d, "defName")), txt(d, "description"), [1.0, 1.0], stuff=d.tag in ("WorldObjectDef", "FactionDef"))
        elif d.tag == "PawnKindDef":
            for li in d.findall("lifeStages/li"):
                p, race = txt(li, "bodyGraphicData/texPath"), things.get(txt(d, "race"))
                if race is not None and "/Animal/" not in p and "/Humanlike/" not in p and not ("/Mechanoid/" in p or "/Drone/" in p) and p:
                    ds = nums(li, "bodyGraphicData/drawSize") or [1.0]
                    add(p, txt(d, "defName"), "Entity", pack, txt(d, "label") or txt(d, "defName"), txt(race, "description"), [ds[0], ds[-1]], gc="Graphic_Multi")
                if "/Mechanoid/" in p or "/Drone/" in p:
                    ds = nums(li, "bodyGraphicData/drawSize") or [1.0]
                    old = p.endswith("Ancient") or (p + "Clean_south").lower() in idx
                    add(p, txt(d, "defName"), "Machine", pack, (txt(d, "label") or txt(d, "defName")) + (", old and worn out" if old else ""),
                        txt(race, "description") if race is not None else "", [ds[0], ds[-1]], shader=txt(li, "bodyGraphicData/shaderType"), gc="Graphic_Multi")
        elif d.tag == "ThingStyleDef" and txt(d, "graphicData/texPath") and not txt(d, "wornGraphicPath"):
            n, p = txt(d, "defName"), txt(d, "graphicData/texPath")
            of, look = style_of.get(n, ("", ""))
            base = things.get(of)
            if base is None or REAL_FAITHS.search(n + p) or base.find("apparel") is not None or "Door" in of or "Atlas" in p or txt(base, "graphicData/linkType") not in LINKS:
                continue
            ds = nums(d, "graphicData/drawSize") or nums(base, "graphicData/drawSize") or [1.0]
            add(p, n, "Style", pack, "%s in the %s style" % (txt(base, "label"), look or n.split("_")[0]), txt(base, "description"), [ds[0], ds[-1]], bool(base.findall("stuffCategories/li")),
                shader=txt(d, "graphicData/shaderType"), gc=txt(d, "graphicData/graphicClass"))
        elif d.tag == "TerrainDef" and txt(d, "texturePath") and not NO_GROUND.search(txt(d, "texturePath")):
            c = nums(d, "color")[:3]
            add(txt(d, "texturePath"), txt(d, "defName"), "ground", pack, txt(d, "label"), txt(d, "description"), [16.0, 16.0],
                colours=[[round(v * 255) if max(c) <= 1 else round(v) for v in c]] if len(c) == 3 else [])


KINDS = {"Machine": 1, "ground": 2, "Hair": 2, "Icon": 4, "Style": 5, "Entity": 5, "Donor": 1}


def signs(fams: dict, idx: dict, ours: set) -> None:
    """The pictures of the game's buttons and of its map of the planet: the code names them by their path, no def does."""
    for k in sorted(idx):
        if SIGNS.match(k) and k not in fams and not NO_SIGN.search(k):
            from_, name = "the planet map" if k.startswith("world/") else "a button", re.sub(r"(?<=[a-z])(?=[A-Z])|_", " ", Path(idx[k]).stem)
            fams[k] = dict(path=k, names=[Path(idx[k]).stem], pack="Core", stuff=False, colours=[], ours=k in ours, plant=False, apparel=False, link="", weapon=False, label='the sign of %s "%s"' % (from_, name),
                           desc="", cat="Icon", cls="", gc="", shader="", draw=[1.0, 1.0], grown=None, desig="", tcat=[], pics=[dict(key=k, file=idx[k], mask=None)])


def tier(f: dict) -> int | None:
    """0 = seen most. None: not painted here."""
    n = f["names"][0]
    if f["ours"] or f["apparel"] or not f["pics"] or f["link"] or "Door" in f["cls"] or any("Door" in x for x in f["names"]) or any(SKIP.search(x) for x in f["names"][:1]):
        return None
    if f["cat"] in KINDS:
        return KINDS[f["cat"]]
    if f["cat"] not in ("Item", "Building", "Plant", "Filth") or f["path"].startswith(("things/mote", "things/special/fire", "ui/", "things/pawn")):
        return None
    if f["cat"] == "Filth":
        return 1 if "rubble" in f["path"] or n in ("Filth_Trash", "Filth_MachineBits", "Filth_ScatteredDocuments") else 5 if f["pack"] == "Core" else None
    core = f["pack"] == "Core"
    if f["cat"] == "Plant":
        return 1 if n in OUR_PLANTS else 3 if n in CROPS else None
    if f["cat"] == "Item":
        if any(c.startswith("BodyParts") for c in f["tcat"]):
            return 5
        if f["weapon"] or f["cls"] == "" and "weapon" in f["path"]:
            return 4 if core else 6
        return 0 if core else 4
    if n.startswith("Ancient") or "ancient" in f["path"] or "ruins" in f["path"]:
        return 2 if core else 3
    if f["desig"]:
        return 0 if core else 3
    return 3 if core else 5


def read_census() -> list[dict]:
    """The game's families, then those of extra.json: pictures of ours that still show a donor's drawing, in the same form (cat "Donor")."""
    p = WORK / "census.json"
    if not p.is_file():
        raise SystemExit("no census: run vanilla_repaint.py census")
    extra = WORK / "extra.json"
    return json.loads(p.read_text()) + (json.loads(extra.read_text()) if extra.is_file() else [])


def families() -> list[dict]:
    out = []
    for n, f in enumerate(read_census()):
        t = tier(f)
        if t is not None:
            out.append(dict(f, tier=t, at=n, id=re.sub(r"[^a-z0-9]+", "_", f["path"].replace("things/", "", 1))))
    return sorted(out, key=lambda f: (f["tier"], f["cat"], f["at"]))


# ------------------------------------------------------------------ the book: what was ordered and judged
@contextlib.contextmanager
def alone():
    """One writer of the book at a time: an order waits for a judging round and the other way round."""
    with (WORK / ".book.lock").open("w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def book() -> dict:
    p = WORK / "book.json"
    return json.loads(p.read_text()) if p.is_file() else {"sheets": {}, "things": {}}


def keep(b: dict) -> None:
    t = WORK / "book.json.tmp"
    t.write_text(json.dumps(b, indent=1, sort_keys=True))
    t.replace(WORK / "book.json")


# ------------------------------------------------------------------ the guide sheet
def cells(pic: dict, f: dict) -> tuple[float, float]:
    """How many cells one picture covers in the game. A side view of a wide thing is drawn turned: 3.5 x 1.5 becomes 1.5 x 3.5."""
    from PIL import Image
    w, h = f["draw"]
    if f["plant"]:
        w = h = (f.get("grown") or 1.0) * w
    with Image.open(pic["file"]) as im:
        shape = im.width / im.height
    if pic["key"].endswith(("_east", "_west")) and abs(shape - h / w) < abs(shape - w / h):
        w, h = h, w
    return w, h


def grid(n: int, big: bool) -> tuple[int, int]:
    if n == 1:
        return 1, 1
    if n == 2:
        return 2, 1
    return (3, 1) if n == 3 and big else (3, 2) if n <= 6 else (4, 3)


def _box(im):
    return im.getchannel("A").point(lambda v: 255 if v > 30 else 0).getbbox()


def pack(fams: list[dict]) -> list[list[tuple[dict, list[dict]]]]:
    """Families onto sheets of at most six pictures, or twelve small signs. A family of more than six comes on several sheets, each alone."""
    out, open_ = [], {}
    for f in fams:
        big = f["cat"] == "ground" or max(f["draw"]) > 4 or f["plant"] and (f.get("grown") or 1) > 2.2
        parts = [f["pics"][i:i + 6] for i in range(0, len(f["pics"]), 6)]
        for part in parts:
            if big or len(part) > 3 or len(parts) > 1:
                out.append([(f, part)])
                continue
            k = (f["tier"], f["cat"], bool(f["plant"]))
            if k in open_ and sum(len(p) for _, p in open_[k]) + len(part) <= (12 if f["cat"] == "Icon" else 6):
                open_[k].append((f, part))
            else:
                open_[k] = [(f, part)]
                out.append(open_[k])
    return out


def lay(sheet: list[tuple[dict, list[dict]]], out: Path) -> list[dict]:
    """Draw the guide; -> the place of each picture: {thing, key, cell: [x, y, w, h], box: where the game's subject lies on the sheet}."""
    from PIL import Image
    flat = [(f, p) for f, part in sheet for p in part]
    big = any(max(f["draw"]) > 4 for f, _ in sheet) or any(max(cells(p, f)) > 2.5 for f, p in flat)
    cols, rows_ = grid(len(flat), big and len(flat) <= 3)
    size = (1024, 1024) if len(flat) == 1 else SHEET
    cw, ch = size[0] // cols, size[1] // rows_
    board, places = Image.new("RGBA", size, (0, 0, 0, 0)), []
    if flat[0][0]["cat"] == "ground":
        Image.open(flat[0][1]["file"]).convert("RGB").resize(size, Image.LANCZOS).save(out)
        return [dict(thing=flat[0][0]["id"], key=flat[0][1]["key"], cell=[0, 0, *size], box=[0, 0, *size])]
    ims = [Image.open(p["file"]).convert("RGBA") for _, p in flat]
    boxes = [_box(i) or (0, 0, *i.size) for i in ims]
    scale = {}
    for (f, p), im, b in zip(flat, ims, boxes):         # one scale for a whole family, so that its sides agree in size
        per = max(cells(p, f)) / max(im.size)
        w, h = (b[2] - b[0]) * per, (b[3] - b[1]) * per
        scale[f["id"]] = min(scale.get(f["id"], 1e9), cw * FILL / w, ch * FILL / h)
    for i, ((f, p), im, b) in enumerate(zip(flat, ims, boxes)):
        k = scale[f["id"]] * max(cells(p, f)) / max(im.size)
        s = im.crop(b)
        s = s.resize((max(1, round(s.width * k)), max(1, round(s.height * k))), Image.LANCZOS)
        cx, cy = (i % cols) * cw, (i // cols) * ch
        x, y = cx + (cw - s.width) // 2, cy + (ch - s.height) // 2
        board.alpha_composite(s, (x, y))
        places.append(dict(thing=f["id"], key=p["key"], cell=[cx, cy, cw, ch], box=[x, y, x + s.width, y + s.height]))
    board.save(out)
    return places


# ------------------------------------------------------------------ the words
SIDES = {"south": "seen from the front", "east": "its right side view", "west": "its left side view", "north": "seen from behind"}
HEAD = ("This guide sheet shows pictures from a video game that is seen from high above at a steep angle, each alone in its own place{grid}. They are flat cartoon drawings with thick dark "
        "lines round every part. Paint over each one, so that it becomes a true painting of the same thing by one fine painter. ")
HAND = ("Broad matte planes, soft visible brushstrokes that follow the form, real materials with their weight, wear and small dents, soft light from the upper left, soft deep shade where one part "
        "lies over another. The drawn dark lines of the guide are only a drawing aid and are gone in the painting: an edge is the material turning away from the light, a little darker. True and "
        "serious, like a prop in a good adventure film on a harsh dusty desert world where things are used for decades and mended, never a cartoon and never cute. The parts that tell what it is "
        "are large and clear, because the player sees it very small. ")
KEEP = ("Each painting keeps the outline, the size, the parts and the angle of view of its drawing and stays at exactly the same place of the sheet; the empty space between them stays empty. "
        "A gap or an opening of the drawing that is empty stays empty in every view. Light parts stay light and dark parts dark, so that each thing stands out from brown ground. "
        "Fully transparent background, no ground, no shadow on the ground, no text, no letters, no numbers.")
PLANT = ("The words in quotation marks say what a plant looks like; they count for more than the drawing. ")


SIGN = ("They are small signs for the buttons of the game, shown as small as 24 pixels: each stays one simple bold shape with the same meaning, a thing made or seen in the real world, light "
        "enough to stand out from a dark button. ")
HAIR = ("They are heads of hair and beards alone, without the head that wears them: each side keeps the outline of its drawing to the point, so that it fits the face, and the hair falls in "
        "broad clear locks with depth between them. ")
DYED = ("It is painted in plain light neutral greys, almost white in the light, because the game dyes it later. ")
GROUND = ("This is a square ground texture of a video game, seen straight down from above; one person would stand on a sixteenth of its width. It is a flat simple drawing. Paint over it, so that it "
          "becomes a true painting of the same ground by one fine painter: {name}{text}. ")
GROUND_KEEP = ("Real material with its grain, wear and small breaks, soft visible brushstrokes, broad quiet planes, matte, muted, flat even light without any direction, low contrast, so that things "
               "that stand on it stay clear. Slabs, planks, tiles and joints keep their size, their number and their exact places; a natural ground keeps the size of its grains and patches. The detail is "
               "spread evenly and every part of the square is alike. The picture is opaque, fills the whole square to every edge, and repeats without a seam: its left edge runs on into its right edge and "
               "its top into its bottom. No single mark that the eye would find again, no object, no shadow, no text.")


def _side(key: str, n: int, f: dict) -> str:
    end = key.rsplit("_", 1)[-1]
    if end in SIDES:
        return SIDES[end]
    if n == 1:
        return ""
    return {"Graphic_StackCount": "one step of its pile, as large a pile as the drawing shows", "Graphic_MealVariants": "one serving, as in the drawing"}.get(f["gc"], "another one of the same kind")


def tint(f: dict) -> str:
    """'' = keeps its own colours; 'all' = the game multiplies the whole picture; 'mask' = only where the mask says."""
    if any(p["mask"] for p in f["pics"]) and f["shader"].startswith("CutoutComplex"):
        return "mask" if f["stuff"] or f["colours"] else ""
    return "all" if f["stuff"] or any(max(c) - min(c) > 12 or max(c) < 235 for c in f["colours"]) else ""


def words(sheet: list[tuple[dict, list[dict]]], fixes: dict) -> str:
    if sheet[0][0]["cat"] == "ground":
        f = sheet[0][0]
        return GROUND.format(name=f["label"], text=" (%s)" % f["desc"][:300] if f["desc"] else "") + (DYED if tint(f) else "It keeps its own colours, a little more earthy and true. ") + (
            "This time: %s " % fixes[f["id"]].strip() if fixes.get(f["id"]) else "") + GROUND_KEEP
    n = sum(len(p) for _, p in sheet)
    cols = 1 if n == 1 else 2 if n == 2 else 3 if n <= 6 else 4
    out, i = [], 0
    for f, part in sheet:
        at = "Picture %d" % (i + 1) if len(part) == 1 else "Pictures %d to %d" % (i + 1, i + len(part))
        sides = [_side(p["key"], len(part), f) for p in part]
        s = "%s: %s" % (at, f["label"] or f["names"][0])
        if any(sides):
            s += ", " + ("; ".join(sides) if len(set(sides)) > 1 else "each " + sides[0] if len(part) > 1 else sides[0])
        first = f["desc"] if f["plant"] else re.split(r"(?<=[.!?]) ", f["desc"])[0][:220]
        s += (" (\"%s\")" if f["plant"] else " (%s)") % first.strip() if first else ""
        s = s.rstrip(".") + ". "
        t = tint(f)
        if t == "all":
            s += ("All of it is painted in plain light neutral greys, almost white in the light, with full rich shade in the folds and gaps, because the game dyes it later with the colour of its "
                  "material, which may be wood, stone or metal: its form tells what it is, never a colour. ")
        elif t == "mask":
            s += ("Its parts that are pale neutral grey in the guide stay plain light neutral grey, almost white in the light, because the game dyes them later with the colour of the material; its "
                  "other parts keep their own colours. ")
        else:
            s += "It keeps its own colours, a little more earthy and true. "
        if fixes.get(f["id"]):
            s += "This time: %s " % fixes[f["id"]].strip()
        out.append(s)
        i += len(part)
    where = "" if n == 1 else ", in rows from left to right, %d in a row" % cols
    kind = sheet[0][0]["cat"]
    return HEAD.format(grid=where) + {"Icon": SIGN, "Hair": HAIR}.get(kind, "") + "".join(out) + (PLANT if any(f["plant"] for f, _ in sheet) else "") + HAND + KEEP


# ------------------------------------------------------------------ orders
def file_sheets(sheets: list, b: dict, fixes: dict, priority: int) -> int:
    import state_dir
    import vanilla_hold
    vanilla_hold.refuse()
    from builder_wishes import file_rows
    (WORK / "guides").mkdir(parents=True, exist_ok=True)
    rows, taken = [], len(b["sheets"])
    for sheet in sheets:
        taken += 1
        name = "vrp_%04d_%s" % (taken, sheet[0][0]["id"][-40:].strip("_"))
        guide = WORK / "guides" / (name + ".png")
        places = lay(sheet, guide)
        size = [1024, 1024] if len(places) == 1 else list(SHEET)
        b["sheets"][name] = dict(places=places, size=size, at=time.strftime("%Y-%m-%dT%H:%M:%S%z"), judged=False)
        for f, _ in sheet:
            t = b["things"].setdefault(f["id"], dict(rounds=0, sheets=[], verdict=None))
            if name not in t["sheets"]:
                t["sheets"].append(name)
        rows.append(dict(id=name, rimflow_item_id=ITEM, prompt=words(sheet, fixes), canvas_w=size[0], canvas_h=size[1], reference=str(guide), background="opaque" if sheet[0][0]["cat"] == "ground" else "transparent", biome_neutral=True,
                         drawsize=8 if sheet[0][0]["cat"] == "ground" else max(max(f["draw"]) for f, _ in sheet), priority=priority, no_subject="a sheet of base-game pictures painted again: " + ", ".join(f["names"][0] for f, _ in sheet),
                         style_notes="Realistic painted rendering, soft painted edges, never cartoonish, no outlines.", oversize_reason="one sheet holds up to six pictures"))
    if not rows:
        return 0
    rc, n, said = file_rows(state_dir.require(state_dir.STATE_ROOT), rows, False)
    whole = not rc and n == len(rows)
    went = {r["id"] for r in rows if whole or "/%s.json" % r["id"] in said}
    for r, sheet in zip(rows, sheets):                  # what was filed is in the book even when a part was refused, else its paintings have no home
        for i in {f["id"] for f, _ in sheet}:
            t = b["things"][i]
            if r["id"] in went:
                t["filed"] = True
            else:
                t["sheets"].remove(r["id"])
        if r["id"] not in went:
            del b["sheets"][r["id"]]
    for i in {f["id"] for s in sheets for f, _ in s}:
        if b["things"][i].pop("filed", None):
            b["things"][i]["rounds"] += 1
        elif not b["things"][i]["sheets"]:
            del b["things"][i]
    keep(b)
    if not whole:
        raise RuntimeError("fill_queue.py rc=%d filed %d of %d: %s" % (rc, n, len(rows), said[-1500:]))
    return n


def order(n: int, only: list[str], priority: int) -> int:
    b, fams = book(), families()
    want = {x.lower() for x in only}
    if want:
        fams = [f for f in fams if want & ({f["id"]} | {x.lower() for x in f["names"]})]
        gone = want - {x for f in fams for x in [f["id"], *(y.lower() for y in f["names"])]}
        if gone:
            raise SystemExit("not painted here (list says what is): %s" % ", ".join(sorted(gone)))
    fams = [f for f in fams if f["id"] not in b["things"]]
    sheets = pack(fams)
    k = n or len(sheets)
    took = {f["id"] for s in sheets[:k] for f, _ in s}      # a family on several sheets goes whole: once in the book it is never ordered again
    return file_sheets(sheets[:k] + [s for s in sheets[k:] if s[0][0]["id"] in took], b, {}, priority)


# ------------------------------------------------------------------ cut, fit, judge
def cut(name: str, rec: dict, art: Path) -> dict:
    """{key: picture}: each painting on the canvas of the game's own picture, its subject where the game's subject lies."""
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    im = Image.open(art).convert("RGBA").resize(tuple(rec["size"]), Image.LANCZOS)
    if len(rec["places"]) == 1 and rec["places"][0]["thing"].startswith("terrain_"):
        from builder_wishes import make_ground_repeat
        return {rec["places"][0]["key"]: Image.open(make_ground_repeat(art)).convert("RGBA")}
    a = np.asarray(im)[..., 3] > 30
    lab, n = ndimage.label(ndimage.binary_dilation(a, iterations=3))
    owner = np.zeros(n + 1, int)
    mid = ndimage.center_of_mass(a, lab, range(1, n + 1)) if n else []
    if n == 1:
        mid = [mid] if isinstance(mid, tuple) else mid
    for i, (y, x) in enumerate(mid, 1):              # a piece belongs to the picture in whose place its middle lies
        for j, p in enumerate(rec["places"]):
            cx, cy, cw, ch = p["cell"]
            if cx <= x < cx + cw and cy <= y < cy + ch:
                owner[i] = j + 1
    own, px, out = owner[lab], np.asarray(im), {}
    files = {p["key"]: p["file"] for f in read_census() for p in f["pics"]}
    for j, p in enumerate(rec["places"]):
        one = px.copy()
        one[own != j + 1] = 0
        one = Image.fromarray(one, "RGBA")
        box = _box(one)
        old = Image.open(files[p["key"]]).convert("RGBA")
        if not box:
            out[p["key"]] = None
            continue
        ob = _box(old) or (0, 0, *old.size)
        grow = max(1, min(16, round((p["box"][2] - p["box"][0]) / max(1, ob[2] - ob[0]))))
        w, h = round((ob[2] - ob[0]) * grow), round((ob[3] - ob[1]) * grow)
        s = one.crop(box)
        if abs((s.width / s.height) / (w / h) - 1) > .12:      # another shape: keep the shape of the painting, inside the old place
            k = min(w / s.width, h / s.height) * 1.04
            w2, h2 = round(s.width * k), round(s.height * k)
        else:
            w2, h2 = w, h
        canvas = Image.new("RGBA", (old.width * grow, old.height * grow), (0, 0, 0, 0))
        s = s.resize((max(1, w2), max(1, h2)), Image.LANCZOS)
        canvas.paste(s, (ob[0] * grow + (w - w2) // 2, ob[3] * grow - h2))      # no mask: a mask would thin and darken each soft edge
        out[p["key"]] = canvas
    return out


def mask_for(pic: dict, size: tuple[int, int]):
    """The game's tint mask for our painting. The game leaves its thick dark lines out of the mask; the painting has the material there, so each point of a
    line, and each clear point beside the picture, takes the mask of the nearest painted point."""
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    old = Image.open(pic["file"]).convert("RGBA").resize(size, Image.BICUBIC)
    m = np.asarray(Image.open(pic["mask"]).convert("RGB").resize(size, Image.BICUBIC))
    a = np.asarray(old).astype(np.float32)
    line = (a[..., 3] < 200) | (a[..., :3].max(-1) < 48)
    k = max(1, round(max(size) / max(Image.open(pic["file"]).size)))
    line = ndimage.binary_dilation(ndimage.binary_opening(line, iterations=max(1, k // 2)), iterations=k)       # the soft rim of a line is no material either
    if line.all():
        return Image.fromarray(m, "RGB")
    iy, ix = ndimage.distance_transform_edt(line, return_indices=True)[1]
    return Image.fromarray(m[iy, ix], "RGB")


def dyed(im, f: dict, pic: dict, rgb, old_mask=False):
    """The picture as the game shows it in one colour."""
    import numpy as np
    from PIL import Image
    t = tint(f)
    if not t:
        return im
    a = np.asarray(im).astype(np.float32)
    col = np.array(rgb, np.float32) / 255
    m = np.ones(a.shape[:2], np.float32)
    if t == "mask":
        if not pic["mask"]:
            return im
        m = np.asarray(Image.open(pic["mask"]).convert("RGB").resize(im.size, Image.BILINEAR) if old_mask else mask_for(pic, im.size)).astype(np.float32)[..., 0] / 255
    a[..., :3] *= 1 - m[..., None] * (1 - col)
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")


def board(rec: dict, new: dict, fams: dict, out: Path, only=None) -> Path:
    """One row a picture: its number, the game's own, ours large, ours at 64 and 32 pixels a cell beside a human. Dyed things in wood, then in steel."""
    from PIL import Image, ImageDraw
    import scale_panel
    sand, big = (150, 128, 98), 300
    rows = []
    if fams[rec["places"][0]["thing"]]["cat"] == "ground":
        f = fams[rec["places"][0]["thing"]]
        b = Image.new("RGB", (1560, 800), sand)
        for x, im in enumerate((Image.open(f["pics"][0]["file"]).convert("RGBA"), new[rec["places"][0]["key"]])):
            im = (dyed(im, f, f["pics"][0], f["colours"][0]) if tint(f) else im).convert("RGB")
            four = im.resize((384, 384), Image.LANCZOS)
            for at in ((0, 0), (384, 0), (0, 384), (384, 384)):
                b.paste(four, (x * 790 + at[0], 28 + at[1]))
            ImageDraw.Draw(b).text((x * 790 + 6, 8), ("GAME", "OURS")[x] + ", four copies laid together, 24 pixels a cell", fill=(0, 0, 0))
        b.save(out)
        return out
    for i, p in enumerate(rec["places"], 1):
        if only and p["thing"] not in only:
            continue
        f = fams[p["thing"]]
        pic = next(x for x in f["pics"] if x["key"] == p["key"])
        old, im = Image.open(pic["file"]).convert("RGBA"), new.get(p["key"])
        t = tint(f)
        own = f["colours"][0] if f["colours"] and not f["stuff"] else None
        cols = [own or STUFFS["wood"]] + ([STUFFS["steel"]] if t and not own else []) if t else [None]
        row = Image.new("RGB", (4 * big + 460, big + 26), sand)
        d = ImageDraw.Draw(row)
        d.text((6, 4), "%d  %s  %s" % (i, f["label"] or f["names"][0], p["key"].rsplit("_", 1)[-1]), fill=(0, 0, 0))
        shown = [("GAME", dyed(old, f, pic, cols[0], old_mask=True) if cols[0] else old)] + ([("OURS", dyed(im, f, pic, c) if c else im) for c in cols] + ([("OURS undyed", im)] if t else []) if im else [])
        for x, (name, s) in enumerate(shown):
            k = big / max(s.size)
            s = s.resize((max(1, round(s.width * k)), max(1, round(s.height * k))), Image.LANCZOS)
            row.paste(s, (x * big, 24), s)
            d.text((x * big + 6, big + 10), name, fill=(0, 0, 0))
        if im:
            x, w = 4 * big + 8, max(cells(pic, f))
            for ppc in ((64, 32) if w <= 3.6 else (32,)):
                man, mesh, _ = scale_panel.human_sprite(ppc)
                row.paste(man, (x, row.height - man.height - 4), man)
                s = dyed(im, f, pic, cols[0]) if cols[0] else im
                k = w * ppc / max(s.size)
                s = s.resize((max(1, round(s.width * k)), max(1, round(s.height * k))), Image.LANCZOS)
                row.paste(s, (x + mesh, row.height - s.height - 4), s)
                x += mesh + s.width + 12
        rows.append(row)
    b = Image.new("RGB", (rows[0].width, sum(r.height + 6 for r in rows)), (90, 76, 58))
    y = 0
    for r in rows:
        b.paste(r, (0, y))
        y += r.height + 6
    b.save(out)
    return out


RULES = """You judge new game pictures that you did not make, for a game seen from above. Each row of the sheet is one numbered picture: GAME is the base game's own cartoon
drawing; OURS is the same thing painted again (a thing that the game dyes is shown dyed in one or two colours and undyed); at the right it stands beside a human at 64 and at 32
pixels a cell, which is how small the player sees it. These things are on the sheet:
%s
The wish: the same thing with the same parts, outline, size and angle of view, as a serious matte painting without drawn lines. A dyed thing is meant to be plain grey when undyed.
Give each THING (all its rows together) PASS or REDO. PASS when a player would know the thing at once and nothing looks broken. REDO only for one of these:
- it is no longer the same thing, or a part that tells what it is has gone or been invented;
- a picture is missing, cut off, holds a piece of its neighbour, or has a backdrop, a halo, a ground shadow or letters;
- a heavy drawn black outline all round it, or a flat cartoon or toy look;
- at 32 pixels a cell it is mud: no clear shape, or it sinks into the ground more than the game's own does;
- its sides differ from each other in colours, parts or size, or a side shows another angle of view than the game's;
- dyed, its parts have the wrong colour: the dye lies over a part that should keep its own, or misses its part.
- on a ground (four copies are shown): a seam, or one mark that shows as a grid; or it is so rough or strong that people and things on it would be hard to see.
A wish of your own that none of these lines names is no reason for REDO. An outline a little darker than the body is no drawn outline.
Answer with one entry for each thing, name = its T number as written above: verdict, why (one sentence on what you saw), fix (for REDO: one or two sentences that say what the next
painting shows, as a state that is there; else empty)."""
ANSWER = {"type": "object", "required": ["things"], "additionalProperties": False, "properties": {"things": {"type": "array", "items": {
    "type": "object", "required": ["name", "verdict", "why", "fix"], "additionalProperties": False,
    "properties": {"name": {"type": "string"}, "verdict": {"enum": ["PASS", "REDO"]}, "why": {"type": "string"}, "fix": {"type": "string"}}}}}}


def ask(sheet: Path, names: list[str], told: list[str]) -> dict:
    import picture_judge
    a = picture_judge.ask(RULES % "\n".join(told), [sheet], name="vanilla repaint", schema=ANSWER)
    m = re.search(r"\{.*\}", a, re.S)
    got = {x["name"]: x for x in (json.loads(m.group(0)) if m else {}).get("things", [])}
    if set(names) - set(got) or any(got[n]["verdict"] not in ("PASS", "REDO") for n in names):
        raise RuntimeError("the judge left out %s: %s" % (sorted(set(names) - set(got)), str(a)[:300]))
    return {n: dict(got[n], judge="%s %s" % (a.provider, a.model)) for n in names}


def drawn(name: str, root: Path) -> tuple[str, Path | None]:
    """'wait' | 'drawn' | 'failed'. The queue's own check refuses a painting for a few pixels of drift, which `cut` mends, so a picture that is there is looked at."""
    if any((root / s / (name + ".json")).is_file() for s in ("pending", "active")):
        return "wait", None
    pic = root / "_artsrc" / name / (name + ".png")
    raw = pic.with_name(name + "_prestroke.png")         # the queue draws a black line round a faint picture and keeps the painting beside it
    for s in ("done", "failed"):
        if (root / s / (name + ".manifest.json")).is_file():
            pic = raw if raw.is_file() else pic
            return ("drawn", pic) if pic.is_file() else ("failed", None)
    return "wait", None


def refused_by_service(name: str, root: Path) -> bool:
    """The image service's safety system said no to this sheet. That answer stands: nothing on the sheet is ordered again by program, in these words or others."""
    try:
        return "safety system" in str(json.loads((root / "failed" / (name + ".manifest.json")).read_text()).get("note"))
    except (OSError, ValueError):
        return False


def judge(judges: int, again: bool, asker=ask) -> dict:
    import state_dir
    import vanilla_hold
    from builder_wishes import rounds
    root, b, fams = state_dir.require(state_dir.STATE_ROOT), book(), {f["id"]: f for f in families()}
    (WORK / "boards").mkdir(parents=True, exist_ok=True)
    res = dict(passed=0, refused=0, failed=0, unjudged=0, ordered_again=0)

    def one(name):
        rec, at = b["sheets"][name], drawn(name, root)
        if at[0] == "wait":
            return None
        things = list(dict.fromkeys(p["thing"] for p in rec["places"]))
        if at[0] == "failed":
            if refused_by_service(name, root):
                return name, things, None, {t: dict(verdict="REFUSED", why="the image service's safety system refused the sheet; the refusal stands", fix="", judge="the image service") for t in things}
            return name, things, None, {t: dict(verdict="REDO", why="the drawing failed", fix="", judge="the art queue") for t in things}
        new = cut(name, rec, at[1])
        sheet = board(rec, new, fams, WORK / "boards" / (name + ".png"))
        labels = {t: "T%d" % i for i, t in enumerate(things, 1)}
        told = ["- %s = %s: %s%s" % (labels[t], fams[t]["label"] or fams[t]["names"][0], (fams[t]["desc"] if fams[t]["plant"] else fams[t]["desc"][:200]),
                                {"all": " The game dyes all of it.", "mask": " The game dyes a part of it."}.get(tint(fams[t]), "")) for t in things]
        got = asker(sheet, [labels[t] for t in things], told)
        said = {t: got[labels[t]] for t in things}
        for t in {p["thing"] for p in rec["places"] if new[p["key"]] is None}:       # whatever the judge said: there is nothing to keep
            if said[t]["verdict"] == "PASS":
                said[t] = dict(verdict="REDO", why="a picture of it is missing on the sheet", fix="every picture of it is there, each whole in its own place.", judge="the cut")
        return name, things, new, said

    todo = [n for n, r in b["sheets"].items() if not r["judged"]]
    with ThreadPoolExecutor(judges) as pool:
        for n, job in [(n, pool.submit(one, n)) for n in todo]:
            try:
                got = job.result()
            except Exception as e:  # noqa: BLE001 - no verdict: the next call asks again
                res["unjudged"] += 1
                print("NOT JUDGED %s: %s: %s" % (n, type(e).__name__, str(e)[:300]), file=sys.stderr)
                continue
            if not got:
                continue
            name, things, new, said = got
            b["sheets"][name].update(judged=True, verdicts=said)
            for t in things:
                parts = b["things"][t].setdefault("parts", {})
                parts[name] = said[t]
                res["passed" if said[t]["verdict"] == "PASS" else "failed" if said[t]["judge"] in ("the art queue", "the image service") else "refused"] += 1
                if said[t]["verdict"] == "PASS":
                    for p in b["sheets"][name]["places"]:
                        if p["thing"] == t:
                            save(new[p["key"]], fams[t], p["key"])
            keep(b)
    redo, fixes = [], {}
    for t, r in b["things"].items():
        parts = [r.get("parts", {}).get(s) for s in r["sheets"]]
        if not all(parts):
            continue
        r["verdict"] = next((w for w in ("REFUSED", "REDO") if any(p["verdict"] == w for p in parts)), "PASS")
        if r["verdict"] == "REDO" and again and r["rounds"] < rounds():
            again_keys = {p["key"] for s, v in zip(r["sheets"], parts) if v["verdict"] == "REDO" for p in b["sheets"][s]["places"] if p["thing"] == t}
            redo.append(dict(fams[t], pics=[p for p in fams[t]["pics"] if p["key"] in again_keys]))
            fixes[t] = " ".join(p["fix"] for p in parts if p["verdict"] == "REDO")
    held = vanilla_hold.why() if redo else None
    if held:                                     # they stay REDO in the book, so the first call after the lift orders them
        res["held"] = "%d thing(s) wait to be drawn again: %s" % (len(redo), held)
    elif redo:
        for f in redo:
            r = b["things"][f["id"]]             # the pictures that passed stay
            r["parts"] = {s: v for s, v in r["parts"].items() if v["verdict"] == "PASS"}
            r.update(sheets=[s for s in r["sheets"] if s in r["parts"]], verdict=None)
        res["ordered_again"] = file_sheets(pack(sorted(redo, key=lambda f: (f["tier"], f["cat"], f["at"]))), b, fixes, 45)
    keep(b)
    return res


def save(im, f: dict, key: str) -> None:
    from PIL import Image
    pic = next(p for p in f["pics"] if p["key"] == key)
    rel = re.sub(r"^.*?/textures/", "", pic["file"], flags=re.I)
    out = WORK / "passed" / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out)
    if pic["mask"]:
        mask_for(pic, im.size).save(out.with_name(Path(pic["mask"]).name))


# ------------------------------------------------------------------ to look at
def look(out: Path, only: list[str], wide: int = 6) -> int:
    from PIL import Image, ImageDraw
    b, want = book(), {x.lower() for x in only}
    fams = [f for f in families() if b["things"].get(f["id"], {}).get("verdict") == "PASS" and (not want or want & ({f["id"]} | {n.lower() for n in f["names"]}))]
    tiles = []
    for f in fams:
        pic = f["pics"][0] if len(f["pics"]) < 2 else next((p for p in f["pics"] if p["key"].endswith("_south")), f["pics"][-1])
        p = WORK / "passed" / re.sub(r"^.*?/textures/", "", pic["file"], flags=re.I)
        col = f["colours"][0] if f["colours"] and not f["stuff"] else STUFFS["wood"]
        t = Image.new("RGB", (412, 236), (150, 128, 98))
        for x, im in ((4, Image.open(pic["file"]).convert("RGBA")), (208, Image.open(p).convert("RGBA"))):
            im = dyed(im, f, pic, col, old_mask=x == 4)
            im = im.crop(_box(im) or (0, 0, *im.size))
            k = 196 / max(im.size)
            im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
            t.paste(im, (x + (200 - im.width) // 2, 18 + (200 - im.height) // 2), im)
        ImageDraw.Draw(t).text((6, 222), f["label"] or f["names"][0], fill=(0, 0, 0))
        tiles.append(t)
    if not tiles:
        raise SystemExit("nothing has passed yet")
    s = Image.new("RGB", (wide * 418, -(-len(tiles) // wide) * 242), (90, 76, 58))
    for i, t in enumerate(tiles):
        s.paste(t, (i % wide * 418, i // wide * 242))
    s.save(out)
    return len(tiles)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("census")
    sub.add_parser("state")
    p = sub.add_parser("list"); p.add_argument("--tier", type=int)
    p = sub.add_parser("order"); p.add_argument("--sheets", type=int, default=0); p.add_argument("--priority", type=int, default=50); p.add_argument("things", nargs="*")
    p = sub.add_parser("judge"); p.add_argument("--judges", type=int, default=4); p.add_argument("--no-reorder", action="store_true"); p.add_argument("--until-done", action="store_true")
    p = sub.add_parser("look"); p.add_argument("out", type=Path); p.add_argument("things", nargs="*")
    a = ap.parse_args(argv)
    WORK.mkdir(parents=True, exist_ok=True)
    if a.cmd == "census":
        got = read_game()
        (WORK / "census.json").write_text(json.dumps(got, indent=1))
        print("%d picture paths of the game read" % len(got))
    if a.cmd == "list":
        b = book()
        for f in families():
            if a.tier is None or f["tier"] == a.tier:
                t = b["things"].get(f["id"])
                print("%d %-8s %-9s %d %-4s %s (%s)" % (f["tier"], f["cat"], "open" if not t else t["verdict"] or "drawing", len(f["pics"]), tint(f), f["names"][0], f["id"]))
    if a.cmd == "order":
        with alone():
            print("%d sheet(s) filed" % order(a.sheets, a.things, a.priority))
    while a.cmd == "judge":
        with alone():
            print(json.dumps(judge(a.judges, not a.no_reorder)), flush=True)
            left = sum(not r["judged"] for r in book()["sheets"].values())
        import vanilla_hold
        if not a.until_done or not left or vanilla_hold.why():      # while the hold stands the painter brings nothing more
            break
        time.sleep(30)
    if a.cmd == "look":
        print("%d thing(s) on %s" % (look(a.out, a.things), a.out))
    if a.cmd in ("state", "judge"):
        from collections import Counter
        b, fams = book(), families()
        c = Counter((f["tier"], (b["things"].get(f["id"]) or {"verdict": "open"})["verdict"] or "drawing") for f in fams)
        pics = Counter((b["things"].get(f["id"]) or {"verdict": "open"})["verdict"] or "drawing" for f in fams for _ in f["pics"])
        print("things by tier:", {"%d %s" % k: v for k, v in sorted(c.items())}, "| pictures:", dict(pics), "| sheets filed:", len(b["sheets"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
