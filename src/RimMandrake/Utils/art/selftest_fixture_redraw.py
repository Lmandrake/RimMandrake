#!/usr/bin/env python3
"""Selftest of fixture_redraw.py, fixture_made.py and the borrowed garments of worn_gear_redraw.py: no queue, no install."""
from __future__ import annotations

import sys
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fixture_made as M  # noqa: E402
import fixture_redraw as F  # noqa: E402
import worn_gear_redraw as W  # noqa: E402
from fixture_text import TEXT  # noqa: E402

FAILED = []


def check(ok, what):
    print("PASS" if ok else "FAIL", what)
    if not ok:
        FAILED.append(what)


def main() -> int:
    # --- the table
    paths = Counter(f"{r['mod']}/{f}" for k, r in TEXT.items() for f in F.files_of(k, r))
    check(not [p for p, n in paths.items() if n > 1], "no two rows install the same picture")
    gone = [p for r in TEXT.values() if r["kind"] == "made" for p in r["parts"] if p not in TEXT]
    check(not gone, f"every material that a made picture names is a row: {gone}")
    todo = F.queue_rows(list(TEXT.items()), 1, "", 20)
    sides = F.queue_rows(list(TEXT.items()), 1, "", 20, True)
    ids = [q["id"] for q in todo + sides]
    check(len(ids) == len(set(ids)), "one job for each drawing: rows that share a light or a material file it once")
    check(all(q.get("derive_from", "").endswith("_south") for q in sides) and {q["id"] for q in todo if "derive_from" in q} == {f"fixt_{k}_v1" for k, r in TEXT.items() if r.get("after")},
          "a building's front is drawn first and its other sides from the finished front, a head piece's from the side it names")
    check(not [q["id"] for q in todo + sides if any(w in q["prompt"].lower() for w in ("black outline", "keyline"))], "no prompt asks for an outline")
    coarse = [k for k, r in TEXT.items() if r["kind"] in ("multi", "single") and max(F.size_px(r)) < 0.9 * min(1024, 128 * max(r.get("draw", r["cells"])))]
    check(not coarse, f"no building is drawn coarser than 128 px for each cell: {coarse}")
    # --- the def that names the picture
    xml = ("<Defs>\n<ThingDef>\n<defName>A</defName><graphicData><texPath>Vanilla/A</texPath><graphicClass>Graphic_Multi</graphicClass>"
           "<color>(1,2,3)</color></graphicData>\n</ThingDef>\n<ThingDef>\n<defName>B</defName><graphicData><texPath>Vanilla/B</texPath>"
           "<graphicClass>Graphic_Single</graphicClass><color>(1,2,3)</color></graphicData>\n</ThingDef>\n</Defs>")
    new = F.wire(xml, "B", dict(kind="multi", tex="Ours/B", draw=(3.5, 1.5)))
    check("Vanilla/A" in new and "Ours/B</texPath><graphicClass>Graphic_Multi" in new and new.count("<color>") == 1, "wire changes the named def alone and drops its old tint")
    check(F.wire(xml, "B", dict(kind="worn", tex="Ours/B", tint=True)).count("<color>") == 2, "wire keeps the colour of a picture that the game tints")
    check(F.wire(new, "B", dict(kind="multi", tex="Ours/B", draw=(3.5, 1.5))) == new, "wire twice changes nothing more")
    two = xml.replace("<color>(1,2,3)</color></graphicData>\n</ThingDef>\n</Defs>", "<color>(1,2,3)</color><colorTwo>(4,5,6)</colorTwo><shaderType>CutoutComplex</shaderType></graphicData>\n</ThingDef>\n</Defs>")
    check("colorTwo" in two and not any(w in F.wire(two, "B", dict(kind="single", tex="Ours/B")) for w in ("colorTwo", "CutoutComplex")),
          "a picture without a mask is not drawn by the two-colour shader")
    name, (path, _) = next(iter(W.BORROWED.items()))
    worn = f"<ThingDef><defName>X</defName><wornGraphicPath>V</wornGraphicPath></ThingDef><ThingDef><defName>{name}</defName><apparel><wornGraphicPath>V</wornGraphicPath></apparel></ThingDef>"
    check(W.wire_worn(worn, name) == worn[:worn.rindex("V<")] + path + worn[worn.rindex("V<") + 1:], "wire_worn changes the named def alone")
    # --- pictures
    y, x = np.mgrid[0:256, 0:256]
    spot = np.clip(1.2 - np.hypot(x - 128, (y - 128) / 1.6) / 60, 0, 1).astype(np.float32)
    src = np.dstack([spot, spot, spot, np.ones_like(spot)])
    lit = F.light(src, (255, 30, 20), (256, 256), (0.25, 0.25, 0.75, 0.75))
    edge = np.concatenate([lit[64, 64:192, 3], lit[191, 64:192, 3], lit[64:192, 64, 3], lit[64:192, 191, 3]])
    check(edge.max() < 0.02, f"the light ends before the edge of its box, so no square shows (largest alpha there {edge.max():.3f})")
    check(lit[128, 128, :3].min() > 0.9 and lit[128, 72, 0] > 0.9 and lit[128, 72, 1] < 0.4, "the middle is white and the rim has the colour")
    dark = F.light(src, (255, 30, 20), (256, 256), (0.25, 0.25, 0.75, 0.75), on_black=True)
    check(dark[..., 3].min() == 1 and dark[0, 0, :3].max() == 0, "a beam stays opaque on black")
    box = np.zeros((200, 200, 4), np.float32)
    box[50:150, 20:180] = (0.5, 0.4, 0.3, 1)
    ys, xs = np.nonzero(F.fit_box(box, (512, 256), box=(0.5, 0.0, 1.0, 1.0))[..., 3] > 0.5)
    check(xs.min() >= 255 and abs(xs.max() - 511) < 3 and abs((ys.min() + ys.max()) / 2 - 127.5) < 2, "a drawing lands in the box of the shipped picture, evenly scaled and centred")
    ys, xs = np.nonzero(F.fit_box(box, (512, 256), box=(0.5, 0.1, 1.0, 0.9), foot=True)[..., 3] > 0.5)
    check(abs(ys.max() + 1 - 230) <= 1, "a building stands where the foot of the old picture stood")
    crumb = box.copy()
    crumb[4:7, 4:7] = (0.5, 0.4, 0.3, 1)
    ys, xs = np.nonzero(F.fit_box(crumb, (512, 256), box=(0.5, 0.0, 1.0, 1.0))[..., 3] > 0.5)
    check(abs(xs.min() - 256) < 3 and abs(xs.max() - 511) < 3 and abs((ys.min() + ys.max()) / 2 - 127.5) < 2,
          "a stray crumb removed by without_crumbs does not inflate the crop box")
    yy, xx = np.mgrid[0:300, 0:500]
    bars = np.dstack([0.5 + 0.5 * np.sign(np.sin(2 * np.pi * xx / 47))] * 3 + [np.ones((300, 500))]).astype(np.float32)
    row = M.repeat_x(bars)[150, :, 0]
    turns = np.nonzero(np.diff((np.concatenate([row, row]) > 0.5).astype(int)) == 1)[0]
    check(set(np.diff(turns)) <= {46, 47, 48}, f"a floor repeats at the period of its own pattern, with no doubled joint at the edge {sorted(set(np.diff(turns)))}")
    laid = np.full((400, 300, 4), 0.7, np.float32)
    laid[[50, 150, 250, 350]] = 0.1
    check(M.courses(laid).shape[0] == 300 and M.courses(laid)[0].max() < 0.2, "a floor of plates is cut from joint to joint")
    neck = np.zeros((120, 120, 4), np.float32)
    neck[30:110, 40:60] = 1
    neck[6:11, 50:80] = 1
    left = W.without_loose(neck)
    gate = np.zeros((100, 100, 4), np.float32)
    gate[10:20, 10:90], gate[10:90, 10:20], gate[10:90, 80:90] = 1, 1, 1
    wide = F.spanned(gate, dict(span="ends", box=(0.0, 0.0, 1.0, 1.0), px=(400, 100), kind="shot"))
    line = np.nonzero(wide[60, :, 3] > 0.5)[0]
    check(wide.shape[:2] == (80, 320) and len(line) == 20, f"a door frame is made as wide as its door and keeps its posts {wide.shape, len(line)}")
    belt = np.zeros((200, 200, 4), np.float32)
    belt[100:110, 20:180] = 1
    trunk = np.zeros((200, 200), np.float32)
    trunk[40:180, 60:140] = 1
    xs = np.nonzero(W.on_body(belt, trunk)[105, :, 3] > 0.5)[0]
    check((xs.min(), xs.max()) == (58, 141), f"a belt ends where the body it is worn on ends {xs.min(), xs.max()}")
    check(left[8, 60, 3] == 0 and left[50, 50, 3] == 1, "a small piece that hangs loose beside an open garment goes")
    key = np.zeros((100, 100, 4), np.float32)
    key[10:90, 10:90] = (1, 0, 1, 1)
    key[40:50, 10:90] = (0.5, 0.4, 0.3, 1)
    clear = W.without_key(key)
    check(clear[20, 20, 3] == 0 and clear[45, 45, 3] == 1 and W.without_key(box) is box, "the magenta torso goes, the strap over it stays, a picture without it is untouched")
    veil = np.full((40, 40, 4), 0.1, np.float32)
    veil[10:30, 10:30, 3] = 1
    check(F.without_haze(veil)[0, 0, 3] == 0 and F.without_haze(veil)[20, 20, 3] == 1 and veil[0, 0, 3] > 0, "the faint veil round a shot goes and the shot stays solid")
    ship = np.zeros((128, 128, 4), np.float32)
    ship[20:108, 20:108] = (0.5, 0.5, 0.5, 1)
    ship[20:36, 20:108, :3], ship[92:108, 20:108, :3] = 0.05, 0.95
    m = np.asarray(F.colour_mask(128, [[(0, 70), (100, 70), (100, 90), (0, 90)]], [[(40, 10), (60, 10), (60, 30), (40, 30)]]))
    check([tuple(int(c) for c in m[y, 64]) for y in (25, 64, 100)] == [(0, 0, 0), (255, 0, 0), (0, 255, 0)], "a hull takes the first colour, its named plates the second, its glass none")
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        (tmp / "renders").mkdir()
        Image.fromarray((ship * 255 + 0.5).astype(np.uint8), "RGBA").save(tmp / "renders" / "fixt_freighter_dynamic_v1.png")
        old_data = F.data
        F.data = lambda: tmp
        try:
            row = {**TEXT["freighter_dynamic"], "like": False, "px": (128, 128)}
            fitted = F.fit("freighter_dynamic", row, 1)
            want_names = [Path(f).name for f in F.files_of("freighter_dynamic", row)]
            mask_ok = len(fitted) == 2 and fitted[1].is_file() and (
                (ma := np.asarray(Image.open(fitted[1])))[..., 0].max() == 255 and ma[..., 1].max() == 255)
            check([p.name for p in fitted] == want_names and all(p.is_file() for p in fitted) and mask_ok,
                  f"fit writes every file of a masked ship, mask included ({[p.name for p in fitted]} vs {want_names})")
        finally:
            F.data = old_data
    trap = np.zeros((100, 100, 4), np.float32)
    for y in range(100):
        e = round(10 * (1 - min(y / 60, 1)))
        trap[y, 10 + e:90 - e] = 1
    wide = (F.squared(trap, 0.0, 0.6, 60 / 80)[..., 3] > 0.5).sum(1)
    check(abs(int(wide[2]) - int(wide[80])) <= 3 and wide[80] == 80, f"a box drawn with a vanishing point comes out with parallel sides ({wide[2]} and {wide[80]} wide)")
    glow = F.halo(np.dstack([np.zeros((128, 128, 3), np.float32), np.ones((128, 128), np.float32)]))
    check(0.1 < glow[64, 22, 3] < 0.95 and glow[64, 22, 0] > 0.9 and glow[64, 64, 0] == 0 and glow[64, 0, 3] < 0.05, "a halo is white, soft, and ends before the edge")
    multi = [("armorers_forge", TEXT["armorers_forge"])]
    one = F.queue_rows(multi, 3, "", 20, True, ("east",), 2)
    check([(q["id"], q["derive_from"]) for q in one] == [("fixt_armorers_forge_v3_east", "fixt_armorers_forge_v2_south")], "one side alone is drawn again from the finished front of an earlier round")
    sides = {f: np.full((4, 6, 4), i, np.float32) for i, f in enumerate(("south", "east", "north"))}
    sides["east"][:, 0] = 9
    got = F.worker_side(sides, ("east", "south", "north"))
    check(got[0][0, -1, 0] == 9 and got[1][0, 0, 0] == 2 and got[2][0, 0, 0] == 0, "a bench shows its front on the game's north picture, its back on south, and its front at the left on east")
    arms = np.zeros((100, 100, 4), np.float32)
    arms[10:90, 45:55] = arms[20:25, 5:95] = 1
    tall = F.fit_box(arms, (200, 200), box=(0.4, 0.2, 0.6, 0.7), tall=True)[..., 3] > 0.5
    check(abs(int(tall.any(1).sum()) - 100) <= 2, "a figure with spread arms keeps the height of its box")
    pane = np.ones((16, 16, 4), np.float32)
    pane[:, :8, :3], pane[:, 8:, :3] = (0.1, 0.6, 0.2), 0.4
    half = F.see_through(pane, 0.6)
    check(abs(half[8, 2, 3] - 0.6) < 0.02 and half[8, 12, 3] == 1,
          "coloured glass turns half clear and its metal stays solid")
    check("Transparent" in F.wire(xml, "B", dict(kind="single", tex="Ours/B", see=dict(part=0.6))), "a see-through picture gets the shader that can draw it")
    again = F.repaint_rows([("fuel_refinery", TEXT["fuel_refinery"])], 3, 1, "", 20)
    check({(q["id"], q["derive_from"], q["canvas_w"]) for q in again} == {(f"fixt_fuel_refinery_v3_{f}", f"fixt_fuel_refinery_v1_{f}", 1024) for f in ("south", "east", "north")}, "a repaint takes each side from its own earlier picture, at the finer size")
    bars = np.zeros((600, 4, 4), np.float32)
    bars[200:350] = 1
    wide = int((F.pressed(bars, 200 / 600, 350 / 600, 0.74)[:, 0, 0] > 0.5).sum())
    check(abs(wide - 111) <= 2, f"a pressed part ends at its named share of its height ({wide} of 150 rows, 111 wanted)")
    # --- a wall sheet
    rng = np.random.default_rng(1)
    mat = np.dstack([rng.random((256, 256)).astype(np.float32)] * 3 + [np.ones((256, 256), np.float32)])
    band = mat.copy()
    band[:80, :, 3] = band[170:, :, 3] = 0
    page, icon = M.wall(dict(colours=[(95, 70, 50)]), [mat, band])
    a = M.rgba(page)
    tile = lambda i: a[(3 - i // 4) * M.S:(4 - i // 4) * M.S, i % 4 * M.S:(i % 4 + 1) * M.S]  # noqa: E731
    lo, hi = M.PAD, M.S - M.PAD
    left, right = tile(M.E | M.WEST)[:, hi - 1], tile(M.E | M.WEST)[:, lo]
    inside = np.abs(np.diff(tile(M.E | M.WEST)[60:200, lo:hi, 0], axis=1)).mean()
    check(np.abs(left - right)[60:200, 0].mean() < 2 * inside, "two joined tiles meet with no more of a step than the material has inside")
    check(all((tile(i)[M.S // 2, lo, 3] > 0.9) and (tile(i)[M.S // 2, hi - 1, 3] > 0.9) for i in range(16)), "every tile fills its cell")
    check(all((tile(i)[:, 0, 3].max() > 0.9) == bool(i & M.WEST) and (tile(i)[0, :, 3].max() > 0.9) == bool(i & M.N) for i in range(16)), "a tile runs on only on the sides it joins")
    front, top = tile(0)[hi - 30:hi - 4, lo + 20:hi - 20, 0].mean(), tile(0)[lo + 40:lo + 100, lo + 20:hi - 20, 0].mean()
    check(front < 0.85 * top, "the upright front is darker than the top")
    rpage = M.rgba(M.rough(dict(files=["raw_resources/junk.png"]), [mat])[0])
    rtile = lambda i: rpage[(3 - i // 4) * M.S:(4 - i // 4) * M.S, i % 4 * M.S:(i % 4 + 1) * M.S]  # noqa: E731
    check(np.abs(rtile(M.E)[:, hi - 1, 3] - rtile(M.WEST)[:, lo, 3]).max() < 0.05
          and np.abs(rtile(M.SOUTH)[hi - 1, :, 3] - rtile(M.N)[lo, :, 3]).max() < 0.05,
          "joined rough tiles meet cleanly at their displayed cell edges")
    # --- a drawn side put right
    slab = np.zeros((512, 512, 4), np.float32)
    slab[297:356, 155:349] = slab[226:297, 240:270] = (0.6, 0.6, 0.6, 1)
    nape = M.raised_nape(slab, 155, 240, 250, 297, 329, 355)[..., 3]
    check(nape[253, 200] > 0.9 and nape[245, 200] < 0.1 and nape[290, 300] < 0.1 and nape[354, 158] < 0.1 and nape[230, 255] > 0.9, "a raised nape stands at its named row, only behind the arm, with a round lower corner")
    knot, lock = np.zeros((512, 512, 4), np.float32), np.zeros((512, 512, 4), np.float32)
    knot[90:200, 165:285] = (0.1, 0.1, 0.1, 1)
    lock[140:330, 60:200] = (0.5, 0.5, 0.5, 1)
    hung = M.hanging_tail(knot, lock, 20, 1.22, (199, 150), (206, 100))
    check(np.flatnonzero(hung[..., 3].max(1) > 0.5)[-1] > 300 and hung[180, 270, 3] > 0.9 and abs(hung[105, 225, 0] - 0.1) < 0.02, "a hung tail falls past the mound and leaves the mound and the ring as drawn")
    print(f"selftest_fixture_redraw: {len(FAILED)} failed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
