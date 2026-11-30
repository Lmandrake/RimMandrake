#!/usr/bin/env python3
"""The owner's pick image of the tar refinery in four levels.

Item RIMMANDRAKE_REDRAW_TAR_REFINERY_FOUR_LEVELS_EACH_READS_LOUDLY, section criteria: rows Wrecked, Kludged, Repaired,
Pristine; columns south, east, north, west; a plain label on each row and column; large pictures; a vanilla human at true
scale; below the matrix one strip of his WreckedMachines smelter at Wrecked, Kludged and Repaired (south), labelled "your
smelter, for comparison"; the warm dark brown ground of the other pick images.

Every picture, the human and the smelter share one scale: PPC px a cell (the refinery's 1024 canvas is drawn at 170 px a
cell; the smelter's south texture spans its drawSize of 4 x 5 cells). Under each refinery picture: the blind check's
answer (judge/blind_<view>_r<n>.json, the last round that judged that picture). A picture that the judge's rotation check
still holds a flaw against is framed in red and says so (judge/rotation_<Level>_r<n>.json).

    pick.py <out.png>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import blind as B  # noqa: E402
import draw4 as D  # noqa: E402

sys.path.insert(0, str(D.C.REPO / "src/RimMandrake/Utils/art"))
import scale_panel as SP  # noqa: E402

BG, PANEL, TXT, DIM, BAD, GOOD = (42, 30, 22), (62, 46, 34), (240, 228, 204), (232, 178, 96), (226, 84, 64), (150, 200, 120)
PPC = 100
K = PPC / 170
ROWS = [("Wrecked", "Wrecked"), ("Kludged", "Kludged"), ("Repaired", "Repaired"), ("Pristine", "Pristine (new)")]
COLS = [("south", "its front"), ("east", "turned to face east:\nits left end toward you"), ("north", "its back"),
        ("west", "turned to face west:\nits right end toward you")]
LAB = 330


def font(sz, bold=False):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
                              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", sz)


def blind_answer(level: str, view: str) -> dict | None:
    for rnd in ("2", "1"):
        p = HERE / "judge" / f"blind_{view}_r{rnd}.json"
        if p.exists():
            for a in json.loads(p.read_text())["answers"]:
                if a["truth"] == level:
                    return a
    return None


def rotation_flaws(level: str, view: str) -> list[str]:
    for rnd in ("2", "1"):
        p = HERE / "judge" / f"rotation_{level}_r{rnd}.json"
        if p.exists():
            d = json.loads(p.read_text())
            return [x["seen"] for x in d.get("disagreements", []) if x.get("severity") == "flaw" and x.get("facing") == view]
    return []


def main(out: Path):
    pics = {(lv, v): Image.open(B.picture(lv, v)).convert("RGBA") for lv, _ in ROWS for v, _ in COLS}
    # one crop band per column (x) and one for all rows (y), from the solid pixels of every picture
    xs, ys = {}, []
    for (lv, v), im in pics.items():
        a = np.asarray(im)[..., 3]
        yy, xx = np.nonzero(a > 40)
        xs.setdefault(v, []).append((xx.min(), xx.max()))
        ys.append((yy.min(), yy.max()))
    y0, y1 = min(y for y, _ in ys) - 10, max(y for _, y in ys) + 10
    xb = {v: (min(a for a, _ in r) - 10, max(b for _, b in r) + 10) for v, r in xs.items()}
    cw = {v: round((b - a) * K) for v, (a, b) in xb.items()}
    ch = round((y1 - y0) * K)
    gap, cap = 14, 80
    head = 150
    W = LAB + sum(cw.values()) + gap * 5
    sm_h = 5 * PPC
    H = 150 + head + 4 * (ch + cap + gap) + 90 + sm_h + 80
    im = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(im)
    d.text((30, 24), "Tar refinery, 2 x 4 cells: one machine at four levels, four facings", font=font(40, True), fill=TXT)
    d.multiline_text((30, 76), f"Every picture, the human and your smelter are drawn at one scale ({PPC} px a cell).\n"
                     "Under each picture: what a blind judge named it, seeing it alone at the game's size.",
                     font=font(22), fill=DIM, spacing=4)
    top = 150
    x = LAB + gap
    colx = {}
    for v, sub in COLS:
        colx[v] = x
        d.text((x + 6, top), v, font=font(32, True), fill=TXT)
        d.multiline_text((x + 6, top + 42), sub, font=font(21), fill=DIM, spacing=3)
        x += cw[v] + gap
    y = top + head
    for lv, label in ROWS:
        d.text((30, y + ch // 2 - 20), label, font=font(34, True), fill=TXT)
        for v, _ in COLS:
            x = colx[v]
            d.rectangle((x, y, x + cw[v] - 1, y + ch - 1), fill=PANEL + (255,))
            a, b = xb[v]
            tile = pics[(lv, v)].crop((a, y0, b, y1)).resize((cw[v], ch), Image.LANCZOS)
            im.alpha_composite(tile, (x, y))
            ans = blind_answer(lv, v)
            flaws = rotation_flaws(lv, v)
            if ans:
                ok = ans.get("named_right") and ans.get("pass_ok")
                t = (f"blind: \"{ans.get('level')}\"" + ("" if lv == "Pristine" else
                     f"\npasses for pristine: {ans.get('could_pass_for_pristine')}"))
                d.multiline_text((x + 4, y + ch + 4), t, font=font(18), fill=GOOD if ok else BAD, spacing=2)
            if flaws:
                d.rectangle((x, y, x + cw[v] - 1, y + ch - 1), outline=BAD + (255,), width=5)
                d.multiline_text((x + 4, y + ch + 48), "FAILED the rotation check", font=font(18, True), fill=BAD)
                d.text((x + 8, y + 8), "rotation flaw", font=font(20, True), fill=BAD)
        y += ch + cap + gap
    # the vanilla human at the same scale, in the label column of the first row, feet on its cell's south edge
    hum, m, hoff = SP.human_sprite(PPC)
    hy = top + head + ch - (m + hoff) + round(0.25 * PPC)
    im.alpha_composite(hum, (40, hy))
    d.text((40 + m + 8, hy + hoff + 10), "vanilla\nhuman,\nsame\nscale", font=font(20), fill=DIM)
    # his smelter, south, at the same scale
    y += 20
    d.text((30, y), "your smelter, for comparison", font=font(32, True), fill=TXT)
    d.text((30, y + 42), "the WreckedMachines automated smelter, south, drawSize 4 x 5 cells", font=font(21), fill=DIM)
    y += 90
    x = LAB + gap
    for lv in ("Wrecked", "Kludged", "Repaired"):
        p = D.media(D.SMELTER / lv / "AutomatedSmelter_south.png")
        s = Image.open(p).convert("RGBA").resize((4 * PPC, 5 * PPC), Image.LANCZOS)
        d.rectangle((x, y, x + 4 * PPC - 1, y + sm_h - 1), fill=PANEL + (255,))
        im.alpha_composite(s, (x, y))
        d.text((x + 6, y + sm_h + 8), lv, font=font(26, True), fill=TXT)
        x += 4 * PPC + 40
    out.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(out, optimize=True)
    print(out, im.size, out.stat().st_size)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
