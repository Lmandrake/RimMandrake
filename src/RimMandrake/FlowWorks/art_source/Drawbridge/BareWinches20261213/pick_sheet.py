#!/usr/bin/env python3
"""Build the redraw pick sheet through art_sheet.py: python3 pick_sheet.py --build.

The bridge context uses exact candidate sprites on quads at 128 px/cell. These
are offline composites. Line rendering belongs to the endpoint integration job.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
FLOW = HERE.parents[2]
TEX = FLOW / "Textures"
ART = REPO / "src/RimMandrake/Utils/art"
sys.path.insert(0, str(ART))
sys.path.insert(0, str(HERE.parent))
import frame_geometry as F

WINCHES = ("Timber", "Timber_Scrapper", "Timber_Industrial", "Timber_Modern", "Timber_Futuristic",
           "Steel", "Steel_Industrial", "Steel_Modern", "Steel_Futuristic")
PEGS = ("Timber", "Scrapper", "Industrial", "Modern", "Futuristic")
DRAW = "Things/Building/FlowWorks/Drawbridge/"
PPC = 128
SCENE_CELLS = 8
PEG_SIZE = [0.225, 0.3375]  # 256x384 canvas: uniform scale, including margins.


def sprite(path):
    return Image.open(path).convert("RGBA")


def style(picture):
    return picture.partition("_")[2] or ("Timber" if picture == "Timber" else "Industrial")


class Scene:
    def __init__(self):
        self.im = Image.new("RGBA", (SCENE_CELLS * PPC, SCENE_CELLS * PPC), (117, 109, 89, 255))
        d = ImageDraw.Draw(self.im)
        for i in range(SCENE_CELLS + 1):
            d.line((i * PPC, 0, i * PPC, self.im.height), fill=(105, 98, 79), width=1)
            d.line((0, i * PPC, self.im.width, i * PPC), fill=(105, 98, 79), width=1)

    def p(self, x, z):
        return round(x * PPC), round((SCENE_CELLS - z) * PPC)

    def plane(self, art, x, z, w, h, rotation=0):
        im = art.resize((max(1, round(w * PPC)), max(1, round(h * PPC))), Image.Resampling.BOX)
        if rotation:
            im = im.rotate(-rotation, expand=True, resample=Image.Resampling.BICUBIC)
        px, py = self.p(x, z)
        self.im.alpha_composite(im, (round(px - im.width / 2), round(py - im.height / 2)))

    def rect(self, x0, z0, x1, z1, color):
        ImageDraw.Draw(self.im).rectangle((*self.p(x0, z1), *self.p(x1, z0)), fill=color)


def bridge_scene(source, picture, direction):
    s = Scene()
    look = style(picture)
    material = picture.split("_")[0]
    timber = material == "Timber" and picture != "Timber_Scrapper"
    w, length = 2, 3
    lip = {"N": (4.0, 2.1), "S": (3.0, 6.0), "E": (2.2, 3.0), "W": (5.7, 4.2)}[direction]
    ox, oz = lip
    world = lambda u, v: tuple(a + b for a, b in zip(lip, F.xy(direction, u, v)))
    winch = sprite(source / f"RM_DrawbridgeWinch_{picture}_{F.WINCH_FACING[direction]}.png")
    if direction == "W":
        winch = winch.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    wc = world(-0.5, w / 2 + 0.5)
    if direction in "EW":
        x0, x1 = sorted((ox, world(length, 0)[0]))
        s.rect(x0, 0, x1, SCENE_CELLS, (42, 36, 30, 255))
    else:
        z0, z1 = sorted((oz, world(length, 0)[1]))
        s.rect(0, z0, SCENE_CELLS, z1, (42, 36, 30, 255))
    leafname = "RM_DrawbridgeLeafUp_Timber_Face" if timber else (f"RM_DrawbridgeLeafUp_Face_{look}" if "_" in picture else f"RM_DrawbridgeLeafUp_{material}_Face")
    leaf = sprite(TEX / DRAW / (leafname + ".png"))
    turn = {"N": 0, "E": 90, "S": 180, "W": 270}[direction]
    for u in range(length):
        for v in range(w):
            # The code maps the body columns 31..241 to each lane. Lay the
            # same root/middle/tip planks flat for this material comparison.
            sl = (0, 1, 3)[u]
            deck = leaf.crop((31, 1024 - 256 * (sl + 1), 241, 1024 - 256 * sl))
            s.plane(deck, *world(u + 0.5, v - 0.5), 1, 1, turn)
    peg_look = "Timber" if timber else look
    peg = sprite(source / f"RM_DrawbridgePeg_{peg_look}.png")
    point = json.loads((HERE / "pixel_points.json").read_text())["pegs"][peg_look]
    ring_x, ring_y = point["ring_px"]
    foot_x, foot_y = point["foot_px"]
    if not (0 <= ring_x < peg.width and 0 <= ring_y < foot_y < peg.height and 0 <= foot_x < peg.width):
        raise ValueError(f"Invalid peg ring/foot coordinates: {look}: {point}")
    if point.get("sha256") and point["sha256"] != hashlib.sha256((source / f"RM_DrawbridgePeg_{peg_look}.png").read_bytes()).hexdigest():
        raise ValueError(f"Peg changed after endpoint measurement: {look}")
    ring_up = (foot_y - ring_y) / peg.height * PEG_SIZE[1]
    for sign in (-1, 1):
        ring = F.ring(direction, w, length, sign)
        foot = F.peg_foot(ring, ring_up)
        # Put the measured foot beneath the measured ring; transparent canvas
        # margins and an off-centre ring never shift the visible attachment.
        foot_x_world = ox + foot[0] - (ring_x - foot_x) / peg.width * PEG_SIZE[0]
        centre_x = foot_x_world - (foot_x / peg.width - 0.5) * PEG_SIZE[0]
        centre_z = oz + foot[1] + (foot_y / peg.height - 0.5) * PEG_SIZE[1]
        s.plane(peg, centre_x, centre_z, *PEG_SIZE)
    # Clean shores: no invented foundation. Frame crops follow DrawbridgeArtPaths.
    stem = f"RM_DrawbridgeGate_{material}_Open" if "_" not in picture else f"RM_DrawbridgeGate_Open_{look}"
    if timber:
        stem = "RM_DrawbridgeGate_Timber_Open"
    face = sprite(TEX / DRAW / f"{stem}_south.png")
    edge = sprite(TEX / DRAW / f"{stem}_east.png")
    positions = sorted((world(F.PLANE, sign * (w / 2 + F.POST_V)) for sign in (-1, 1)), key=lambda q: -q[1])
    if direction in "NS":
        xl, xr = sorted(q[0] for q in positions)
        z = positions[0][1]
        top = z + F.POST_H - 12 / 256 * (F.POST_H / (300 / 256))
        height = ((150 if timber else 122) - 84) / 256 * F.POST_H / (300 / 256)
        s.plane(face.crop((64, 84, 190, 150 if timber else 122)), (xl + xr) / 2,
                top - height / 2, xr - xl - F.POST_W, height)
        for i, (x, z) in enumerate(positions):
            crop = (11, 72, 66, 372) if i == 0 else (189, 72, 244, 372)
            s.plane(face.crop(crop), x, z + F.POST_H / 2, F.POST_W, F.POST_H)
    else:
        for x, z in positions:
            s.plane(edge.crop((94, 10, 162, 374)), x, z + F.POST_H / 2, 0.34, F.POST_H)
    s.plane(winch, *wc, 1.5, 1.5)
    ImageDraw.Draw(s.im).text((12, 12), f"{picture} / {direction}  |  one grid square = one cell", fill=(255, 240, 200))
    return s.im


def manifest(source):
    scenes = HERE / "scenes"
    scenes.mkdir(exist_ok=True)
    rows = []
    for picture in WINCHES:
        paths = []
        for direction in "SENW":
            path = scenes / f"{picture}_{direction}.png"
            bridge_scene(source, picture, direction).save(path)
            paths.append({"path": str(path.relative_to(REPO)), "size": {
                "drawSize": [SCENE_CELLS, SCENE_CELLS], "footprint": [1, 1],
                "source": "pick_sheet.py: bridge scene at 128 px/cell; RM_DrawbridgeArt winch 1.5 cells; peg quad .225x.3375"}})
        spare = picture.startswith("Timber_") and picture != "Timber_Scrapper"
        rows.append({"key": f"RM_DrawbridgeBareWinch_{picture}", "part": "Winch", "look": picture,
                     "section": "Bare winch drums", "label": picture.replace("_", " ") + " winch" + (" (spare texture slot)" if spare else ""),
                     "resources": [DRAW + "RM_DrawbridgeWinch_" + picture], "render_match": "^no_extra_render$",
                     "size": {"drawSize": [1.5, 1.5], "footprint": [1, 1], "source": "RM_DrawbridgeMath.cs DrawbridgeWinchDrums.DrawSize = 1.5"},
                     "reference_textures": paths, "reopen": True})
    for look in PEGS:
        representative = {"Timber": "Timber", "Scrapper": "Timber_Scrapper", "Industrial": "Steel_Industrial", "Modern": "Steel_Modern", "Futuristic": "Steel_Futuristic"}[look]
        candidates = [r for r in rows if r["look"] == representative]
        ref = candidates[0]["reference_textures"][0] if candidates else rows[0]["reference_textures"][0]
        rows.append({"key": f"RM_DrawbridgeRingPeg_{look}", "part": "Grounding peg", "look": look,
                     "section": "Far-bank ring pegs", "label": look + " grounding peg: the far-bank line ends at its open ring",
                     "resources": [DRAW + "RM_DrawbridgePeg_" + look], "render_match": "^no_extra_render$",
                     "size": {"drawSize": PEG_SIZE, "footprint": [1, 1],
                              "source": "dedicated peg quad .225x.3375 cells, 256x384 canvas; RM_DrawbridgeMath.Frame"},
                     "reference_textures": [ref], "reopen": True})
    result = {"schema": 1, "ground_terrain": "Soil", "rows": rows, "lead_html": (
        "<p>Use the new bare-drum winches and the five matching ring pegs, or leave a note on the part to redraw. "
        "Each winch row shows south, east and north; west mirrors east. The bridge context panels show all four facings "
        "at the same scale as a vanilla colonist. One grid square is one cell. The context is an offline art composite; "
        "game-drawn lines are omitted so the bare drums and open rings remain visible.</p>"
        "<p>These are material and style variants of one redesign: you may accept all looks together. "
        "The timber Industrial, Modern and Futuristic slots are spare textures; their context uses the actual timber bridge and timber peg. "
        "The 14 rows cover nine winch sets and five ring pegs. An untouched row on a returned sheet accepts its current art; "
        "redo asks for another drawing, hold leaves that row for later, and a note can name a single facing.</p>")}
    path = HERE / "pick_manifest.json"
    path.write_text(json.dumps(result, indent=2) + "\n")
    return path


def build(path):
    import art_sheet as A
    # This folder holds bridge components, not variants of one creature.
    A.GENERIC_DIRS.add("drawbridge")
    A.BIOME_OUT.mkdir(parents=True, exist_ok=True)
    census, key = A.textures_census("drawbridge_bare_winches_20261213", path, "Drawbridge winches and matching ring pegs")
    data = json.loads(census.read_text())
    data["biomes"][key]["hide_sets"] = ["history ", "render ", "our deployed art"]
    data["biomes"][key]["rationalize"] = False
    census.write_text(json.dumps(data, indent=2) + "\n")
    return A.generate_biome(key, census)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path, default=HERE / "final")
    ap.add_argument("--build", action="store_true")
    args = ap.parse_args()
    path = manifest(args.source.resolve())
    print(path)
    if args.build:
        print(json.dumps(build(path), indent=2))


if __name__ == "__main__":
    main()
