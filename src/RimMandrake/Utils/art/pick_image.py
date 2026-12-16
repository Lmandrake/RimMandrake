#!/usr/bin/env python3
"""One clean pick image for one art sheet: what ships now, then each new option, large and labelled.

Reads a sheet's `<sheet>.question.json` and `<sheet>.references.json` and writes `<sheet>_pick.png` (or
`<sheet>_pick_1.png`, `_2`, ... when the image would be taller than about 3000 px; one decision is never split).
The image holds a title, and one row for each decision. Nothing else: no old render that is not an option, no
grader comment, no file name, no defName. The judge's lean goes on a result page, never on the image.
With --grid, all decisions share one picture, two across, with each decision's picture size preserved.

Marks come from the picture file names (`_A`, `_B`, ...; `_now` and `_kept` are what ships now), or from the
labels file where a file name carries no mark. A mark that the question's options do not offer is refused.
Plain words come from the labels file (one JSON per batch, keyed by sheet):
  {"<sheet>": {"title": "...", "rows": {"<row key>": {"heading": "...", "now": "<what ships now, in words, when
   no now picture exists>", "marks": {"A": "<plain label>"}, "pictures": {"<file name>": {"mark": "A",
  "label": "..."}}, "per_line": 3, "show_now": true, "notes": "Scale check..."}}}}

A keep-only row displays its current pictures when show_now is true. Notes are optional measured context.

Usage: pick_image.py --dir <art dir> --labels <labels.json> --out <dir> [--root <repo>] [--grid] [sheet ...]
"""
import argparse
import json
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH = 1500
MARGIN = 40
GAP = 28
MAX_HEIGHT = 3000
MAX_PIC_H = 900          # a single picture is never taller than this on the image
MENU_ICON_PX = 75        # a RimWorld build-menu (architect) gizmo is 75 px
GROUND = (42, 30, 22)    # the warm dark brown of the owner's pages
PANEL = (62, 46, 34)
CREAM = (240, 228, 204)
MUTED = (200, 184, 158)
ACCENT = (236, 178, 96)
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
NOW_MARKS = {"now", "kept"}
NO_OPTION_TEXT = "no new option; it keeps what ships"


class PickImageError(Exception):
    pass


def _font(size, bold=False):
    return ImageFont.truetype(str(FONT_DIR / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size)


F_TITLE, F_HEAD, F_LABEL, F_SMALL = _font(46, True), _font(38, True), _font(32), _font(26)


def _wrap(text, font, width):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if font.getlength(trial) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def _line_h(font):
    a, d = font.getmetrics()
    return a + d + 6


def _mark_of(name):
    for tok in Path(name).stem.split("_")[1:]:
        if tok in NOW_MARKS:
            return "now"
        if re.fullmatch(r"[A-H]", tok):
            return tok
    return None


def _icon_px(source):
    m = re.search(r"(\d+) px menu icon", source or "")
    return int(m.group(1)) if m else None


def _tiles_for_row(key, refs, rowlab, offered, root):
    tiles = []
    for ref in refs:
        name = Path(ref["path"]).name
        pic = rowlab.get("pictures", {}).get(name, {})
        mark = pic.get("mark") or _mark_of(name)
        if mark is None:
            raise PickImageError(f"{key}: {name} carries no mark and the labels file names none")
        if mark != "now" and mark not in offered:
            raise PickImageError(f"{key}: {name} is option {mark}, which the question file does not offer")
        if mark == "now":
            label = pic.get("label") or rowlab.get("now_label") or "now: as it ships"
        else:
            words = pic.get("label") or rowlab.get("marks", {}).get(mark)
            if not words:
                raise PickImageError(f"{key}: option {mark} has no plain label in the labels file")
            label = f"{mark}: {words}"
        path = Path(ref["path"])
        path = path if path.is_absolute() else root / path
        if not path.exists():
            raise PickImageError(f"{key}: picture missing: {path}")
        tiles.append({"mark": mark, "label": label, "picture": str(path),
                      "icon_px": _icon_px(ref.get("size", {}).get("source"))})
    new = [t for t in tiles if t["mark"] != "now"]
    if not new and not rowlab.get("show_now"):
        return []
    if not tiles:
        return []
    if not any(t["mark"] == "now" for t in tiles):
        tiles.insert(0, {"mark": "now", "label": "now: " + rowlab.get("now", "nothing is drawn"),
                         "picture": None, "icon_px": None})
    tiles.sort(key=lambda t: (t["mark"] != "now", t["mark"] if t["mark"] != "now" else ""))
    return tiles


def _render_row(row, heading):
    """Draw one decision as its own block; tile boxes are block-relative."""
    inner = WIDTH - 2 * MARGIN
    y = 0
    head_lines = _wrap(heading if row["tiles"] else f"{heading}: {row['text']}", F_HEAD, inner)
    head_h = len(head_lines) * _line_h(F_HEAD)
    y += head_h + 14
    notes = _wrap(row["notes"], F_SMALL, inner)
    if notes:
        notes_top = y
        y += len(notes) * _line_h(F_SMALL) + 14
        row["notes_box"] = [MARGIN, notes_top, WIDTH - MARGIN, y]

    def draw_heading(draw, colour):
        for i, line in enumerate(head_lines):
            draw.text((MARGIN, i * _line_h(F_HEAD)), line, font=F_HEAD, fill=colour)
        if notes:
            for i, line in enumerate(notes):
                draw.text((MARGIN, notes_top + i * _line_h(F_SMALL)), line, font=F_SMALL, fill=MUTED)

    if not row["tiles"]:
        img = Image.new("RGB", (WIDTH, y + 10), GROUND)
        draw_heading(ImageDraw.Draw(img), MUTED)
        return img
    tiles = row["tiles"]
    per_line = max(1, min(row.get("per_line") or 4, len(tiles)))
    tile_w = (inner - (per_line - 1) * GAP) // per_line
    pics = {i: Image.open(t["picture"]).convert("RGBA") for i, t in enumerate(tiles) if t["picture"]}
    # one scale for the whole row, so the options compare at the same size
    scale = min(min(tile_w / im.width, MAX_PIC_H / im.height) for im in pics.values()) if pics else 1.0
    pic_h = max((round(im.height * scale) for im in pics.values()), default=240)
    numbered = list(enumerate(tiles))
    # a "now" that exists in words only is a line of its own, so it takes no picture cell
    head = [numbered.pop(0)] if tiles[0]["picture"] is None else []
    head_line = head
    lines = ([head] if head else []) + [numbered[i:i + per_line] for i in range(0, len(numbered), per_line)]
    layout = []
    for line in lines:
        lab_w = inner if line is head_line else tile_w
        lab_h = max(len(_wrap(t["label"], F_LABEL, lab_w)) for _, t in line) * _line_h(F_LABEL)
        small_h = 0
        for _, t in line:
            if t["icon_px"] and t["picture"]:
                small_h = max(small_h, MENU_ICON_PX + _line_h(F_SMALL) + 16)
        line_pic_h = pic_h if any(t["picture"] for _, t in line) else 0
        layout.append((y, line, lab_h, small_h, line_pic_h, lab_w))
        y += lab_h + 8 + line_pic_h + small_h + GAP
    img = Image.new("RGB", (WIDTH, y), GROUND)
    d = ImageDraw.Draw(img)
    draw_heading(d, CREAM)
    for (ly, line, lab_h, small_h, line_pic_h, lab_w) in layout:
        for j, (idx, t) in enumerate(line):
            x = MARGIN + j * (tile_w + GAP)
            for k, ln in enumerate(_wrap(t["label"], F_LABEL, lab_w)):
                fill = ACCENT if k == 0 else CREAM
                d.text((x, ly + k * _line_h(F_LABEL)), ln, font=F_LABEL, fill=fill)
            py = ly + lab_h + 8
            if t["picture"] is None:      # what ships now exists in words only: its label is the whole tile
                t["box"] = None
                continue
            im = pics[idx]
            w, h = round(im.width * scale), round(im.height * scale)
            resample = Image.NEAREST if scale >= 2 else Image.LANCZOS
            shown = im.resize((w, h), resample)
            back = Image.new("RGBA", (w, h), PANEL + (255,))
            back.alpha_composite(shown)
            img.paste(back.convert("RGB"), (x, py))
            t["box"] = [x, py, x + w, py + h]
            t["small_box"] = None
            if t["icon_px"]:
                s = MENU_ICON_PX / t["icon_px"]
                sw, sh = max(1, round(im.width * s)), max(1, round(im.height * s))
                small = im.resize((sw, sh), Image.LANCZOS)
                sb = Image.new("RGBA", (sw, sh), PANEL + (255,))
                sb.alpha_composite(small)
                sy = py + line_pic_h + 10
                img.paste(sb.convert("RGB"), (x, sy))
                d.text((x + sw + 14, sy + (sh - _line_h(F_SMALL)) // 2), "at build-menu size", font=F_SMALL,
                       fill=MUTED)
                t["small_box"] = [x, sy, x + sw, sy + sh]
    return img


def build(question_path, references_path, out_dir, sheet, labels=None, root=None, max_height=MAX_HEIGHT, grid=False):
    """Write the pick image(s) of one sheet. Returns [{path, rows: [{key, text, tiles: [...]}]}]."""
    question = json.loads(Path(question_path).read_text())
    refs = json.loads(Path(references_path).read_text())
    labels = labels or {}
    root = Path(root) if root else Path.cwd()
    offered = {o[0] for o in question.get("options", [])}
    rows = []
    for key in labels.get("order") or list(question["rows"]):
        rowlab = labels.get("rows", {}).get(key, {})
        tiles = _tiles_for_row(key, refs.get(key, []), rowlab, offered, root)
        rows.append({"key": key, "heading": rowlab.get("heading") or key, "tiles": tiles,
                     "text": "" if tiles else NO_OPTION_TEXT, "per_line": rowlab.get("per_line"),
                     "notes": rowlab.get("notes", "")})
    blocks = [(r, _render_row(r, r["heading"])) for r in rows]
    title = labels.get("title") or question.get("label", sheet)
    columns = 2 if grid else 1
    width = columns * WIDTH + (columns - 1) * GAP
    bands = [blocks[i:i + columns] for i in range(0, len(blocks), columns)]

    def title_lines(n, total):
        text = title if total == 1 else f"{title} (part {n} of {total})"
        return _wrap(text, F_TITLE, width - 2 * MARGIN)

    def title_height(lines):
        return MARGIN + len(lines) * _line_h(F_TITLE) + 24

    pack_title_h = title_height(title_lines(9, 9))     # the tallest title any part can have
    parts, cur, cur_h = [], [], pack_title_h
    for band in bands:
        height = max(b.height for _, b in band)
        if not grid and cur and cur_h + height + MARGIN > max_height:
            parts.append(cur)
            cur, cur_h = [], pack_title_h
        cur.append(band)
        cur_h += height + 30
    if cur or grid:  # An empty grid still has a title.
        parts.append(cur)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    result = []
    for n, part in enumerate(parts, 1):
        tl = title_lines(n, len(parts))
        title_h = title_height(tl)
        h = title_h + sum(max(b.height for _, b in band) + 30 for band in part) + MARGIN - 30
        img = Image.new("RGB", (width, h), GROUND)
        d = ImageDraw.Draw(img)
        title_bottom = 0
        for i, ln in enumerate(tl):
            d.text((MARGIN, MARGIN + i * _line_h(F_TITLE)), ln, font=F_TITLE, fill=CREAM)
            title_bottom = max(title_bottom, d.textbbox((MARGIN, MARGIN + i * _line_h(F_TITLE)), ln, font=F_TITLE)[3])
        y = title_h
        for band in part:
            for col, (r, b) in enumerate(band):
                x = col * (WIDTH + GAP)
                img.paste(b, (x, y))
                for t in [r, *r["tiles"]]:
                    for k in ("box", "small_box", "notes_box"):
                        if t.get(k):
                            t[k] = [t[k][0] + x, t[k][1] + y, t[k][2] + x, t[k][3] + y]
            y += max(b.height for _, b in band) + 30
        name = f"{sheet}_pick.png" if len(parts) == 1 else f"{sheet}_pick_{n}.png"
        img.save(out_dir / name)
        result.append({"path": str(out_dir / name), "rows": [r for band in part for r, _ in band], "size": img.size,
                       "title_bottom": title_bottom, "rows_top": title_h})
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", required=True, help="the folder of <sheet>.question.json and <sheet>.references.json")
    ap.add_argument("--labels", required=True, help="the labels JSON, keyed by sheet")
    ap.add_argument("--out", required=True)
    ap.add_argument("--root", default=".", help="the repo root that reference paths are relative to")
    ap.add_argument("--grid", action="store_true", help="one scrollable picture, two decisions across, at the original picture size")
    ap.add_argument("sheets", nargs="*", help="default: every sheet in the labels file")
    a = ap.parse_args(argv)
    labels = json.loads(Path(a.labels).read_text())
    rc = 0
    for sheet in a.sheets or list(labels):
        try:
            parts = build(Path(a.dir) / f"{sheet}.question.json", Path(a.dir) / f"{sheet}.references.json",
                          a.out, sheet, labels=labels.get(sheet), root=a.root, grid=a.grid)
        except PickImageError as e:
            print(f"REFUSED {sheet}: {e}")
            rc = 1
            continue
        for p in parts:
            print(f"WROTE {p['path']} {p['size'][0]}x{p['size'][1]} rows={len(p['rows'])} "
                  f"tiles={sum(len(r['tiles']) for r in p['rows'])}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
