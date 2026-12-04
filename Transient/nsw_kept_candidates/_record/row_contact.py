"""One contact image per sheet row, from the sheet's own img files: each column's S/E/N/W, then the offered candidates.
Usage: row_contact.py <sheet folder> <out folder>   (reads narrow_back_views_kept*.html in the folder; writes nothing there)"""
import json, re, sys
from pathlib import Path
from PIL import Image, ImageDraw

root = Path(sys.argv[1]); out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
sheet = next(root.glob("narrow_back_views_kept*.html"))
items = json.loads(re.search(r'<script id="ITEMS"[^>]*>(.*?)</script>', sheet.read_text(), re.S).group(1))
T = 150; BG = (93, 76, 62, 255)


def tile(p):
    im = Image.open(p).convert("RGBA"); im.thumbnail((T, T)); c = Image.new("RGBA", (T, T), BG)
    c.alpha_composite(im, ((T - im.width) // 2, (T - im.height) // 2)); return c


index = []
for it in items:
    lines = []
    for g in it["graphics"]:
        for c in g["cols"]:
            faces = c.get("faces", {})
            tiles = []
            for f in ("south", "east", "north", "west"):
                sha = faces.get(f)
                p = it.get("fulls", {}).get(sha) if sha else None
                tiles.append((f, tile(root / p) if p and (root / p).is_file() else None))
            lab = f"{c.get('letter','?')} {c.get('kind','')} {c.get('label','')} [{g['key'].split('/')[-1]}]"
            lines.append((lab[:90], tiles))
    for r in (it.get("scale") or {}).get("refs", []):
        p = r.get("full") or r.get("img")
        im = Image.open(root / p).convert("RGBA"); im.thumbnail((T * 3, T))
        lines.append((f"OFFERED WIDENED (true-scale panel, human beside): {Path(r['path']).name}", [("panel", im)]))
    W = max([4 * (T + 8) + 8] + [sum((t.width if t else T) + 8 for _, t in tl) + 8 for _, tl in lines])
    H = sum(T + 26 for _ in lines) + 30
    can = Image.new("RGBA", (W, H), (30, 30, 30, 255)); d = ImageDraw.Draw(can)
    q = it.get("question") or {}
    d.text((6, 6), f"{it['id']} ({it['label']}) prefill={q.get('prefill')} | {q.get('context','')}"[:130], fill="white")
    y = 30
    for lab, tl in lines:
        d.text((6, y), lab, fill=(255, 220, 120)); y += 16; x = 8
        for f, t in tl:
            if t is None:
                d.rectangle([x, y, x + T, y + T], outline=(90, 90, 90)); d.text((x + 4, y + 4), f"no {f}", fill="grey")
                x += T + 8; continue
            can.alpha_composite(t, (x, y))
            if f != "panel":
                d.text((x + 3, y + 2), f[0].upper(), fill="white")
            x += t.width + 8
        y += T + 10
    fn = out / f"{it['id']}.png"; can.convert("RGB").save(fn)
    index.append({"row": it["id"], "label": it["label"], "image": str(fn), "prefill": q.get("prefill"),
                  "context": q.get("context"), "rulings": [r.get("note", "")[:300] for r in it.get("rulings", [])],
                  "canon": it.get("canonTag"), "description": (it.get("desc") or {}).get("description", "")[:300]})
(out / "index.json").write_text(json.dumps(index, indent=1)); print(len(index), "rows")
