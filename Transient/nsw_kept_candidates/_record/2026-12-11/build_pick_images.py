#!/usr/bin/env python3
"""Owner look 2026-12-11: one clean pick image per page for the kept narrow-view decisions (item
RIMMANDRAKE_WIDEN_BACK_VIEWS_DRAWN_NARROWER_THAN_FRONT). Reads the built sheet's ITEMS (its live pictures and the
facing_scale_lint context of each row) and sheet_refs.json (the widened candidates), writes the pick images and
pick_map.json (number -> row, textures, candidate files with their art-store shas).

    build_pick_images.py <items.json> <sheet folder with img/> <repo root> <out dir> <work dir>

items.json is the ITEMS list of the built sheet (keys id, label, graphics, fulls, question).
"""
import hashlib, json, re, sys
from pathlib import Path
from PIL import Image, ImageDraw

items_file, imgroot, repo, out, work = (Path(a) for a in sys.argv[1:6])
sys.path.insert(0, str(repo / "src/RimMandrake/Utils/art"))
import pick_image as PI  # noqa: E402
import art_sheet as AS  # noqa: E402

REC = repo / "Transient/nsw_kept_candidates/_record"
items = json.loads(items_file.read_text())
refs = json.loads((REC / "sheet_refs.json").read_text())
qdoc = json.loads((REC / "sheet_question.json").read_text())
BOX = 330
GAP = 10
F = PI._font(24)
FS = PI._font(21)
NOTES = {   # measured context from the pre-review of 2026-12-04, one plain line each
    "RSW_Borcatu": "The width gap comes from the tail sticking out sideways on one view; the bodies look about as wide.",
    "RSW_Scurrier": "The width gap comes mostly from the long tail swept sideways on the front view; the bodies look about as wide.",
    "RM_Iliss": "The odd view looks like the back (a bulky armoured blob); the front is thin like the side view.",
    "RM_Excretor": "Your answer also covers the FeralNerf pictures (their back is narrow too).",
    "RSW_Gorg": "Other Gorg colour sets also have a narrow back; your answer here covers only the set shown.",
    "RM_SumpMouse": "You asked for a less mouse-like, more alien SumpMouse (still owed); a redraw of the front would also have to do that.",
    "RM_Vennick": "You asked for a line of little mite-orange Vennick (still owed); a redraw of the front would also have to do that.",
}
REASON = [("a blind judge refused the widened copy", "the judge refused a plain enlargement"),
          ("the enlarged view would not fit its canvas", "an enlarged copy would not fit its picture frame"),
          ("an enlargement this large loses detail", "an enlargement this large would be blurry"),
          ("the narrow view is a different drawing, not a scale error", "the narrow view is a different drawing"),
          ("width/E after rescale", "an enlargement would then be out of proportion with the side view")]


def parse_context(ctx):
    ctx = re.split(r" Your answer also covers", ctx)[0]
    tex = []
    for seg in ctx.split(" | "):
        m = re.match(r"([A-Za-z0-9_]+)(?: \([^)]*\))?: N:S width ([0-9.]+); (.*)", seg.strip())
        if not m:
            continue
        name, w, rest = m.group(1), float(m.group(2)), m.group(3)
        o = re.match(r"offered (north|south) x([0-9.]+)", rest)
        if o:
            tex.append({"name": name, "ratio": w, "kind": "widen", "facing": o.group(1), "factor": float(o.group(2))})
        else:
            f = re.search(r"redraw of the (north|south)", rest)
            why = "; ".join(b for a, b in REASON if a in rest)
            tex.append({"name": name, "ratio": w, "kind": "redraw", "facing": f.group(1) if f else "north", "why": why})
    return tex


def live_faces(it, key):
    for g in it["graphics"]:
        if g["key"].split("/")[-1] == key:
            cols = [c for c in g["cols"] if c.get("kind") == "live"]
            win = next((c for c in cols if c.get("winner")), cols[0] if cols else None)
            if win:
                return {f: imgroot / "img" / Path(it["fulls"][sha]).name for f, sha in win["faces"].items() if sha in it.get("fulls", {})}
    return {}


NORM = 512


def norm(path):
    """The picture on a NORM canvas: the game draws every facing of one graphic on one quad, so each canvas is
    scaled to the same size before views are compared."""
    a = Image.open(path).convert("RGBA")
    k = NORM / max(a.size)
    return a.resize((max(1, round(a.width * k)), max(1, round(a.height * k))), Image.LANCZOS)


def tiles_of(pics):
    """pics: [(path or None, label, sub)] of one texture. One common crop around every view, one scale: relative
    sizes stay true and the creature fills the tile."""
    ims = [norm(p) if p else None for p, _, _ in pics]
    boxes = [i.getchannel("A").point(lambda v: 255 if v > 16 else 0).getbbox() for i in ims if i]
    boxes = [b for b in boxes if b]
    out = []
    if boxes:
        x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
        x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
        k = (BOX - 16) / max(x1 - x0, y1 - y0)
    for (path, label, sub), im in zip(pics, ims):
        t = Image.new("RGBA", (BOX, BOX + 70), PI.PANEL + (255,))
        d = ImageDraw.Draw(t)
        if im and boxes:
            c = im.crop((x0, y0, x1, y1))
            c = c.resize((max(1, round(c.width * k)), max(1, round(c.height * k))), Image.LANCZOS)
            t.alpha_composite(c, ((BOX - c.width) // 2, BOX - 8 - c.height))
        d.text((6, BOX + 6), label, font=F, fill=PI.CREAM)
        if sub:
            d.text((6, BOX + 38), sub, font=FS, fill=PI.MUTED)
        out.append(t)
    return out


def canon_tile(it):
    ce = AS.canon_entry(it["id"], it.get("label") or "")
    files = []
    if ce:
        d = Path(ce.get("dir") or "")
        if not d.is_absolute():
            d = repo / d
        files = sorted(p for p in d.glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") and "donor" not in p.name)
        files = sorted(files, key=lambda p: ("canon" not in p.name, p.name))[:2]
    t = Image.new("RGBA", (BOX, BOX + 70), PI.PANEL + (255,))
    d = ImageDraw.Draw(t)
    if files:
        res = []
        for f in files:
            t = Image.new("RGBA", (BOX, BOX + 70), PI.PANEL + (255,))
            d = ImageDraw.Draw(t)
            a = Image.open(f).convert("RGBA")
            a.thumbnail((BOX, BOX))
            t.alpha_composite(a, ((BOX - a.width) // 2, BOX - a.height))
            d.text((6, BOX + 6), "canon", font=F, fill=PI.CREAM)
            res.append(t)
        return res, True
    d.text((14, BOX // 2 - 20), "no canon in", font=F, fill=PI.MUTED)
    d.text((14, BOX // 2 + 8), "the library", font=F, fill=PI.MUTED)
    d.text((6, BOX + 6), "canon", font=F, fill=PI.CREAM)
    return [t], False


rows = []
for it in items:
    q = (qdoc["rows"].get(it["id"]) or {})
    tex = parse_context(q.get("context", ""))
    if not tex:   # Convor: "Convor_f (female): N:S width 0.77; a scale cannot fix it"
        m = re.match(r"([A-Za-z0-9_]+)(?: \([^)]*\))?: N:S width ([0-9.]+)", q.get("context", ""))
        tex = [{"name": m.group(1), "ratio": float(m.group(2)), "kind": "redraw", "facing": "north", "why": ""}] if m else []
    rows.append((it, tex, q))


def group_of(tex):
    kinds = {t["kind"] for t in tex}
    return 1 if kinds == {"widen"} else 2 if kinds == {"widen", "redraw"} else 3


rows.sort(key=lambda r: (group_of(r[1]), r[0]["label"].lower()))
GROUPS = {1: "Group A: a widened view exists for every narrow picture below",
          2: "Group B: a widened view exists for some pictures below; the others need a redraw",
          3: "Group C: no enlargement fixes these; only a redraw can"}
work.mkdir(parents=True, exist_ok=True)
out.mkdir(parents=True, exist_ok=True)
pick_map, labels_rows, refrows = [], {}, {}
for n, (it, tex, q) in enumerate(rows, 1):
    g = group_of(tex)
    tiles, cands = [], []
    for t in tex:
        fcs = live_faces(it, t["name"])
        pics = [(fcs.get("south"), "front (now)", t["name"] if len(tex) > 1 else None), (fcs.get("north"), "back (now)", None)]
        if t["kind"] == "widen":
            want = f"{t['name']}_{t['facing']}.png"
            c = next((r for r in refs.get(it["id"], []) if r.endswith("/" + want)), None)
            if c:
                pics.append((repo / c, f"{t['facing']} widened x{t['factor']}", None))
                for r in refs.get(it["id"], []):
                    if re.search(r"/" + re.escape(t["name"]) + r"_(north|south|east)\.png$", r):
                        cands.append(r)
        tiles += tiles_of(pics)
    ct, has = canon_tile(it)
    per = 4
    seq = tiles + ct
    lines = [seq[i:i + per] for i in range(0, len(seq), per)]
    comp = Image.new("RGB", (1420, len(lines) * (BOX + 70 + GAP)), PI.GROUND)
    for li, ln in enumerate(lines):
        for ti, t in enumerate(ln):
            comp.paste(t.convert("RGB"), (ti * (BOX + GAP), li * (BOX + 70 + GAP)))
    pth = work / f"row_{n:03d}.png"
    comp.save(pth)
    def narrow_of(t):   # ratio = back width / front width (the lint's N:S)
        r = t["ratio"]
        return (f"{t['name']}: the back is {round(100 * r)}% as wide as the front" if r <= 1
                else f"{t['name']}: the front is {round(100 / r)}% as wide as the back")
    narrow = "; ".join(narrow_of(t) for t in tex)
    opts = "W = take the widened view   R = redraw   K = keep as is" if g == 1 else "R = redraw   K = keep as is" if g == 3 else "W = widen where shown, redraw the rest   R = redraw all   K = keep as is"
    why = ""
    red = [t for t in tex if t["kind"] == "redraw" and t.get("why")]
    if red and g != 1:
        why = (f" No enlargement fixes {red[0]['name']}: " if g == 2 else " No enlargement fixes it: ") + red[0]["why"] + "."
    notes = narrow + "." + why + (" " + NOTES[it["id"]] if it["id"] in NOTES else "") + "  [" + opts + "]"
    if it["id"] == "RSW_Convor":
        notes = "You kept these convor pictures on 2026-12-06. " + notes
    labels_rows[it["id"]] = {"heading": f"#{n}  {it['label']}", "per_line": 1, "show_now": True, "notes": notes,
                             "pictures": {pth.name: {"mark": "now", "label": "Now in the game" + (", and the widened view" if g != 3 else "")}}}
    refrows[it["id"]] = [{"path": str(pth)}]
    cfiles = []
    for c in sorted(set(cands)):
        data = (repo / c).read_bytes()
        rel = c.split("Transient/nsw_kept_candidates/src/")[1].split("/")
        mod, trel = f"{rel[0]}/{rel[1]}", "Textures/" + "/".join(rel[2:])
        target = repo / "src" / mod / trel
        cfiles.append({"mod": mod, "rel": trel, "sha": hashlib.sha256(data).hexdigest(), "file": c,
                       "base": hashlib.sha256(target.read_bytes()).hexdigest()})   # the picture the candidate was made from
    pick_map.append({"n": n, "row": it["id"], "label": it["label"], "group": g,
                     "default": "widen" if g == 1 else "widen_redraw" if g == 2 else "redraw",
                     "textures": tex, "candidates": cfiles, "canon": has})
(out / "pick_map.json").write_text(json.dumps(pick_map, indent=1))
for g in (1, 2, 3):
    ids = [r[0]["id"] for r in rows if group_of(r[1]) == g]
    if not ids:
        continue
    (work / f"g{g}.question.json").write_text(json.dumps({"label": GROUPS[g], "options": [["A", "x"]], "rows": {i: {} for i in ids}}))
    (work / f"g{g}.references.json").write_text(json.dumps({i: refrows[i] for i in ids}))
    default = {1: "Rows you do not mention: WIDEN.", 2: "Rows you do not mention: widen where shown, redraw the rest.",
               3: "Rows you do not mention: REDRAW."}[g]
    lab = {"title": f"{GROUPS[g]}. {default}", "order": ids, "rows": {i: labels_rows[i] for i in ids}}
    r = PI.build(work / f"g{g}.question.json", work / f"g{g}.references.json", out, f"narrow_backs_group{"ABC"[g-1]}", labels=lab, root=".")
    print(g, len(ids), "rows,", len(r), "images")
