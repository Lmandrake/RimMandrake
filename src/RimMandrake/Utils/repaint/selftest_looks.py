#!/usr/bin/env python3
"""selftest_looks.py: twelve things go out in four looks, come back with the painter's marks, and end as one sheet of four rooms.

Page: design/specs/2026-12-31-baroque-looks/boundary.md; each `t_` function is one promise by name. A temporary work folder and a temporary queue;
the real fill_queue.py files into it and the real looks.md is read; no model is asked and nothing is drawn. The picture tests need scipy, which only
the graphics Python holds (~/.venvs/rwgfx), so the test starts itself again there; without it the test fails with NOT RUN.

    python3 src/RimMandrake/Utils/repaint/selftest_looks.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GFX = Path.home() / ".venvs/rwgfx/bin/python3"
try:
    import scipy  # noqa: F401
except ImportError:
    if GFX.is_file() and not os.environ.get("RM_REPAINT_SELFTEST_AGAIN"):
        os.execve(str(GFX), [str(GFX), *sys.argv], {**os.environ, "RM_REPAINT_SELFTEST_AGAIN": "1"})
    raise SystemExit("NOT RUN: no Python with scipy here (%s)" % GFX)

ROOM = Path(tempfile.mkdtemp(prefix="looks_"))
os.environ.update(RM_REPAINT_WORK=str(ROOM / "data/vanilla_repaint"), RM_LOOKS_WORK=str(ROOM / "data/looks"), ARTPIPE_STATE_DIR=str(ROOM / "queue"))
sys.path.insert(0, str(HERE))
import looks as L  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

V, FAILS = L.V, []
SIDES = {"Table1x2c": ("_east", "_north"), "ToolCabinet": ("_east", "_north"), "PlantPot": ("",)}
WIDE = {"Dresser": (128, 64), "Shelf": (128, 64)}


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("PASS " if ok else "FAIL ") + name + ("  (%s)" % detail if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def set_up() -> None:
    """A game of twelve things, an empty queue, and a stand-in for our finished pictures (a slim clone holds none)."""
    import shutil
    shutil.rmtree(ROOM, ignore_errors=True)
    for d in ("pending", "active", "done", "failed", "cancelled", "_artsrc"):
        (ROOM / "queue" / d).mkdir(parents=True)
    (ROOM / "game").mkdir()
    fams = []
    for t in L.THINGS:
        pics = []
        for s in SIDES.get(t, ("_south", "_east", "_north")):
            im = Image.new("RGBA", WIDE.get(t, (128, 128)), (0, 0, 0, 0))
            ImageDraw.Draw(im).rectangle((10, 8, im.width - 11, im.height - 9), fill=(230, 230, 230, 255), outline=(0, 0, 0, 255), width=4)
            im.save(ROOM / "game" / (t + s + ".png"))
            pics.append(dict(key="things/%s%s" % (t.lower(), s), file=str(ROOM / "game" / (t + s + ".png")), mask=None))
        fams.append(dict(names=[t], path="things/" + t.lower(), label=t, desc="", draw=[2.0, 1.0] if t in WIDE else [1.0, 1.0], plant=False, pics=pics))
    L.CENSUS.parent.mkdir(parents=True)
    L.CENSUS.write_text(json.dumps(fams))
    old = ROOM / "old.png"
    im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((4, 4, 60, 60), fill=(90, 160, 200, 255))
    im.save(old)
    L.STRIP = {k: [str(old)] * 3 for k in L.LOOKS}
    L.BESIDE = [(str(old), 9, 2, 1)]
    L.WORK.mkdir(parents=True)


def bed(size, frame=(255, 0, 255), blanket=(0, 255, 0)):
    """A painted bed: a shaded frame in magenta, a shaded blanket in green, a cream pillow and a brown strap on the frame."""
    w, h = size
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    shade = lambda c, k: tuple(round(v * k) for v in c) + (255,)
    d.rectangle((0, 0, w - 1, h - 1), fill=shade(frame, 1))
    d.rectangle((0, h * 3 // 4, w - 1, h - 1), fill=shade(frame, .45))
    d.rectangle((w // 8, h // 8, w * 7 // 8, h * 7 // 8), fill=shade(blanket, .9))
    d.rectangle((w // 8, h // 2, w * 7 // 8, h * 5 // 8), fill=shade(blanket, .4))
    d.rectangle((w // 4, h // 7, w * 3 // 4, h // 3), fill=(236, 226, 205, 255))
    d.rectangle((0, h // 2 - 6, w // 10, h // 2 + 6), fill=(120, 78, 40, 255))
    return im


def paint(how=None) -> list[str]:
    """The painter's part: each waiting sheet comes back with a painting over each draft; `how(name, n, picture)` may change or drop one."""
    q, out = ROOM / "queue", []
    for job in sorted((q / "pending").glob("*.json")):
        name = job.stem
        rec, sheet = V.book()["sheets"][name], Image.open(L.WORK / "guides" / (name + ".png")).convert("RGBA")
        for n, p in enumerate(rec["places"]):
            x0, y0, x1, y1 = p["box"]
            sheet.paste((0, 0, 0, 0), tuple(p["box"]))
            im = bed((x1 - x0, y1 - y0))
            im = how(name, n, im) if how else im
            if im:
                sheet.paste(im, (x0, y0), im)
        (q / "_artsrc" / name).mkdir(parents=True)
        sheet.save(q / "_artsrc" / name / (name + ".png"))
        (q / "done" / (name + ".manifest.json")).write_text("{}")
        job.unlink()
        out.append(name)
    return out


def judge(thing=lambda text: "PASS", redo=(), seen=None):
    """A stand-in judge: `thing` answers for one thing, `redo` is what the judge of the rooms sends back."""
    def asker(text, pictures, schema, name):
        if seen is not None:
            seen.append((name, [Path(p) for p in pictures], text))
        if "redo" in schema["required"]:
            return dict(redo=list(redo), say="They tell apart.", judge="a test")
        v = thing(text)
        return dict(verdict=v, why="seen", fix="the lid is whole" if v == "REDO" else "", judge="a test")
    return asker


def t_the_page_is_the_order():
    set_up()
    looks, fams = L.page(), L.things()
    check("the page holds four looks of twelve things", len(fams) == 48 and all(len(r["things"]) == 12 for r in looks.values()))
    lost = []
    for i, f in fams.items():
        text, r = L.words(f, looks[f["look"]]), looks[f["look"]]
        what, dyed = r["things"][f["name"]]
        lost += [(i, k) for k in ("Materials", "Colours", "Wear", "Light", "Shapes", "Like") if r[k] not in text]
        lost += [i] * (what not in text) + [i] * (bool(dyed) != ("pure magenta" in text)) + [i] * ((f["name"] in L.BEDS) != ("pure green" in text)) + [i] * ("Star Wars" in text or "None" in text)
    check("each order has the words of its look and its thing, its marks and no name of a film", not lost, str(lost[:4]))
    real = L.PAGE
    L.PAGE = ROOM / "looks.md"
    try:
        L.PAGE.write_text(real.read_text().replace("| Shelf |", "| Shelv |", 1))
        L.page()
        check("a thing that the page lacks stops the order with its name", False)
    except SystemExit as e:
        check("a thing that the page lacks stops the order with its name", "Industrial" in str(e) and "Shelf" in str(e), str(e))
    finally:
        L.PAGE = real


def t_one_thing_one_sheet():
    set_up()
    check("an order of one look files twelve sheets, and the next order of it none", (L.order(["modern"]), L.order(["modern"])) == (12, 0))
    jobs = [json.loads(p.read_text()) for p in (ROOM / "queue/pending").glob("*.json")]
    check("the jobs stand before the other art that waits", {j["priority"] for j in jobs} == {20}, str({j["priority"] for j in jobs}))
    b = V.book()
    check("all sides of a thing on its one sheet", sorted(len(r["places"]) for r in b["sheets"].values()) == [1, 2, 2] + [3] * 9)
    out = [r["thing"] for r in b["sheets"].values() for p in r["places"] if not (p["cell"][0] <= p["box"][0] and p["cell"][1] <= p["box"][1] and p["box"][2] <= p["cell"][0] + p["cell"][2] and p["box"][3] <= L.TOP)]
    check("each draft lies whole in its own place above the strip", not out, str(out))
    paint()
    name = b["things"]["modern_dresser"]["sheet"]
    new = V.cut(name, b["sheets"][name], ROOM / "queue/_artsrc" / name / (name + ".png"))
    blue = [k for k, im in new.items() if (np.asarray(im)[..., :3][np.asarray(im)[..., 3] > 30] == (90, 160, 200)).all(-1).any()]
    check("each side comes back in its place, and nothing of the strip with it", list(new) == ["Modern/Dresser_south", "Modern/Dresser_east", "Modern/Dresser_north"] and not blue and
          all(abs(a - b) <= 1 for a, b in zip(V._box(new["Modern/Dresser_south"].resize((128, 64))), (10, 8, 118, 56))), "%s %s" % (blue, V._box(new["Modern/Dresser_south"])))


def t_the_mask_follows_the_paint():
    im, m = L.unmark(bed((400, 400)))
    a, k = np.asarray(im).astype(int), np.asarray(m).astype(int)
    check("the frame is red, the blanket green, the pillow and the strap black, light and shade alike", all(tuple(k[y, x] > 127) == want for (x, y), want in {
        (30, 60): (True, False, False), (200, 385): (True, False, False), (60, 160): (False, True, False), (200, 225): (False, True, False), (200, 90): (False, False, False), (15, 200): (False, False, False)}.items()))
    check("the marks are grey light and shade in the picture", all(max(a[y, x][:3]) - min(a[y, x][:3]) <= 2 for x, y in ((30, 60), (200, 385), (60, 160), (200, 225))) and a[60, 30, 0] > 200 > 140 > a[385, 200, 0] > 60)
    check("what has no mark keeps its colour", tuple(a[90, 200][:3]) == (236, 226, 205) and tuple(a[200, 15][:3]) == (120, 78, 40), str((a[90, 200], a[200, 15])))
    edge = np.abs(np.argmax(k[60, :, 1] > 127) - 50)
    check("the mask ends at the painted edge", edge <= 2, str(edge))
    glow = bed((400, 400))
    ImageDraw.Draw(glow).rectangle((10, 195, 30, 201), fill=(240, 220, 240, 255))      # magenta spill on the strap beside the frame
    ImageDraw.Draw(glow).rectangle((10, 20, 60, 30), fill=(255, 205, 255, 255))        # the brightest place of the frame, nearly white
    im, m = L.unmark(glow)
    a, k = np.asarray(im).astype(int), np.asarray(m).astype(int)
    check("a nearly white light on the frame belongs to the frame", k[25, 35, 0] > 127 and a[25, 35, :3].min() > 200, str((k[25, 35], a[25, 35])))
    check("magenta spill beside the frame stays out of the mask and loses its cast", not k[198, 20].any() and min(a[198, 20, 0], a[198, 20, 2]) - a[198, 20, 1] <= 2, str((k[198, 20], a[198, 20])))
    ImageDraw.Draw(glow).line((120, 80, 280, 80), fill=(255, 0, 255, 255))             # a thread of the mark on the pillow, too thin to be a part
    im, m = L.unmark(glow)
    x = np.asarray(im).astype(int)[80, 200]
    check("no thread of the mark's colour stays", not np.asarray(m)[80, 200].any() and min(x[0], x[2]) - x[1] <= 24, str(x))
    rust = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(rust)
    for n, c in enumerate(((150, 70, 35), (90, 125, 105), (40, 200, 230), (245, 170, 60), (40, 90, 190))):          # rust, verdigris, cyan light, amber, factory blue
        d.rectangle((0, n * 40, 199, n * 40 + 39), fill=(*c, 255))
    im, m = L.unmark(rust)
    check("rust, verdigris, cyan, amber and blue are no marks and stay as they are", not np.asarray(m).any() and (np.asarray(im) == np.asarray(rust)).all())
    set_up()
    L.order(["modern", "diningchair"])

    def green_chair(name, n, im):
        c = Image.new("RGBA", im.size, (255, 0, 255, 255))
        w, h = im.size
        ImageDraw.Draw(c).rectangle((w // 4, h // 4, w * 3 // 4, h * 3 // 4), fill=(40, 180, 50, 255))
        return c
    paint(green_chair)
    L.tick(1, judge(), lambda *_: None)
    chair = L.WORK / "painted/Modern/DiningChair_south.png"
    ca, cm = np.asarray(Image.open(chair).convert("RGBA")).astype(int), np.asarray(Image.open(L.mask_of(chair)).convert("RGB")).astype(int)
    cy, cx = ca.shape[0] // 2, ca.shape[1] // 2
    check("green paint on a non-bed is no mark and keeps its colour", cm[cy, cx, 1] == 0 and tuple(ca[cy, cx, :3]) == (40, 180, 50), str((cm[cy, cx], ca[cy, cx])))


def t_a_dyed_bed_changes_in_its_parts_only():
    im, m = L.unmark(bed((400, 400)))
    wood, steel = (np.asarray(L.dye(im, m, L.COLOUR[c])).astype(int) for c in ("wood", "steel"))
    red = np.asarray(L.dye(im, m, L.COLOUR["wood"], (200, 40, 40))).astype(int)
    k = np.asarray(m).astype(int)
    frame, blanket, rest = k[..., 0] > 250, k[..., 1] > 250, k[..., :2].sum(-1) == 0
    moved = lambda a, b: np.abs(a - b)[..., :3].max(-1)
    check("another material changes the whole frame and nothing else", (moved(wood, steel)[frame] > 8).all() and moved(wood, steel)[blanket | rest].max() <= 1, str((moved(wood, steel)[frame].min(), moved(wood, steel)[blanket | rest].max())))
    check("another blanket changes the whole blanket and nothing else", (moved(wood, red)[blanket] > 8).all() and moved(wood, red)[frame | rest].max() <= 1, str((moved(wood, red)[blanket].min(), moved(wood, red)[frame | rest].max())))


def t_a_thing_without_its_mark_is_no_pass():
    set_up()
    L.order(["modern", "bed", "dresser", "endtable", "electricstove"])

    def how(name, n, im):
        if "_dresser" in name or "stove" in name:
            return Image.new("RGBA", im.size, (140, 120, 100, 255))         # no mark at all
        if "endtable" in name and n == 1:
            return None
        return bed(im.size, blanket=(140, 120, 100)) if "_bed" in name else im
    paint(how)
    r = L.tick(1, judge(), lambda *_: None)
    t = V.book()["things"]
    check("no magenta, no green and a missing side are drawn again though the judge says PASS", r["ordered_again"] == 3 and (r["passed"], r["refused"]) == (1, 3), str(r))
    texts = {p.stem: json.loads(p.read_text())["prompt"] for p in (ROOM / "queue/pending").glob("*.json")}
    check("the new order says what was missing", "This time: in every view this part" in texts.get("bbl_modern_dresser_r2", "") and "This time: in every view the whole blanket" in texts.get("bbl_modern_bed_r2", "") and
          "This time: every side" in texts.get("bbl_modern_endtable_r2", ""), str(list(texts)))
    check("a stove takes no material and needs no mark", t["modern_electricstove"]["verdict"] == "PASS" and not list((L.WORK / "painted").rglob("ElectricStove*m.png")))


def t_rounds_end():
    from builder_wishes import rounds
    set_up()
    L.order(["scrapper", "bed", "plantpot"])
    q = ROOM / "queue"
    pot = q / "pending/bbl_scrapper_plantpot_r1.json"
    (q / "failed/bbl_scrapper_plantpot_r1.manifest.json").write_text(json.dumps({"note": "rejected by the safety system"}))
    pot.unlink()
    n = 0
    while paint() and n < rounds() + 2:
        L.tick(1, judge(lambda text: "REDO"), lambda *_: None)
        n += 1
    t = V.book()["things"]
    check("a refused thing is drawn as often as the setting says", n == rounds() and t["scrapper_bed"]["verdict"] == "REDO" and t["scrapper_bed"]["rounds"] == rounds(), "%d %s" % (n, t))
    check("a sheet that the image service refused is never ordered again", t["scrapper_plantpot"]["verdict"] == "REFUSED" and t["scrapper_plantpot"]["rounds"] == 1)


def t_no_verdict_is_no_pass():
    set_up()
    L.order(["modern", "bed"])
    paint()

    def broken(*_):
        raise RuntimeError("no answer")
    r = L.tick(1, broken, lambda *_: None)
    check("no answer leaves the thing open, and the next tick asks again", (r["unjudged"], r["passed"]) == (1, 0) and L.tick(1, judge(), lambda *_: None)["passed"] == 1, str(r))


def t_the_rooms_come_by_themselves():
    set_up()
    told, seen = [], []
    check("nothing ordered: the tick does nothing", L.tick(1, judge(), told.append)["says"] == "nothing is ordered")
    L.order([])
    check("the painter has not come yet: 48 wait, nobody is asked", L.tick(1, judge(seen=seen), told.append)["waiting"] == 48 and not seen)
    paint()
    r = L.tick(4, judge(redo=[dict(look="Modern", thing="Shelf", fix="a thin shelf")]), told.append)
    check("what the judge of the rooms refuses is drawn again before he hears of it", r["ordered_again"] == 1 and not told and [p.stem for p in (ROOM / "queue/pending").glob("*.json")] == ["bbl_modern_shelf_r2"], str(r))
    paint()
    r = L.tick(4, judge(seen=seen), told.append)
    sheet = [p for n, ps, _ in seen for p in ps if p.name == "rooms_in_four_looks.png"]
    check("all settled: the sheet is there, was judged, and one line names it", len(told) == 1 and len(sheet) == 1 and sheet[0].is_file() and str(sheet[0]) in told[0] and "none." in told[0], "%s %s" % (told, r))
    check("the rooms show the painted things", len(np.unique(np.asarray(Image.open(sheet[0]).convert("RGB")).reshape(-1, 3), axis=0)) > 20)
    L.tick(4, judge(), told.append)
    check("the line comes once", len(told) == 1)
    from builder_wishes import rounds
    b = V.book()
    b["things"]["scrapper_plantpot"].update(verdict="REFUSED", why="safety refusal")
    b["things"]["modern_dresser"]["rounds"] = rounds()
    V.keep(b)
    r = L.tick(4, judge(redo=[dict(look="Scrapper", thing="PlantPot", fix="a plain pot"), dict(look="Modern", thing="Dresser", fix="a neat dresser")]), told.append)
    check("refused or max-round things named by the room judge are not drawn again and are named in the line",
          r["ordered_again"] == 0 and not list((ROOM / "queue/pending").glob("*.json")) and len(told) == 2 and
          "Scrapper PlantPot" in told[1] and "Modern Dresser" in told[1] and V.book()["things"]["scrapper_plantpot"]["verdict"] == "REFUSED",
          "%s %s" % (r, told[-1:]))


def t_a_hold_stops_an_order_and_a_second_round():
    import control
    import vanilla_hold as H
    set_up()
    told = []
    waiting = lambda: sorted(p.stem for p in (ROOM / "queue/pending").glob("*.json"))
    hold = lambda on: control.switch(H.SCOPE, on, "a test", extra={"standing": {"rule": "until the talk"}} if on else None)
    hold(True)
    try:
        L.order([])
        said = ""
    except SystemExit as e:
        said = str(e)
    check("the order is refused with the reason and the command that lifts it", "a test" in said and H.LIFT in said and not waiting() and not V.book()["sheets"], said)
    hold(False)
    L.order([])
    paint()
    hold(True)
    r = L.tick(4, judge(lambda text: "REDO" if "Its look is called Modern" in text and "a chest of drawers" in text else "PASS"), told.append)
    t = V.book()["things"]
    bad = [i for i, x in t.items() if x["verdict"] == "REDO"]
    check("what is drawn is judged, the refused thing waits, and nobody is told that all is settled", bad and r["passed"] == 48 - len(bad) and r["ordered_again"] == 0 and not waiting() and not told and "a test" in r.get("says", ""), "%s %s %s" % (bad, r, told))
    hold(False)
    r = L.tick(4, judge(), told.append)
    check("after the lift the next tick draws it again", r["ordered_again"] == len(bad) == len(waiting()), str(r))
    paint()
    hold(True)
    r = L.tick(4, judge(redo=[dict(look="Modern", thing="Shelf", fix="a thin shelf")]), told.append)
    check("what the judge of the rooms refuses waits too", r["ordered_again"] == 0 and not waiting() and not told and "a test" in r.get("says", ""), "%s %s" % (r, told))
    hold(False)
    r = L.tick(4, judge(), told.append)
    check("and is drawn after the lift", waiting() == ["bbl_modern_shelf_r2"], str(r))


def main() -> int:
    import shutil
    try:
        t_the_page_is_the_order()
        t_one_thing_one_sheet()
        t_the_mask_follows_the_paint()
        t_a_dyed_bed_changes_in_its_parts_only()
        t_a_thing_without_its_mark_is_no_pass()
        t_rounds_end()
        t_no_verdict_is_no_pass()
        t_the_rooms_come_by_themselves()
        t_a_hold_stops_an_order_and_a_second_round()
        import re
        text = Path(__file__).read_text()
        lost = [n for n in re.findall(r"^def (t_\w+)", text, re.M) if "        %s()\n" % n not in text]
        check("no test is forgotten", not lost, str(lost))
    finally:
        shutil.rmtree(ROOM, ignore_errors=True)
    print("%d check(s) failed" % len(FAILS) if FAILS else "all green")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
