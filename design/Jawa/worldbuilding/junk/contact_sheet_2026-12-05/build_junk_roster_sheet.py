"""Contact sheet of the junk roster (design/Jawa/worldbuilding/junk/junk_roster.json): every kept def of every kind,
every picture variant, at play zoom on a sand ground, with the label the player reads.

Usage: python3 build_sheet.py <repo root> <out dir>
Art sources, in order:
  - the StarWarsPatches reskin (AncientJunk_StarWarsReskin.xml texPath overrides) -> repo PNGs;
  - our own mods' defs -> repo PNGs under src/**/Textures;
  - vanilla/DLC defs (1.7 Data/*/Defs XML) -> the 1.6 resources.assets/bundle extraction cache of 2026-09-10
    (observed/inventory/bundle_textures on the D: mirror), because 1.7 ships its art as BC7 .dds.split in Assets.zip,
    which no tool here decodes. The variant names of a Graphic_Random folder come from the 1.7 Assets.zip namelist.
Writes: sheet_<n>.png pages, index.csv (kind, defName, label, texPath, source, file), missing.csv.
"""
import csv
import glob
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageFont

ROOT, OUT = sys.argv[1], sys.argv[2]
GAME = "/mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld"
CACHE = "/mnt/d/Luke/dev/RimMandrake/observed/inventory/bundle_textures"
PX = 48            # px per cell of drawSize on the sheet (play zoom is 32; 48 keeps small junk legible)
GROUND = (138, 118, 88, 255)
os.makedirs(OUT, exist_ok=True)

roster = json.load(open(os.path.join(ROOT, "design/Jawa/worldbuilding/junk/junk_roster.json")))


# ---- defs: game XML (1.7) and our repo, with ParentName merging of graphicData and label --------------------------
def parse_defs(files, source):
    out = {}
    for f in files:
        try:
            r = ET.parse(f).getroot()
        except Exception:
            continue
        for d in r.iter("ThingDef"):
            key = d.findtext("defName") or ("@" + (d.get("Name") or ""))
            if key == "@":
                continue
            out.setdefault(key, (d, source, f))
            if d.get("Name"):
                out.setdefault("@" + d.get("Name"), (d, source, f))
    return out


game_files = glob.glob(os.path.join(GAME, "Data", "*", "Defs", "**", "*.xml"), recursive=True)
repo_files = (glob.glob(os.path.join(ROOT, "src", "**", "Defs", "**", "*.xml"), recursive=True)
              + glob.glob(os.path.join(ROOT, "src", "**", "Patches", "**", "*.xml"), recursive=True))
DEFS = parse_defs(game_files, "vanilla")
OURS = parse_defs(repo_files, "ours")


def lookup(name):
    return OURS.get(name) or DEFS.get(name)


def resolved(name, depth=0):
    """-> dict texPath, graphicClass, drawSize, label for a defName (or @Parent), parents first."""
    hit = lookup(name)
    if not hit or depth > 12:
        return {}
    d, src, f = hit
    base = resolved("@" + d.get("ParentName"), depth + 1) if d.get("ParentName") else {}
    res = dict(base)
    g = d.find("graphicData")
    if g is not None:
        for k in ("texPath", "graphicClass", "drawSize"):
            v = g.findtext(k)
            if v:
                res[k] = v.strip()
    if d.findtext("label"):
        res["label"] = d.findtext("label").strip()
    res.setdefault("source", src)
    if not name.startswith("@"):
        res["source"], res["file"] = src, f
    return res


# ---- the patches that change what the player sees -------------------------------------------------------------------
reskin = open(os.path.join(ROOT, "src/RimStarWars/StarWarsPatches/Patches/AncientJunk_StarWarsReskin.xml")).read()
RESKIN_TEX = dict(re.findall(r'ThingDef\[defName="(\w+)"\]/graphicData/texPath</xpath>\s*<value><texPath>([^<]+)<', reskin))
RESKIN_LABEL = dict(re.findall(r'ThingDef\[defName="(\w+)"\]/label</xpath>\s*<value><label>([^<]+)<', reskin))
TEXT = {k: v.get("label") for k, v in (roster.get("text") or {}).items()}

# ---- picture resolvers ---------------------------------------------------------------------------------------------
repo_tex_dirs = [p for p in glob.glob(os.path.join(ROOT, "src", "**", "Textures"), recursive=True)]
SIDES = ("_south", "", "_east", "_north")


def repo_pictures(tex):
    for td in repo_tex_dirs:
        base = os.path.join(td, tex)
        if os.path.isdir(base):
            fs = sorted(p for p in glob.glob(os.path.join(base, "*.png")) if not re.search(r"_(north|east|west)\.png$|_m\.png$", p))
            if fs:
                return fs
        for s in SIDES:
            if os.path.isfile(base + s + ".png"):
                return [base + s + ".png"]
    return []


cache_by_name = {}
with open(os.path.join(CACHE, "index.csv")) as fh:
    for r in csv.DictReader(fh):
        if r["sourceKey"].startswith("ludeon."):
            cache_by_name.setdefault(r["m_Name"].lower(), os.path.join(CACHE, r["file"]))
# the 1.6 Biotech AssetBundle left in ArchSmall's install (resources_biotech, June 2026): the exostrider remains,
# which the 2026-09-10 cache lacks; extracted by ex_bt.py beside this script
for f in glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "biotech", "*.png")):
    cache_by_name.setdefault(os.path.splitext(os.path.basename(f))[0].lower(), f)
zip_names = set()
for z in [os.path.join(GAME, "Assets.zip")] + glob.glob(os.path.join(GAME, "Data", "*", "Assets.zip")):
    for n in zipfile.ZipFile(z).namelist():
        m = re.match(r"(?:Resources/)?Textures/(.+?)\.(?:png|psd)\.dds(?:\.split)?$", n)
        if m:
            zip_names.add(m.group(1))


def vanilla_pictures(tex):
    variants = sorted(n for n in zip_names if n.startswith(tex + "/") and "/" not in n[len(tex) + 1:])
    names = []
    if variants:
        names = [v.rsplit("/", 1)[1] for v in variants if not re.search(r"_(north|east|west|m)$", v)]
        if not names:   # a Graphic_Random of Graphic_Multi pieces with no south: show each piece's north
            names = [v.rsplit("/", 1)[1] for v in variants if v.endswith("_north")]
    else:
        leaf = tex.rsplit("/", 1)[-1]
        for s in SIDES:
            if (tex + s) in zip_names or (leaf + s).lower() in cache_by_name:
                names = [leaf + s]
                break
    return [cache_by_name[n.lower()] for n in names if n.lower() in cache_by_name], names


# ---- build rows ----------------------------------------------------------------------------------------------------
rows, missing = [], []
for kind in roster["kinds"]:
    for dn in kind["defs"]:
        info = resolved(dn)
        tex = RESKIN_TEX.get(dn) or info.get("texPath")
        label = RESKIN_LABEL.get(dn) or TEXT.get(dn) or info.get("label") or "?"
        src = "reskin" if dn in RESKIN_TEX else info.get("source", "?")
        pics = []
        if tex:
            pics = repo_pictures(tex)
            if not pics:
                pics, _ = vanilla_pictures(tex)
                if pics and src == "reskin":
                    src = "reskin-missing->vanilla"
        try:
            ds = [float(x) for x in re.findall(r"[\d.]+", info.get("drawSize") or "")] or [1.0, 1.0]
        except ValueError:
            ds = [1.0, 1.0]
        if len(ds) == 1:
            ds = ds * 2
        if not pics:
            missing.append({"kind": kind["id"], "defName": dn, "texPath": tex or "", "source": src,
                            "why": "no_texPath" if not tex else "no_picture_found"})
        rows.append({"kind": kind["id"], "kind_name": kind.get("name", kind["id"]), "skin": kind.get("skin", ""),
                     "defName": dn, "label": label, "texPath": tex or "", "source": src, "pics": pics, "ds": ds})

# ---- render --------------------------------------------------------------------------------------------------------
try:
    FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
    BOLD = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 17)
except OSError:
    FONT = BOLD = ImageFont.load_default()

W, MAXPIC = 2400, 99     # page width; at most this many variant pictures shown per def (the count is printed)
pages, page, y = [], None, 0


def new_page():
    global page, y
    if page is not None:
        pages.append(page)
    page = Image.new("RGBA", (W, 3000), (40, 32, 26, 255))
    y = 10


def cell_img(p, ds):
    im = Image.open(p).convert("RGBA")
    tw, th = max(16, int(ds[0] * PX)), max(16, int(ds[1] * PX))
    im.thumbnail((tw, th), Image.LANCZOS)
    bg = Image.new("RGBA", (tw, th), GROUND)
    bg.alpha_composite(im, ((tw - im.width) // 2, (th - im.height) // 2))
    return bg


index = []
new_page()
for kind in roster["kinds"]:
    krows = [r for r in rows if r["kind"] == kind["id"]]
    if y > 2500:
        new_page()
    ImageDraw.Draw(page).text((10, y), "%s  (%s)  -  skin: %s" % (kind.get("name", kind["id"]), kind["id"], kind.get("skin", "")),
                              fill=(240, 220, 170, 255), font=BOLD)
    y += 26
    x, rowh = 10, 0
    for r in krows:
        imgs = [cell_img(p, r["ds"]) for p in r["pics"][:MAXPIC]] or [Image.new("RGBA", (64, 64), (120, 0, 120, 255))]
        bw = max(sum(i.width + 4 for i in imgs), 190)
        bh = max(i.height for i in imgs) + 34
        if x + bw > W - 10:
            x, y = 10, y + rowh + 10
            rowh = 0
        if y + bh > 2990:
            new_page()
            x, rowh = 10, 0
        cx = x
        for i, p in zip(imgs, r["pics"][:MAXPIC] or [""]):
            page.alpha_composite(i, (cx, y))
            index.append({"page": len(pages) + 1, "kind": r["kind"], "defName": r["defName"], "label": r["label"],
                          "texPath": r["texPath"], "source": r["source"], "file": p})
            cx += i.width + 4
        dr = ImageDraw.Draw(page)
        more = " (+%d more)" % (len(r["pics"]) - MAXPIC) if len(r["pics"]) > MAXPIC else ""
        dr.text((x, y + bh - 32), r["defName"] + more, fill=(200, 200, 200, 255), font=FONT)
        dr.text((x, y + bh - 16), '"%s"  [%s]' % (r["label"], r["source"]), fill=(250, 235, 160, 255), font=FONT)
        x += bw + 14
        rowh = max(rowh, bh)
    y += rowh + 20
pages.append(page)
for i, p in enumerate(pages, 1):
    bbox = p.getbbox()
    p = p.crop((0, 0, W, min(3000, max(400, y + 20 if i == len(pages) else 3000))))
    p.convert("RGB").save(os.path.join(OUT, "junk_roster_sheet_%d.png" % i))
with open(os.path.join(OUT, "index.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, ["page", "kind", "defName", "label", "texPath", "source", "file"])
    w.writeheader()
    w.writerows(index)
with open(os.path.join(OUT, "missing.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, ["kind", "defName", "texPath", "source", "why"])
    w.writeheader()
    w.writerows(missing)
print("defs %d, pictures placed %d, defs with no picture %d, pages %d" % (
    len(rows), len(index), len(missing), len(pages)))
for m in missing:
    print("MISSING", m)
