#!/usr/bin/env python3
"""facing_set_sheet.py — one review PNG per creature facing set, for the owner to judge.

A facing set is the side view (east), front view (south) and back view (north) of one creature texture. The sheet
shows, top to bottom: a header (name, def, texture, in-game size, notes), the CANON ROW, one band per row of
pictures (each whole canvas fitted into a tile, labelled), each row again at true in-game size beside a vanilla
human, and a footer.

The canon row (owner, 2026-11-28; design/RimMandrake/standing_rulings.md §Canon stands beside every creature picture
he judges) shows the creature's canon pictures from design/RimStarWars/canon_references/<slug>/, resolved from the
def by art/subject.py, or a slug that the spec names (a morph of a canon creature). A creature with no canon folder
gets the row with the words "no canon in the library". The row is never left out.

Ported from the one-off composer of RIMMANDRAKE_BUILD_PICK_SHEET_CAPPED_FACINGS_HE_ASKED_FOR_PNG
(D:\\ClaudeWork\\scratch\\fcs\\compose.py, 2026-11-28), which built the 42 capped facing-set sheets.

Usage:
  facing_set_sheet.py build --spec <spec.json>       draw one sheet; prints the PNG path, writes <png>.facts.json
  facing_set_sheet.py installed <texPath>            print the installed views of a texture as a spec row (JSON)

A spec is JSON: {num, title, def, texPath, mod, drawSize?: [x, y], notes?: [{head?, text, colour?}],
canon?: {slug?, note?, first?: [file names shown first], labels?: {file name: words shown under it}},
header?: [lines in place of the def, texture and size lines],
rows: [{title, true_size?: bool, tiles: [{view, path, tag, short?, colour?: gold|dim|red|green}]}], out}.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

import scale_panel as SP  # noqa: E402

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
W = 1200
BG = (24, 22, 19, 255)
TILE_BG = (92, 88, 80, 255)
COLOURS = {"gold": (240, 196, 90), "red": (235, 110, 95), "text": (225, 218, 205), "dim": (165, 158, 145),
           "green": (140, 205, 120)}
VIEWS = ["east", "south", "north"]
VIEW_NAME = {"east": "side view (east)", "south": "front view (south)", "north": "back view (north)"}


def f(sz, bold=False):
    return ImageFont.truetype(BOLD if bold else FONT, sz)


def col(name):
    return COLOURS.get(name or "text", COLOURS["text"])


def sha12(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:12]


def wrap(d, text, font, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def checker(w, h, s=16):
    im = Image.new("RGBA", (w, h), TILE_BG)
    d = ImageDraw.Draw(im)
    for y in range(0, h, s):
        for x in range(0, w, s):
            if (x // s + y // s) % 2:
                d.rectangle([x, y, x + s - 1, y + s - 1], fill=(104, 100, 92, 255))
    return im


def tile(img, tw, th, label1, label2, col2):
    """The whole picture fitted into tw x th (never cropped), two labels under it."""
    lab_h = 66
    t = Image.new("RGBA", (tw, th + lab_h), BG)
    t.alpha_composite(checker(tw, th), (0, 0))
    d = ImageDraw.Draw(t)
    if img is not None:
        im = img.convert("RGBA")
        s = min(tw / im.width, th / im.height)
        im2 = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
        t.alpha_composite(im2, ((tw - im2.width) // 2, (th - im2.height) // 2))
    else:
        d.text((12, th // 2 - 30), "file missing", font=f(26, True), fill=COLOURS["red"])
    d.text((4, th + 4), label1, font=f(22, True), fill=COLOURS["text"])
    d.text((4, th + 34), label2, font=f(20, True), fill=col2)
    return t


def band(title, tiles):
    b = Image.new("RGBA", (W, 50 + max([t.height for t in tiles] or [0]) + 10), BG)
    bd = ImageDraw.Draw(b)
    bd.text((20, 10), title, font=f(30, True), fill=COLOURS["text"])
    x = 20
    for t in tiles:
        b.alpha_composite(t, (x, 50))
        x += t.width + 20
    return b


def text_band(title, lines, colour="red"):
    b = Image.new("RGBA", (W, 2000), BG)
    bd = ImageDraw.Draw(b)
    bd.text((20, 10), title, font=f(30, True), fill=COLOURS["text"])
    y = 52
    for t in lines:
        for ln in wrap(bd, t, f(24), W - 40):
            bd.text((20, y), ln, font=f(24), fill=col(colour))
            y += 32
    return b.crop((0, 0, W, y + 10))


def true_scale_label(t):
    view = t.get("view") or ""
    return VIEW_NAME.get(view, view).split(" (")[0] + (f" ({t['short']})" if t.get("short") else "")


def true_scale_columns(dx, ppc, label_widths):
    """Yield each sprite's left edge and the right edge of its sprite or label."""
    x = max(round(1.25 * ppc), 80)
    quad_width = max(1, round(dx * ppc))
    step = round((max(dx, 1.0) + 0.25) * ppc)
    for width in label_widths:
        yield x, x + max(quad_width, width + 2)
        x += max(step, width + 24)


def true_scale_ppc(dx, rows):
    """Use the actual column positions to find a common scale for every row."""
    font = f(20, True)
    widths = [[round(font.getlength(label)) for label in row] for row in rows]
    for ppc in range(128, 0, -1):
        if all(right <= W - 40 for row in widths for _, right in true_scale_columns(dx, ppc, row)):
            return ppc
    return 1


def true_scale_row(items, ds, title, ppc=None):
    """Human and each picture at one scale, mapping the full canvas to the drawSize quad."""
    dx, dy = ds
    labels = [lab for _, lab, _ in items]
    if ppc is None:
        ppc = true_scale_ppc(dx, [labels])
    hum, hm, hoff = SP.human_sprite(ppc)
    qw, qh = max(1, round(dx * ppc)), max(1, round(dy * ppc))
    hum_h = hm + hoff
    H = max(hum_h, qh) + 20
    sc = Image.new("RGBA", (W - 40, H + 34), SP.TERRAIN + (255,))
    d = ImageDraw.Draw(sc)
    line = tuple(max(0, c - 26) for c in SP.TERRAIN) + (255,)
    base = H - 10
    for gx in range(0, sc.width, ppc):
        d.line([(gx, 0), (gx, base)], fill=line)
    for gy in range(base, -1, -ppc):
        d.line([(0, gy), (sc.width, gy)], fill=line)
    sc.alpha_composite(hum, (0, base - hum_h))
    d.rectangle([0, base, sc.width, sc.height], fill=(18, 16, 13, 255))
    d.text((2, base + 4), "human", font=f(20), fill=COLOURS["dim"])
    font = f(20, True)
    columns = true_scale_columns(dx, ppc, [round(font.getlength(lab)) for lab in labels])
    for (im, lab, c), (x, _) in zip(items, columns):
        if im is not None:
            sc.alpha_composite(SP._premul_resize(im.convert("RGBA"), qw, qh), (x, base - qh))
        d.text((x + 2, base + 4), lab, font=font, fill=c)
    head = Image.new("RGBA", (W - 40, 40), BG)
    hd = ImageDraw.Draw(head)
    text = title + f"  ({ppc} px per cell)"
    size = next((s for s in range(24, 13, -1) if hd.textlength(text, font=f(s, True)) <= W - 40), 14)
    hd.text((0, 6), text, font=f(size, True), fill=COLOURS["text"])
    out = Image.new("RGBA", (W - 40, head.height + sc.height), BG)
    out.alpha_composite(head, (0, 0))
    out.alpha_composite(sc, (0, head.height))
    b = Image.new("RGBA", (W, out.height + 16), BG)
    b.alpha_composite(out, (20, 8))
    return b, ppc


def draw_size(tex):
    """Largest drawSize of any lifeStage graphic that uses tex, from the live def dump; (None, why) when absent."""
    res = SP.Resolver()
    best, src = None, None
    for n, js in res.db.execute("select def_name, json from defs where def_type='PawnKindDef' and json like ?",
                                (f'%{tex}%',)):
        fl = json.loads(js)["fields"]
        alts = [g.get("texPath") for g in (fl.get("alternateGraphics") or []) if isinstance(g, dict)]
        for st in fl.get("lifeStages") or []:
            for key, g in (st or {}).items():
                if isinstance(g, dict) and g.get("texPath") == tex and g.get("drawSize"):
                    v = SP._vec(g["drawSize"])
                    if best is None or v[0] > best[0]:
                        best, src = v, f"PawnKindDef {n}, {key}, live def dump {res.captured[:10]}"
            bg = (st or {}).get("bodyGraphicData") or {}
            if tex in alts and bg.get("drawSize"):
                v = SP._vec(bg["drawSize"])
                if best is None or v[0] > best[0]:
                    best, src = v, f"PawnKindDef {n}, alternate graphic (body size), live def dump {res.captured[:10]}"
    return best, src


def installed_row(tex):
    """The installed views of tex from the art ledger (art.py status): LIVE file, kept (PROTECTED) or not."""
    # hang guard, not a speed bar: art.py status took about 7 s under load (2026-11-28); 600 s is far past it
    out = subprocess.run(["python3", str(HERE / "art.py"), "status", tex], capture_output=True, text=True,
                         cwd=REPO, timeout=600).stdout
    live = [{"mod": m.group(1), "file": m.group(2), "sha": m.group(3), "protected": bool(m.group(4))}
            for m in re.finditer(r"^\s+LIVE\s+(\S+)\s+(\S+)\.png\s+([0-9a-f]{12})(\s+PROTECTED)?", out, re.M)]
    prot = {r["mod"] for r in live if r["protected"]}
    if len({r["mod"] for r in live}) > 1 and prot:
        live = [r for r in live if r["mod"] in prot]
    tiles = []
    for v in VIEWS:
        row = next((r for r in live if r["file"].endswith("_" + v)), None)
        hits = sorted(REPO.glob(f"src/*/{row['mod']}/Textures/{tex}_{v}.png")) if row else []
        p = hits[0] if hits else None
        tag = ("the picture you kept" if row and row["protected"] else "installed (not kept)") if row else "not installed"
        if p and row and sha12(p) != row["sha"]:
            tag += f" (file {sha12(p)} is not the ledger's {row['sha']})"
        tiles.append({"view": v, "path": str(p) if p else None, "tag": tag,
                      "colour": "gold" if row and row["protected"] else "dim"})
    return {"title": "Installed in the game now", "true_size": True, "tiles": tiles}


CANON_MAX = 4
NO_CANON = "no canon in the library"


def canon_pictures(def_name, canon_root=None, slug=None):
    """-> (slug or None, [image paths], how). slug from the spec wins; else art/subject.py resolves the def."""
    import subject as S
    world = S.World(canon_root=canon_root, read_jobs=False)
    if slug:
        if not (world.canon_root / slug / "description.md").exists():
            return None, [], f"the spec names canon entry {slug!r}, which the library does not have"
        return slug, world.canon_payload(slug)["images"], f"named by the sheet's spec ({slug})"
    r = S.resolve_canon(def_name, world=world)
    if not r.get("slug"):
        return None, [], f"searched for {def_name}: INDEX.md defNames, entry folder names, base species"
    return r["slug"], r["images"], f"{r['match']} match: {r.get('evidence')}"


def canon_band(spec, canon_root=None):
    """The canon row: (image, facts). Never absent: a creature with no canon folder says so."""
    c = spec.get("canon") or {}
    slug, imgs, how = canon_pictures(spec.get("def"), canon_root, c.get("slug"))
    if not imgs:
        lines = [NO_CANON + "." + (f" ({how})" if how else "")]
        if slug:
            lines = [NO_CANON + f": the entry {slug} holds no picture."]
        if c.get("note"):
            lines.append(c["note"])
        # no pictures: the heading names no source (an invented creature has none; the line below says so)
        return (text_band("Canon", lines),
                {"kind": "canon", "title": "Canon", "heading": "Canon", "slug": slug, "images": [], "text_lines": lines,
                 "how": how})
    first = c.get("first") or []
    imgs = sorted(imgs, key=lambda p: (Path(p).name not in first,
                                       first.index(Path(p).name) if Path(p).name in first else 0, Path(p).name))
    shown, more = imgs[:CANON_MAX], len(imgs) - CANON_MAX
    n = len(shown)
    tw = (W - 40 - 20 * (n - 1)) // n
    th = 300
    tiles = []
    for p in shown:
        name = Path(p).name
        era = "legends" if "legends" in name else ("canon" if "canon" in name else "other source")
        cap = max(8, tw // 13)
        said = (c.get("labels") or {}).get(name)
        name1 = said or name
        tiles.append(tile(Image.open(p), tw, th, name1 if len(name1) <= cap else name1[:cap - 1] + "…",
                          "" if said else era + (" (he named it)" if name in first else ""), COLOURS["green"]))
    title = f"Canon: canon_references/{slug}/"
    b = band(title, tiles)
    lines = []
    if more > 0:
        lines.append(f"{more} more picture(s) in the folder, not shown.")
    if c.get("note"):
        lines.append(c["note"])
    if lines:
        extra = Image.new("RGBA", (W, 2000), BG)
        ed = ImageDraw.Draw(extra)
        y = 0
        for t in lines:
            for ln in wrap(ed, t, f(22), W - 40):
                ed.text((20, y), ln, font=f(22), fill=COLOURS["dim"])
                y += 29
        out = Image.new("RGBA", (W, b.height + y + 8), BG)
        out.alpha_composite(b, (0, 0))
        out.alpha_composite(extra.crop((0, 0, W, y + 8)), (0, b.height))
        b = out
    return b, {"kind": "canon", "title": title, "slug": slug, "images": shown, "text_lines": lines, "how": how}


def build(spec, canon_root=None):
    """Draw the sheet that spec describes into spec['out']; return the facts of what was drawn."""
    facts = {"num": spec.get("num"), "def": spec.get("def"), "texPath": spec.get("texPath"), "bands": []}
    ds, dsrc = (tuple(spec["drawSize"]), "the spec") if spec.get("drawSize") else draw_size(spec["texPath"])
    parts = []
    head = Image.new("RGBA", (W, 3000), BG)
    hd = ImageDraw.Draw(head)
    y = 16
    hdr = [(f"{int(spec.get('num') or 0):02d}  {spec.get('title') or spec.get('def')}", f(40, True), COLOURS["gold"]),
           (f"def {spec.get('def')}  ·  mod {spec.get('mod')}  ·  texture {spec.get('texPath')}", f(20), COLOURS["dim"]),
           ((f"in-game size: {ds[0]:g} × {ds[1]:g} cells ({dsrc})" if ds else
             "in-game size: NOT MEASURED (no lifeStage in the live def dump uses this texture)"), f(20), COLOURS["dim"])]
    if spec.get("header"):
        hdr = hdr[:1] + [(t, f(20), COLOURS["dim"]) for t in spec["header"]]
    for t, fo, c in hdr:
        for ln in wrap(hd, t, fo, W - 40):
            hd.text((20, y), ln, font=fo, fill=c)
            y += fo.size + 8
    for n in spec.get("notes") or []:
        y += 6
        if n.get("head"):
            for ln in wrap(hd, n["head"], f(24, True), W - 40):
                hd.text((20, y), ln, font=f(24, True), fill=col(n.get("colour") or "red"))
                y += 32
        for ln in wrap(hd, n.get("text", ""), f(22), W - 40):
            hd.text((20, y), ln, font=f(22), fill=COLOURS["text"])
            y += 29
    parts.append(head.crop((0, 0, W, y + 10)))
    cb, cfacts = canon_band(spec, canon_root)
    parts.append(cb)
    facts["bands"].append(cfacts)

    side = 373
    rows = spec.get("rows") or []
    true_labels = [[true_scale_label(t) for t in row.get("tiles") or []] for row in rows if row.get("true_size")]
    ppc = true_scale_ppc(ds[0], true_labels) if ds and true_labels else None
    for row in rows:
        tiles, items = [], []
        for t in row.get("tiles") or []:
            p = t.get("path")
            im = Image.open(p) if p and Path(p).exists() else None
            label = VIEW_NAME.get(t.get("view"), t.get("view") or "")
            tiles.append(tile(im, side, side, label, t.get("tag") or "", col(t.get("colour"))))
            items.append((im, true_scale_label(t), col(t.get("colour"))))
        parts.append(band(row["title"], tiles))
        facts["bands"].append({"kind": "pictures", "title": row["title"],
                               "images": [t.get("path") for t in row.get("tiles") or []]})
        if row.get("true_size") and ds:
            caption = f"True size: {row['title'][:1].lower()}{row['title'][1:]}, beside a vanilla human"
            r, row_ppc = true_scale_row(items, ds, caption, ppc)
            parts.append(r)
            facts["bands"].append({"kind": "true_size", "title": row["title"], "caption": caption, "ppc": row_ppc})

    foot = Image.new("RGBA", (W, 70), BG)
    fd = ImageDraw.Draw(foot)
    fd.text((20, 10), "The game draws the west view as a mirror of the side view. The tiles show each whole canvas;",
            font=f(18), fill=COLOURS["dim"])
    fd.text((20, 36), "the true-size rows map the whole canvas onto the in-game size, as the engine does.",
            font=f(18), fill=COLOURS["dim"])
    parts.append(foot)
    out = Image.new("RGBA", (W, sum(p.height for p in parts)), BG)
    yy = 0
    for p in parts:
        out.alpha_composite(p, (0, yy))
        yy += p.height
    dst = Path(spec["out"])
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.convert("RGB").save(dst, optimize=True)
    facts.update({"png": str(dst), "drawSize": ds, "drawSizeSource": dsrc})
    Path(str(dst) + ".facts.json").write_text(json.dumps(facts, indent=1))
    return facts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--spec", required=True)
    i = sub.add_parser("installed")
    i.add_argument("tex")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        facts = build(json.loads(Path(a.spec).read_text()))
        print(facts["png"])
    else:
        print(json.dumps(installed_row(a.tex), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
