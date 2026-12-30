"""measure_huge_plant_masks.py -- measure each huge plant's drawn picture and ground contact FROM ITS ART.

    python3 src/RimMandrake/HugeThings/measure_huge_plant_masks.py                 # rewrite every mod's patch
    python3 src/RimMandrake/HugeThings/measure_huge_plant_masks.py --mod Greentide # one mod's
    python3 src/RimMandrake/HugeThings/measure_huge_plant_masks.py --folder DIR    # a mod folder outside src/ (a builder run's copy)
    python3 src/RimMandrake/HugeThings/measure_huge_plant_masks.py --check         # exit 1 if a patch is stale (needs the pictures)
    python3 src/RimMandrake/HugeThings/measure_huge_plant_masks.py --preview DIR   # also write overlay PNGs
    python3 src/RimMandrake/HugeThings/measure_huge_plant_masks.py --crowns        # rewrite tree_crowns_measured.json
    python3 src/RimMandrake/HugeThings/measure_huge_plant_masks.py --crowns --check [--preview DIR]

Owner decisions HUGE_THINGS_FOOTPRINT_1 (decision taken by question card 2026-10-07 20:05 PDT):
  1. the selection rect wraps the WHOLE drawn picture at its current growth, where the engine draws it;
  2. pawns are blocked wherever the art touches the ground (stem / roots / body base), never under an
     overhanging cap.

So the per-species data is MEASURED here, never hand-tuned. A new giant is one run of this tool: every plant of ours
drawn >= HUGE_MIN_WIDTH cells wide is measured and written into its own mod's patch (patch_path). The owner, 2026-12-29:
"yes we should go and sign up all the big plants everywhere". selftest_huge_plants_signed_up.py fails when one is left out.

  * the trunk of a plant drawn SOLID_MIN_WIDTH cells or wider stops pawns, as the Rot's giants always did; a narrower
    plant only keeps its room, and pawns walk past its stem as they walk past a tree of the game.
  * how far a plant keeps from its neighbours is the designer's number, not a measurement: huge_plant_room.json beside
    this tool holds it, by mod and by plant, and this tool writes it into the patch.

THE DRAW TRANSFORM (decompiled 1.6, read via RimSage 2026-10-07; Source/FootprintMath.cs cites the same):
  Plant.Print, maxMeshCount == 1:
    size   = graphicData.drawSize.x * visualSizeRange.LerpThroughRange(growth)   -- a SQUARE quad
    centre = Position + (0.5, 0.5) + Gen.RandomHorizontalVector(0.05)            -- GenThing.TrueCenter
    if centre.z - visual/2 < Position.z: centre.z = Position.z + visual/2        -- bottom-anchored
    flipUv = Rand.Bool (mirror in x); Graphic_Random variant = Rand.Range(0, SubGraphicsCount)
  Graphic_Collection.Init: variants = files in the texPath folder, minus *_m masks and facing files, by name.
  With drawSize.x == 1 (every giant here) the quad's bottom edge is the root cell's south edge and its
  centre column is the root cell's centre column. That is the frame the cells below are measured in.

WHAT IS MEASURED, per texture variant, unflipped, at full growth (size S = drawSize.x * visualMax):
  * opaqueMin/opaqueMax -- the bounding box of the visible pixels (alpha >= ALPHA_CUTOFF, the CutoutPlant
    discard) in normalized quad coordinates, u left->right, v bottom->top. The selection rect is this box
    placed where the engine draws the quad.
  * contact -- the cells, relative to the root cell, that the art touches the ground in. "Touches the
    ground" = visible pixels in the BASE BAND: from the silhouette's lowest visible row up a depth of
    BAND_DEPTH x the base's width (a round footprint seen at RimWorld's 3/4 angle), and only between the
    base's own left and right edges (so a cap overhanging wider than the base is never counted). The base
    is the silhouette's lowest BASE_ROWS share of rows. A cell is contact when the band covers at least
    CELL_COVER of it after a DILATE_CELLS closing (so a tangle of roots reads as solid, a lone tendril not).
    A cell whose centre falls outside the visible-pixel box (less JITTER_MARGIN in x) is never contact either: the
    kernel refuses to block outside the drawn picture at any growth or setting, so the data must agree with it.
    The root cell itself is never contact: a plant cannot share its cell with an impassable edifice
    (GenSpawn.SpawningWipes -> BlocksPlanting would wipe the plant).

CROWNS (--crowns; TREE_CROWN_MEASURE_FROM_THE_ART, design/RimMandrake/sun_and_shade_modularity_2026-10-19.md sec 6 item 5):
  The tree shade model (design/RimMandrake/tree_shade_model_2026-10-19.md sec 4.2) holds a crown disc of radius
  r = crownRadiusFactor x s/2 at height hc = crownHeightFactor x s, with INVENTED defaults 0.8 and 0.5. For the six
  day-side giants (CROWN_GIANTS) the factors are measured here from the same visible-pixel silhouette instead:
  * crown rows: from the silhouette's top row down to its NECK. The crown's widest row is the widest row in the
    silhouette's top CROWN_SEARCH share (so stilt roots or a flared trunk below can never be read as the crown); the
    neck is the first narrowest row between that row and the NECK_WINDOW line. A neck no narrower than NECK_DISTINCT x
    the widest row means the plant has no distinct crown (a bush-shaped tree): the crown is the whole silhouette.
  * crownRadiusFactor = the crown rows' visible-pixel u-span (so r = factor x s/2 is half the crown's drawn width).
  * crownHeightFactor = height of the crown pixels' centroid above the silhouette's lowest visible row (the ground
    contact), in quad units (so hc = factor x s). crownBottom/crownTop are the crown rows' extent on the same scale.
  * crownFill = visible share of the crown rows' bounding box: data for the opacity question (tree design sec 7 Q2),
    not an opacity.
  Per def: each Graphic_Random variant, and the mean over variants (the engine picks one uniformly). Written to
  CROWNS_JSON (generated, never hand-edited). RM_TreeCrownExtension does not exist yet (it is a Sun & Shade type,
  TREE_SHADE_BUILD_CROWNS_ON_STILTS); that build reads this file, so no XML here names the type.
"""
import argparse
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import large_plant_census as census  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RM = os.path.normpath(os.path.join(HERE, ".."))
ROT = os.path.join(RM, "TheRot")
PATCH = os.path.join(ROT, "Patches", "RotGiants_HugeFootprint.xml")
SIZES_PATCH = os.path.join(ROT, "Patches", "RotSpecies_NamesAndSizes.xml")
WORKSHOP = "/mnt/c/Program Files (x86)/Steam/steamapps/workshop/content/294100"
DONORS = [os.path.join(WORKSHOP, "1841354677")]          # Alpha Biomes: the AB_ giants' own defs
HUGE_MIN_WIDTH = 3.0   # HugeSpaceRule.HugeSide: a plant this wide reserves its room
SOLID_MIN_WIDTH = 6.0  # a plant this wide stops pawns with its trunk
ROOM_JSON = os.path.join(HERE, "huge_plant_room.json")
ROOM_KEYS = ("spacing", "underCrownMaxSize", "crownWidth", "solidTrunk", "keepTrunkClear")

ALPHA_CUTOFF = 0.5     # CutoutPlant discards below this; what is not drawn is not picture
BASE_ROWS = 0.10       # share of the silhouette's height that defines its base
BAND_DEPTH = 0.5       # contact band depth, as a share of the base width
CELL_COVER = 0.25      # share of a cell the band must cover for the cell to block
DILATE_CELLS = 0.15    # closing radius, in cells, before measuring cover
JITTER_MARGIN = 0.06   # cells: Plant.Print's x jitter is +-0.05, the kernel keeps a cell only if its centre is in the picture
WORK_PX = 1024         # textures are measured at this side (alpha box-resampled)

TOOL_CMD = "python3 src/RimMandrake/HugeThings/measure_huge_plant_masks.py"

CROWNS_JSON = os.path.join(HERE, "tree_crowns_measured.json")
CROWN_GIANTS = ("RM_Greatbole", "RM_Nogtyl", "RSW_Plant_HydenockTree_Wild", "RM_CorriskTree", "RM_Veluthar", "RM_Kaddrath")
CROWN_SEARCH = 0.5     # share of the silhouette's height, from its top, that holds the crown's widest row
NECK_WINDOW = 0.8      # the neck is looked for between the widest row and this share of the height, from the top
NECK_DISTINCT = 0.75   # a neck at least this x the widest row is no neck: the crown is the whole silhouette
INVENTED_RADIUS_FACTOR = 0.8   # tree_shade_model sec 4.2 defaults, kept beside the measurement for comparison
INVENTED_HEIGHT_FACTOR = 0.5


# ---- defs ---------------------------------------------------------------------------------------------------
def _def_sources():
    for p in glob.glob(os.path.join(ROT, "Defs", "**", "*.xml"), recursive=True):
        yield p
    for d in DONORS:
        for p in glob.glob(os.path.join(d, "1.6", "Defs", "**", "*.xml"), recursive=True):
            yield p


def load_defs():
    """{defName: element} and {Name: element} over TheRot's own defs and the donor's."""
    named, abstract = {}, {}
    for p in _def_sources():
        try:
            root = ET.parse(p).getroot()
        except ET.ParseError:
            continue
        for el in root:
            if not isinstance(el.tag, str) or el.tag != "ThingDef":
                continue
            if el.get("Name"):
                abstract[el.get("Name")] = el
            dn = el.findtext("defName")
            if dn:
                named[dn.strip()] = el
    return named, abstract


def _inherited(el, abstract, path):
    while el is not None:
        field = el.find(path)
        if field is not None:
            value = " ".join(text.strip() for text in field.itertext() if text.strip())
            if value:
                return value
        el = abstract.get(el.get("ParentName"))
    return None


def _patched(defname, field):
    """The value a TheRot PatchOperationReplace sets on ThingDef[defName]/<field>, if any."""
    src = open(SIZES_PATCH, encoding="utf-8").read()
    tag = field.split("/")[-1]
    m = re.search(r'defName="%s"\]/%s</xpath>\s*<value><%s>([^<]+)</%s>' % (re.escape(defname), re.escape(field), tag, tag), src)
    return m.group(1).strip() if m else None


def resolve(defname, named, abstract):
    el = named[defname]
    tex = _patched(defname, "graphicData/texPath") or _inherited(el, abstract, "graphicData/texPath")
    cls = _patched(defname, "graphicData/graphicClass") or _inherited(el, abstract, "graphicData/graphicClass") or "Graphic_Random"   # Core PlantBaseNonEdible
    ds = _inherited(el, abstract, "graphicData/drawSize") or "(1,1)"
    vr = _patched(defname, "plant/visualSizeRange") or _inherited(el, abstract, "plant/visualSizeRange")
    mesh = _inherited(el, abstract, "plant/maxMeshCount") or "1"
    dsx = census.numbers(ds)[0]
    vmin, vmax = census.numbers(vr)
    return {"def": defname, "texPath": tex, "graphicClass": cls, "drawSizeX": dsx, "visual": (vmin, vmax),
            "maxMeshCount": int(mesh), "label": _patched(defname, "label") or el.findtext("label")}


PATCHED_FIELDS = ("graphicData/texPath", "graphicData/graphicClass", "graphicData/drawSize", "plant/visualSizeRange", "plant/maxMeshCount")


def patched_values(folder):
    """{(defName, field): value} for the fields a patch of this mod replaces on its own plants."""
    out = {}
    for p in glob.glob(os.path.join(folder, "Patches", "**", "*.xml"), recursive=True):
        for op in ET.parse(p).getroot().iter():
            m = re.search(r'ThingDef\[defName\s*=\s*["\']([^"\']+)["\']\]/(%s)\s*$' % "|".join(PATCHED_FIELDS), op.findtext("xpath") or "")
            v = op.findtext("value/" + m.group(2).split("/")[-1]) if m else None
            if v:
                out[(m.group(1), m.group(2))] = v.strip()
    return out


def mod_folders():
    """{mod: folder} of every mod in src/."""
    return {m: d for m, (d, _w) in census.builds("/nonexistent").items()}


def big_plants(folder, src=None, *, include_inline=False):
    """The plants that this mod folder defines, drawn HUGE_MIN_WIDTH cells or wider, in resolve()'s form. A def that writes the extension
    itself keeps its own."""
    if os.path.basename(folder) == "TheRot" and os.path.abspath(folder) == ROT:
        return [p for p in rot_plants() if p["drawSizeX"] * p["visual"][1] >= HUGE_MIN_WIDTH - 0.001]
    src = src or {m: census.Mod(d) for m, d in mod_folders().items()}
    mod = census.Mod(folder)
    mods = [mod] + [m for n, m in src.items() if n != os.path.basename(folder)] + game_mods()
    patched, out = patched_values(folder), []
    for name, d in mod.things.items():
        if d.get("Abstract", "").lower() == "true" or not any(c.find("plant") is not None for c in census.chain(d, mods)):
            continue
        if not include_inline and any(census.EXT in (li.get("Class") or "") for c in census.chain(d, mods) for li in c.findall("modExtensions/li")):
            continue
        get = lambda f: patched.get((name, f)) or census.first(d, mods, f)
        size, vr = census.numbers(get("graphicData/drawSize")), census.numbers(get("plant/visualSizeRange")) or census.VANILLA_RANGE
        dsx = size[0] if size else 1.0
        if dsx * max(vr) < HUGE_MIN_WIDTH - 0.001:
            continue
        out.append({"def": name, "texPath": get("graphicData/texPath"), "graphicClass": get("graphicData/graphicClass") or "Graphic_Random",
                    "drawSizeX": dsx, "visual": (min(vr), max(vr)), "maxMeshCount": int(get("plant/maxMeshCount") or 1),
                    "label": get("label") or name})
    return out


_game = []


def game_mods():
    """The game's own defs (parents such as TreeBase)."""
    if not _game:
        if not os.path.isdir(census.DATA):
            raise SystemExit("COULD NOT LOOK: no game Data at %s" % census.DATA)
        _game.extend(census.Mod(d) for d in sorted(glob.glob(os.path.join(census.DATA, "*"))))
    return _game


def patch_path(mod, folder):
    if mod == "TheRot":
        return os.path.join(folder, "Patches", os.path.basename(PATCH))
    return os.path.join(folder, "Patches", "%s_%s_HugeThings.xml" % ("RSW" if "RimStarWars" in folder else "RM", mod))


def room_of(mod, defname, size, room=None):
    """The designer's numbers for this plant: the mod's "all", then "upTo" (a width in cells: numbers for the plants at most that wide), then
    the plant's own row; solidTrunk false for a narrow plant."""
    room = json.load(open(ROOM_JSON, encoding="utf-8")) if room is None else room
    rows = room.get(mod, {})
    out = {} if size >= SOLID_MIN_WIDTH - 0.001 else {"solidTrunk": False}
    narrow = [r for w, r in sorted(rows.get("upTo", {}).items(), key=lambda kv: -float(kv[0])) if size <= float(w) + 0.001]
    for row in [rows.get("all", {})] + narrow + [rows.get(defname, {})]:
        out.update({k: v for k, v in row.items() if k != "why"})
    bad = set(out) - set(ROOM_KEYS)
    if bad:
        raise SystemExit("%s: %s has fields %r; the fields are %r" % (ROOM_JSON, defname, sorted(bad), ROOM_KEYS))
    return out


def rot_plants():
    """Every Rot plant: TheRot's own defs plus the donor defs NamesAndSizes resizes."""
    named, abstract = load_defs()
    own = set()
    for p in glob.glob(os.path.join(ROT, "Defs", "**", "*.xml"), recursive=True):
        try:
            for el in ET.parse(p).getroot():
                if isinstance(el.tag, str) and el.findtext("defName") and el.find("plant") is not None:
                    own.add(el.findtext("defName").strip())
        except ET.ParseError:
            pass
    donor = set(re.findall(r'defName="(\w+)"\]/plant/visualSizeRange</xpath>', open(SIZES_PATCH, encoding="utf-8").read()))
    out = []
    for dn in sorted(own | donor):
        if dn in named and _inherited(named[dn], abstract, "plant/visualSizeRange"):
            out.append(resolve(dn, named, abstract))
    return out


# ---- textures -----------------------------------------------------------------------------------------------
FIRST_ROOTS = []       # --folder: that mod copy's own pictures, before src/


def texture_roots():
    roots = sorted(glob.glob(os.path.join(RM, "*", "Textures")))
    roots += sorted(glob.glob(os.path.join(RM, "..", "RimStarWars", "*", "Textures")))
    for d in DONORS:
        roots += [os.path.join(d, "1.6", "Textures"), os.path.join(d, "Textures")]
    return [r for r in roots if os.path.isdir(r)]


def variant_files(texPath, graphicClass):
    """[(variantName, file)] as Graphic_Collection.Init would load them. Refuses an ambiguous path."""
    hits = []
    for r in FIRST_ROOTS + texture_roots():
        base = os.path.join(r, texPath)
        if graphicClass == "Graphic_Single":
            if os.path.isfile(base + ".png"):
                hits.append([(os.path.basename(texPath), base + ".png")])
        elif os.path.isdir(base):
            fs = []
            for f in sorted(os.listdir(base)):
                stem, ext = os.path.splitext(f)
                if ext.lower() != ".png" or stem.endswith("_m"):
                    continue
                if any(s in stem for s in ("_east", "_north", "_west", "_south")):
                    continue
                fs.append((stem, os.path.join(base, f)))
            if fs:
                hits.append(fs)
        if hits and r in FIRST_ROOTS:
            break
    if len(hits) > 1:              # our own copy of a donor's picture is the one drawn
        hits = [h for h in hits if not any(h[0][1].startswith(d) for d in DONORS)] or hits
    if not hits:
        raise SystemExit("no texture for %s (%s) under %d roots" % (texPath, graphicClass, len(texture_roots())))
    if len({tuple(open(f, "rb").read() for _n, f in h) for h in hits}) > 1:
        raise SystemExit("ambiguous texture %s: %d roots carry it -- decide which loads last" % (texPath, len(hits)))
    return hits[0]


def alpha_of(path):
    im = Image.open(path).convert("RGBA")
    a = im.getchannel("A")
    if a.size != (WORK_PX, WORK_PX):
        a = a.resize((WORK_PX, WORK_PX), Image.BOX)    # PrintPlane stretches any aspect onto the square quad
    return np.asarray(a, dtype=np.float32) / 255.0     # [row from TOP, col]


def _spread(a, k):
    """True where any pixel of the k x k square round it is (Pillow's MaxFilter(k), edges repeated). Two running sums: a k of 100 pixels
    (a plant 3 cells wide) costs what a k of 3 does; Pillow's own filter took minutes there."""
    h = k // 2
    for _axis in (0, 1):
        c = np.cumsum(np.pad(a, ((h + 1, h), (0, 0)), mode="edge").astype(np.int32), axis=0)
        a = ((c[k:] - c[:-k]) > 0).T
    return a


# ---- the measurement ----------------------------------------------------------------------------------------
def measure_variant(alpha, size):
    """-> (opaqueMin(u,v), opaqueMax(u,v), contact [(dx,dz)], band bool array). v from the bottom."""
    n = alpha.shape[0]
    vis = alpha >= ALPHA_CUTOFF
    rows = np.where(vis.any(axis=1))[0]
    cols = np.where(vis.any(axis=0))[0]
    if rows.size == 0:
        raise SystemExit("texture has no visible pixels")
    top, bot = int(rows[0]), int(rows[-1])            # image rows (top = 0)
    omin = (cols[0] / n, (n - 1 - bot) / n)
    omax = ((cols[-1] + 1) / n, (n - top) / n)

    sil_h = bot - top + 1
    base_rows = max(1, int(round(BASE_ROWS * sil_h)))
    base = vis[bot - base_rows + 1:bot + 1]
    bcols = np.where(base.any(axis=0))[0]
    bl, br = int(bcols[0]), int(bcols[-1])
    depth = max(1, int(round(BAND_DEPTH * (br - bl + 1))))
    band = np.zeros_like(vis)
    band[max(0, bot - depth + 1):bot + 1, bl:br + 1] = vis[max(0, bot - depth + 1):bot + 1, bl:br + 1]

    px_per_cell = n / size
    k = int(round(DILATE_CELLS * px_per_cell)) * 2 + 1
    if k >= 3:
        closed = ~_spread(~_spread(band, k), k) & (np.arange(n)[:, None] <= bot)   # never grow below the base
    else:
        closed = band

    contact = []
    # cell (dx, dz) relative to the root cell covers quad-x [dx, dx+1) - (0.5 - size/2) ... in pixels:
    # quad x of a cell's west edge = (dx + 0.5 - (0.5 - size/2)) ... simpler: quad-left world x = 0.5 - size/2
    left = 0.5 - size / 2.0
    for dz in range(0, int(np.ceil(size))):
        for dx in range(int(np.floor(left)) - 1, int(np.ceil(left + size)) + 1):
            x0, x1 = (dx - left) * px_per_cell, (dx + 1 - left) * px_per_cell
            z0, z1 = dz * px_per_cell, (dz + 1) * px_per_cell          # from the quad bottom
            c0, c1 = max(0, int(np.floor(x0))), min(n, int(np.ceil(x1)))
            r0, r1 = max(0, n - int(np.ceil(z1))), min(n, n - int(np.floor(z0)))
            if c1 <= c0 or r1 <= r0:
                continue
            cu, cv = (dx + 0.5 - left) / size, (dz + 0.5) / size
            if not (omin[0] + JITTER_MARGIN / size <= cu <= omax[0] - JITTER_MARGIN / size and omin[1] <= cv <= omax[1]):
                continue   # the kernel never blocks a cell whose centre is outside the drawn picture
            cover = closed[r0:r1, c0:c1].mean()
            if cover >= CELL_COVER and (dx, dz) != (0, 0):
                contact.append((dx, dz))
    return omin, omax, contact, closed


def measure(plant):
    if plant["maxMeshCount"] != 1:
        raise SystemExit("%s: maxMeshCount %d -- Plant.Print's multi-mesh branch is not measured" % (plant["def"], plant["maxMeshCount"]))
    if plant["drawSizeX"] != 1.0:
        # Plant.Print anchors with visual/2 but draws drawSize.x * visual: the quad's bottom then sits off the root's south
        # edge by a growth-dependent amount, and the measurement frame below assumes it sits on it (GPT review #7).
        raise SystemExit("%s: drawSize.x %s != 1 -- the measurement frame is not defined for it" % (plant["def"], plant["drawSizeX"]))
    size = plant["drawSizeX"] * plant["visual"][1]
    out = []
    for name, f in variant_files(plant["texPath"], plant["graphicClass"]):
        omin, omax, contact, band = measure_variant(alpha_of(f), size)
        out.append({"texture": name, "file": f, "opaqueMin": omin, "opaqueMax": omax, "contact": contact, "band": band})
    return size, out


def measure_crown(alpha):
    """-> crown dict for one variant (quad units; u left->right, v bottom->top). Size-free: factors scale with s."""
    n = alpha.shape[0]
    vis = alpha >= ALPHA_CUTOFF
    rows = np.where(vis.any(axis=1))[0]
    if rows.size == 0:
        raise SystemExit("texture has no visible pixels")
    top, bot = int(rows[0]), int(rows[-1])
    span = np.zeros(n, dtype=np.int64)
    for r in range(top, bot + 1):
        c = np.where(vis[r])[0]
        span[r] = 0 if c.size == 0 else c[-1] - c[0] + 1
    h = bot - top + 1
    search_end = top + max(1, int(round(CROWN_SEARCH * h)))
    wide = top + int(np.argmax(span[top:search_end]))
    win_end = max(wide + 1, top + int(round(NECK_WINDOW * h)))
    neck = wide + int(np.argmin(span[wide:win_end]))
    distinct = span[neck] < NECK_DISTINCT * span[wide]
    c_bot = neck if distinct else bot
    crown = np.zeros_like(vis)
    crown[top:c_bot + 1] = vis[top:c_bot + 1]
    ys, xs = np.nonzero(crown)
    u0, u1 = xs.min() / n, (xs.max() + 1) / n
    ground = (n - 1 - bot) / n                         # v of the lowest visible row's bottom edge
    v_cent = (n - 0.5 - ys.mean()) / n
    box = (xs.max() - xs.min() + 1) * (c_bot - top + 1)
    return {"crownRadiusFactor": u1 - u0, "crownHeightFactor": v_cent - ground,
            "crownBottom": (n - 1 - c_bot) / n - ground, "crownTop": (n - top) / n - ground,
            "crownU": (u0, u1), "crownFill": float(len(xs)) / box, "neckDistinct": bool(distinct),
            "_rows": (top, c_bot)}


def _src_def_sources():
    for tier in ("RimMandrake", "RimStarWars", "RimUtinni"):
        for p in glob.glob(os.path.join(RM, "..", tier, "*", "Defs", "**", "*.xml"), recursive=True):
            yield p


def crown_patch_hits(path_lists):
    """[(file, giant, xpath)] for each patch operation that changes a crown giant's picture or size.

    The defs are read as written, so such a patch must refuse the run. An operation counts when its xpath names a giant
    (either quote style; the giants' only ParentName in src, RM_CorriskTree, is one of them) and its xpath or its value
    touches a field the measure reads, or it removes or replaces the def, its /plant or its /graphicData.
    Temperature patches on /plant pass."""
    names = re.compile(r"""defName\s*=\s*['"](%s)['"]""" % "|".join(CROWN_GIANTS))
    fields = re.compile(r"graphicData|texPath|graphicClass|drawSize|visualSizeRange|maxMeshCount")
    ancestor = re.compile(r"(\]|/plant|/graphicData)\s*$")   # removing or replacing the def, /plant or /graphicData
    hits = []
    for paths in path_lists:
        for pp in paths:
            try:
                proot = ET.parse(pp).getroot()
            except ET.ParseError:
                continue
            for op in proot.iter():
                xp = op.find("xpath")
                if xp is None or not xp.text or not names.search(xp.text):
                    continue
                val = op.find("value")
                body = "" if val is None else ET.tostring(val, encoding="unicode")
                cls = op.get("Class") or ""
                drops_ancestor = ("Remove" in cls or "Replace" in cls) and ancestor.search(xp.text)
                if fields.search(xp.text) or fields.search(body) or drops_ancestor:
                    hits.append((pp, names.search(xp.text).group(1), xp.text.strip()))
    return hits


def crown_plants():
    """The six day-side giants, resolved from every src tier's own defs (Name/ParentName chains followed)."""
    named, abstract = {}, {}
    for p in _src_def_sources():
        try:
            root = ET.parse(p).getroot()
        except ET.ParseError:
            continue
        for el in root:
            if not isinstance(el.tag, str) or el.tag != "ThingDef":
                continue
            if el.get("Name"):
                abstract[el.get("Name")] = el
            dn = el.findtext("defName")
            if dn and dn.strip() in CROWN_GIANTS:
                if dn.strip() in named:
                    raise SystemExit("crown giant %s is defined twice under src/" % dn.strip())
                named[dn.strip()] = el
    hits = crown_patch_hits(glob.glob(os.path.join(RM, "..", tier, "*", "Patches", "**", "*.xml"), recursive=True)
                            for tier in ("RimMandrake", "RimStarWars", "RimUtinni"))
    if hits:
        raise SystemExit("%s patches %s (%s): the crown measure reads unpatched defs; teach it the patch" % hits[0])
    missing = [d for d in CROWN_GIANTS if d not in named]
    if missing:
        raise SystemExit("sanity probe: cannot find crown giants %r under src/*/*/Defs" % missing)
    out = []
    for dn in CROWN_GIANTS:
        el = named[dn]
        tex = _inherited(el, abstract, "graphicData/texPath")
        cls = _inherited(el, abstract, "graphicData/graphicClass") or "Graphic_Random"
        ds = _inherited(el, abstract, "graphicData/drawSize") or "(1,1)"
        vr = _inherited(el, abstract, "plant/visualSizeRange")
        mesh = _inherited(el, abstract, "plant/maxMeshCount") or "1"
        if not tex or not vr:
            raise SystemExit("%s: texPath %r / visualSizeRange %r unresolved" % (dn, tex, vr))
        vmin, vmax = (float(x) for x in vr.split("~"))
        out.append({"def": dn, "texPath": tex, "graphicClass": cls, "drawSizeX": float(ds.strip("()").split(",")[0]),
                    "visual": (vmin, vmax), "maxMeshCount": int(mesh), "label": el.findtext("label")})
    return out


def _r4(x):
    return round(float(x), 4)


def measure_crowns():
    """-> (json-able dict, [(plant, size, [(variantName, file, crown)])])."""
    plants, rows = {}, []
    for p in crown_plants():
        if p["maxMeshCount"] != 1:
            raise SystemExit("%s: maxMeshCount %d is not measured" % (p["def"], p["maxMeshCount"]))
        size = p["drawSizeX"] * p["visual"][1]
        vs = [(name, f, measure_crown(alpha_of(f))) for name, f in variant_files(p["texPath"], p["graphicClass"])]
        keys = ("crownRadiusFactor", "crownHeightFactor", "crownBottom", "crownTop", "crownFill")
        mean = {k: _r4(np.mean([c[k] for _, _, c in vs])) for k in keys}
        plants[p["def"]] = dict(mean,
            label=p["label"], texPath=p["texPath"], drawSizeX=p["drawSizeX"], visualSizeRange=list(p["visual"]),
            fullGrowthSize=_r4(size),
            crownRadiusCells=_r4(mean["crownRadiusFactor"] * size / 2), crownHeightCells=_r4(mean["crownHeightFactor"] * size),
            variants=[{"texture": name, "file": os.path.relpath(f, os.path.join(RM, "..", "..")).replace(os.sep, "/"),
                       **{k: _r4(c[k]) for k in keys}, "neckDistinct": c["neckDistinct"]} for name, f, c in vs])
        rows.append((p, size, vs))
    doc = {"_generated": "GENERATED by `%s --crowns`. Do not hand-edit; rerun it. Method: the tool's docstring, CROWNS." % TOOL_CMD,
           "_item": "TREE_CROWN_MEASURE_FROM_THE_ART",
           "_model": "r = crownRadiusFactor * s / 2, hc = crownHeightFactor * s, s = drawSize.x * visualSizeRange at growth "
                     "(design/RimMandrake/tree_shade_model_2026-10-19.md sec 4.2). Cells fields are at full growth.",
           "inventedDefaults": {"crownRadiusFactor": INVENTED_RADIUS_FACTOR, "crownHeightFactor": INVENTED_HEIGHT_FACTOR},
           "params": {"ALPHA_CUTOFF": ALPHA_CUTOFF, "CROWN_SEARCH": CROWN_SEARCH, "NECK_WINDOW": NECK_WINDOW,
                      "NECK_DISTINCT": NECK_DISTINCT, "WORK_PX": WORK_PX},
           "plants": plants}
    return doc, rows


def render_crowns(doc):
    return json.dumps(doc, indent=1, sort_keys=True) + "\n"


def preview_crowns(rows, outdir):
    os.makedirs(outdir, exist_ok=True)
    T, tiles = 384, []
    for p, size, vs in rows:
        for name, f, c in vs:
            im = Image.open(f).convert("RGBA").resize((T, T))
            bg = Image.new("RGBA", (T, T), (70, 70, 70, 255))
            bg.alpha_composite(im)
            d = ImageDraw.Draw(bg)
            sc = T / WORK_PX
            r0, r1 = c["_rows"]
            u0, u1 = c["crownU"]
            d.rectangle([u0 * T, r0 * sc, u1 * T, (r1 + 1) * sc], outline=(0, 255, 255, 255), width=2)
            gy = (c["_rows"][0] * sc) + c["crownTop"] * T      # the ground line: crown top row + crownTop
            cy = gy - c["crownHeightFactor"] * T
            d.line([0, gy, T, gy], fill=(255, 255, 0, 255), width=2)
            d.line([u0 * T, cy, u1 * T, cy], fill=(255, 0, 255, 255), width=3)
            d.text((4, 4), "%s %s r%.2f h%.2f" % (p["def"], name, c["crownRadiusFactor"], c["crownHeightFactor"]), fill=(255, 255, 0, 255))
            tiles.append(bg.convert("RGB"))
    cols = 5
    sheet = Image.new("RGB", (T * cols, T * ((len(tiles) + cols - 1) // cols)), (0, 0, 0))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * T, (i // cols) * T))
    sheet.save(os.path.join(outdir, "crown_sheet.png"))


# ---- writing ------------------------------------------------------------------------------------------------
def _fmt(v):
    return ("%.4f" % v).rstrip("0").rstrip(".") if v % 1 else "%d" % v


def _room_lines(room):
    return ["          <%s>%s</%s>" % (k, str(room[k]).lower() if isinstance(room[k], bool) else _fmt(room[k]), k) for k in ROOM_KEYS if k in room]


def render_patch(mod, results, room=None):
    L = ['<?xml version="1.0" encoding="utf-8"?>', "<Patch>",
         "  <!-- GENERATED by `%s`. Do not hand-edit; rerun it. -->" % TOOL_CMD,
         "  <!-- HUGE_THINGS_FOOTPRINT_1 (decision taken by question card 2026-10-07 20:05 PDT): the selection rect wraps",
         "       the whole drawn picture; pawns are blocked only where the art touches the ground, by a plant %s+ cells wide." % _fmt(SOLID_MIN_WIDTH),
         "       Owner, 2026-12-29: a huge plant reserves its room; nothing grows in the trunk, only low growth under the crown,",
         "       two huge plants stand a crown apart. Every plant of this mod drawn %s+ cells wide is measured from its own art" % _fmt(HUGE_MIN_WIDTH),
         "       by the tool above. The spacing numbers are the designer's: huge_plant_room.json beside the tool.",
         "",
         "       measuredSize = drawSize.x * visualMax: the full-growth quad the cells were measured in. Per variant",
         "       (Graphic_Random sub-texture, matched by name at runtime): opaqueMin/opaqueMax = visible-pixel box in",
         "       quad coordinates (u left->right, v bottom->top); contact = full-growth ground-contact cells (dx,dz)",
         "       relative to the root cell, unflipped. Runtime mirrors them with the engine's own flipUv and scales",
         "       them with growth (Source/FootprintMath.cs).",
         "",
         "       Gated per def by PatchOperationConditional on its own xpath (absent donor = no-op); the extension <li>",
         "       carries MayRequire=\"mandrake.rm.hugethings\", which the def loader honours on a list element.",
         "       (MayRequire on an Operation would be inert; it is not used there.) -->", ""]
    for plant, size, variants in results:
        L.append("  <!-- %s, %s (%s wide): %s -->" % (plant["def"], plant["label"], _fmt(size),
                 ", ".join("%s %d contact cells" % (v["texture"], len(v["contact"])) for v in variants)))
        L += ['  <Operation Class="PatchOperationConditional">',
              '    <xpath>/Defs/ThingDef[defName="%s"][not(modExtensions/li[@Class="RimMandrake.HugeThings.RM_HugePlantExtension"])]</xpath>' % plant["def"],
              '    <match Class="PatchOperationAddModExtension">',
              '      <xpath>/Defs/ThingDef[defName="%s"]</xpath>' % plant["def"],
              "      <value>",
              '        <li Class="RimMandrake.HugeThings.RM_HugePlantExtension" MayRequire="mandrake.rm.hugethings">',
              "          <measuredSize>%s</measuredSize>" % _fmt(size)]
        L += _room_lines(room_of(mod, plant["def"], size, room))
        L.append("          <variants>")
        for v in variants:
            L += ["            <li>",
                  "              <texture>%s</texture>" % v["texture"],
                  "              <opaqueMin>(%s,%s)</opaqueMin>" % tuple(_fmt(round(x, 4)) for x in v["opaqueMin"]),
                  "              <opaqueMax>(%s,%s)</opaqueMax>" % tuple(_fmt(round(x, 4)) for x in v["opaqueMax"]),
                  "              <contact>"]
            rows = {}
            for dx, dz in v["contact"]:
                rows.setdefault(dz, []).append(dx)
            for dz in sorted(rows):
                L.append("                " + "".join("<li>(%d,%d)</li>" % (dx, dz) for dx in sorted(rows[dz])))
            L += ["              </contact>", "            </li>"]
        L += ["          </variants>", "        </li>", "      </value>", "    </match>", "  </Operation>", ""]
    L.append("</Patch>")
    body = "\n".join(L)
    assert "--" not in body.replace("<!--", "").replace("-->", ""), "an XML comment may not contain a double hyphen"
    return "\n".join(L) + "\n"


def preview(results, outdir):
    os.makedirs(outdir, exist_ok=True)
    tiles = []
    for plant, size, variants in results:
        for v in variants:
            T = 512
            im = Image.open(v["file"]).convert("RGBA").resize((T, T))
            bg = Image.new("RGBA", (T, T), (70, 70, 70, 255))
            bg.alpha_composite(im)
            ov = Image.new("RGBA", (T, T), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)
            c = T / size
            left = 0.5 - size / 2.0
            for dx, dz in v["contact"]:
                x0 = (dx - left) * c
                y1 = T - dz * c
                d.rectangle([x0, y1 - c, x0 + c, y1], fill=(255, 0, 0, 80), outline=(255, 0, 0, 200))
            x0 = (0 - left) * c
            d.rectangle([x0, T - c, x0 + c, T], outline=(255, 255, 0, 255), width=2)
            u0, v0 = v["opaqueMin"]
            u1, v1 = v["opaqueMax"]
            d.rectangle([u0 * T, T - v1 * T, u1 * T, T - v0 * T], outline=(0, 255, 255, 255), width=2)
            bg.alpha_composite(ov)
            d = ImageDraw.Draw(bg)
            d.text((4, 4), "%s %s  %d cells" % (plant["def"], v["texture"], len(v["contact"])), fill=(255, 255, 0, 255))
            bg.convert("RGB").save(os.path.join(outdir, "mask_%s_%s.png" % (plant["def"], v["texture"])))
            tiles.append(bg.convert("RGB"))
    if tiles:
        cols = 4
        sheet = Image.new("RGB", (512 * cols, 512 * ((len(tiles) + cols - 1) // cols)), (0, 0, 0))
        for i, t in enumerate(tiles):
            sheet.paste(t, ((i % cols) * 512, (i // cols) * 512))
        sheet.save(os.path.join(outdir, "mask_sheet.png"))


def giants():
    """The Rot's solid giants."""
    return [p for p in rot_plants() if p["drawSizeX"] * p["visual"][1] >= SOLID_MIN_WIDTH]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--mod", action="append", help="only this mod of src/ (repeatable)")
    ap.add_argument("--folder", help="a mod folder outside src/ (a builder run's copy); its patch is written into it")
    ap.add_argument("--check", action="store_true", help="exit 1 if a patch differs from a fresh measurement")
    ap.add_argument("--preview", metavar="DIR", help="write overlay PNGs (red contact, cyan picture box, yellow root)")
    ap.add_argument("--crowns", action="store_true", help="measure the six day-side giants' crowns into %s" % os.path.basename(CROWNS_JSON))
    a = ap.parse_args(argv)
    if a.crowns:
        return main_crowns(a)
    folders = mod_folders()
    if a.folder:
        f = os.path.abspath(a.folder)
        FIRST_ROOTS.append(os.path.join(f, "Textures"))
        todo = {os.path.basename(f): f}
    else:
        unknown = set(a.mod or []) - set(folders)
        if unknown:
            raise SystemExit("no mod %r in src/" % sorted(unknown))
        todo = {m: d for m, d in folders.items() if not a.mod or m in a.mod}
    src = {m: census.Mod(d) for m, d in folders.items()}
    if not a.mod and not a.folder:
        probe = {"RM_AgariluxPrime", "RM_Nogtyl", "RM_DribblingCap"} - {p["def"] for p in giants()}
        if probe:
            raise SystemExit("sanity probe: cannot see known giants %r" % sorted(probe))
    everything, stale, total = [], 0, 0
    for mod, folder in sorted(todo.items()):
        results = []
        for p in sorted(big_plants(folder, src), key=lambda p: (-p["drawSizeX"] * p["visual"][1], p["def"])):
            size, variants = measure(p)
            results.append((p, size, variants))
            print("%-16s %-30s %5s wide  %s" % (mod, p["def"], _fmt(size),
                  "  ".join("%s:%d" % (v["texture"], len(v["contact"])) for v in variants)))
        path = patch_path(mod, folder)
        if not results:
            if os.path.exists(path):
                raise SystemExit("%s signs up plants, and %s has none drawn %s cells wide: delete the patch" % (path, mod, _fmt(HUGE_MIN_WIDTH)))
            continue
        everything += results
        total += len(results)
        text = render_patch(mod, results)
        if a.check:
            if not os.path.exists(path) or open(path, encoding="utf-8").read() != text:
                print("STALE: %s differs from a fresh measurement; rerun `%s --mod %s`" % (path, TOOL_CMD, mod))
                stale += 1
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("wrote %s (%d plants)" % (path, len(results)))
    if a.preview:
        preview(everything, a.preview)
    print("%d plants, %s" % (total, "%d patches stale" % stale if a.check else "written"))
    return 1 if stale else 0


def main_crowns(a):
    doc, rows = measure_crowns()
    for dn, c in doc["plants"].items():
        print("%-28s %5s wide  radiusFactor %.3f (r %.2f cells)  heightFactor %.3f (hc %.2f cells)  %d variants" % (
            dn, _fmt(c["fullGrowthSize"]), c["crownRadiusFactor"], c["crownRadiusCells"], c["crownHeightFactor"],
            c["crownHeightCells"], len(c["variants"])))
    if a.preview:
        preview_crowns(rows, a.preview)
    text = render_crowns(doc)
    if a.check:
        cur = open(CROWNS_JSON, encoding="utf-8").read() if os.path.isfile(CROWNS_JSON) else ""
        if cur != text:
            print("STALE: %s differs from a fresh measurement; rerun `%s --crowns`" % (CROWNS_JSON, TOOL_CMD))
            return 1
        print("CURRENT: %s" % CROWNS_JSON)
        return 0
    with open(CROWNS_JSON, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("wrote %s (%d giants)" % (CROWNS_JSON, len(doc["plants"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
