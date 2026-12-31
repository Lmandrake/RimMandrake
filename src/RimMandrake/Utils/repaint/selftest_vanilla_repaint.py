#!/usr/bin/env python3
"""selftest_vanilla_repaint.py: a family of the game's pictures goes out on one guide sheet and comes back in the game's own places.

Page: design/specs/2026-12-30-vanilla-repaint/boundary.md; each `t_` function is one promise by name. A temporary work folder and a temporary
queue; the real fill_queue.py files into it; no model is asked, no game file is read and nothing is drawn. The picture tests need scipy, which
only the graphics Python holds (~/.venvs/rwgfx), so the test starts itself again there; without it they say NOT RUN and the test fails.

    python3 src/RimMandrake/Utils/repaint/selftest_vanilla_repaint.py
"""
from __future__ import annotations

import json
import os
import re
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

ROOM = Path(tempfile.mkdtemp(prefix="vanilla_repaint_"))
os.environ["RM_REPAINT_WORK"] = str(ROOM / "work")
os.environ["ARTPIPE_STATE_DIR"] = str(ROOM / "queue")
sys.path.insert(0, str(HERE))
import vanilla_repaint as V  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

FAILS: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("PASS " if ok else "FAIL ") + name + ("  (%s)" % detail if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def picture(name: str, box, colour=(180, 180, 180), size=128) -> str:
    """A flat drawing with a thick black line, as the game has them."""
    p = ROOM / "Textures" / (name + ".png")
    p.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(im).rectangle(box, fill=(*colour, 255), outline=(0, 0, 0, 255), width=6)
    im.save(p)
    return str(p)


def family(name: str, sides=("_south", "_east", "_north"), cat="Building", box=(20, 30, 107, 99), **more) -> dict:
    f = dict(path="things/" + name, names=[name.title()], pack="Core", stuff=False, colours=[], ours=False, plant=False, apparel=False, link="", weapon=False, label=name, desc="A thing.",
             cat=cat, cls="", gc="", shader="", draw=[1.0, 1.0], grown=None, desig="Furniture", tcat=[], pics=[dict(key="things/%s%s" % (name, s), file=picture(name + s, box), mask=None) for s in sides])
    return {**f, **more}


def set_up(*fams) -> list[dict]:
    import shutil
    for d in (V.WORK, ROOM / "queue"):
        shutil.rmtree(d, ignore_errors=True)
    V.WORK.mkdir(parents=True)
    for s in ("pending", "active", "done", "failed", "cancelled", "_artsrc"):
        (ROOM / "queue" / s).mkdir(parents=True)
    (V.WORK / "census.json").write_text(json.dumps(list(fams)))
    return V.families()


def painted(change=lambda im: im) -> list[str]:
    """The painter's part: every waiting sheet comes back as its own guide, changed by `change`."""
    q, out = ROOM / "queue", []
    for job in sorted((q / "pending").glob("*.json")):
        n = job.stem
        (q / "_artsrc" / n).mkdir(parents=True)
        change(Image.open(V.WORK / "guides" / (n + ".png")).convert("RGBA")).save(q / "_artsrc" / n / (n + ".png"))
        (q / "done" / (n + ".manifest.json")).write_text("{}")
        job.unlink()
        out.append(n)
    return out


def says(verdict, seen=None):
    def asker(sheet, names, told):
        if seen is not None:
            seen.append((sheet, told))
        return {n: dict(name=n, verdict=verdict(n, told), why="w", fix="the lid is whole", judge="a test") for n in names}
    return asker


def t_a_family_never_splits():
    fams = [family("a"), family("b"), family("c", ("",)), family("d", ("_south", "_east")), family("e", tuple("_" + c for c in "abcdefgh"))]
    sheets = V.pack(set_up(*fams))
    homes = {n: [i for i, s in enumerate(sheets) for f, _ in s if f["names"][0] == n] for n in "ABCDE"}
    check("each family of up to six stands on one sheet", all(len(homes[n]) == 1 for n in "ABCD"), str(homes))
    check("no sheet holds more than six pictures", all(sum(len(p) for _, p in s) <= 6 for s in sheets))
    check("a family of eight comes on two sheets, whole", sorted(len(p) for s in sheets for f, p in s if f["names"][0] == "E") == [2, 6])
    set_up(family("big", tuple("_" + c for c in "abcdefgh")), family("stool"))
    filed = V.order(1, [], 50)
    check("an order of one sheet files a family of eight whole, and no other family", filed == 2 and [len(v["sheets"]) for v in V.book()["things"].values()] == [2], "%d %s" % (filed, list(V.book()["things"])))


def t_small_signs_come_twelve_to_a_sheet():
    sheets = V.pack(set_up(*[family("sign%d" % i, ("",), "Icon") for i in range(13)]))
    check("thirteen signs make a sheet of twelve and a sheet of one", [sum(len(p) for _, p in s) for s in sheets] == [12, 1])


def t_a_painting_comes_back_in_its_own_place():
    set_up(family("bench"))
    V.order(0, [], 50)
    n = painted()[0]
    new = V.cut(n, V.book()["sheets"][n], ROOM / "queue/_artsrc" / n / (n + ".png"))
    im = new["things/bench_south"]
    k = im.width / 128
    check("same box as the game's picture, larger", k > 1 and all(abs(a / k - b) <= 1 for a, b in zip(V._box(im), (20, 30, 108, 100))), str((im.size, V._box(im))))

    def soft(im):
        out = Image.new("RGBA", im.size, (0, 0, 0, 0))
        out.paste((200, 200, 200, 128), (0, 0), im.getchannel("A").point(lambda v: 255 if v > 30 else 0))
        return out
    set_up(family("veil"))
    V.order(0, [], 50)
    n = painted(soft)[0]
    im = V.cut(n, V.book()["sheets"][n], ROOM / "queue/_artsrc" / n / (n + ".png"))["things/veil_south"]
    x0, y0, x1, y1 = V._box(im)
    got = im.getpixel(((x0 + x1) // 2, (y0 + y1) // 2))
    check("a half-clear part keeps its colour and its clearness", all(abs(a - b) <= 3 for a, b in zip(got, (200, 200, 200, 128))), str(got))


def t_a_missing_painting_is_none():
    set_up(family("bench"))
    V.order(0, [], 50)

    def wipe(im):
        im.paste((0, 0, 0, 0), (0, 0, 512, 512))
        return im
    n = painted(wipe)[0]
    new = V.cut(n, V.book()["sheets"][n], ROOM / "queue/_artsrc" / n / (n + ".png"))
    check("the wiped first place gives None, the others a picture", [v is None for v in new.values()] == [True, False, False])
    set_up(family("bench"), family("lamp"))
    V.order(0, [], 50)
    painted(wipe)
    name = "a PASS of the judge does not pass a thing with a missing picture"
    try:
        r = V.judge(1, False, says(lambda *_: "PASS"))
    except Exception as e:  # noqa: BLE001 - a round that stops is the failure this check names
        check(name, False, "%s: %s" % (type(e).__name__, e))
        return
    verdicts = {k.split("_")[0]: t["verdict"] for k, t in V.book()["things"].items()}
    check(name, verdicts == {"bench": "REDO", "lamp": "PASS"} and (r["passed"], r["refused"]) == (1, 1), "%s %s" % (verdicts, r))
    check("nothing of the thing with a missing picture is kept as passed", not list((V.WORK / "passed").rglob("bench_*.png")) and len(list((V.WORK / "passed").rglob("lamp_*.png"))) == 3)


def t_the_mask_covers_the_old_line():
    f = family("bed", ("_south",), stuff=True, shader="CutoutComplex")
    m = Image.new("RGB", (128, 128), (0, 0, 0))
    ImageDraw.Draw(m).rectangle((23, 33, 104, 96), fill=(255, 0, 0))          # the mask of the game ends inside its line
    m.save(ROOM / "Textures/bed_southm.png")
    f["pics"][0]["mask"] = str(ROOM / "Textures/bed_southm.png")
    out = V.mask_for(f["pics"][0], (512, 512))
    check("the old line is dyed too", out.getpixel((21 * 4, 60 * 4))[0] > 200 and out.getpixel((60 * 4, 60 * 4))[0] > 200, str(out.getpixel((84, 240))))


def t_only_the_refused_thing_is_drawn_again():
    set_up(family("lamp"), family("chest"))
    V.order(0, [], 50)
    painted()
    r = V.judge(1, True, says(lambda n, told: "REDO" if "chest" in told[int(n[1:]) - 1] else "PASS"))
    b, jobs = V.book(), list((ROOM / "queue/pending").glob("*.json"))
    check("one passed, one ordered again", (r["passed"], r["ordered_again"], len(jobs)) == (1, 1, 1), str(r))
    order = json.loads(jobs[0].read_text())["prompt"] if jobs else ""
    check("the new order names only the refused thing and carries the fix", "the lid is whole" in order and "lamp" not in order.split("Paint over")[-1], order[:200])
    check("the passed pictures lie under the game's own path", len(list((V.WORK / "passed").rglob("lamp_*.png"))) == 3 and not list((V.WORK / "passed").rglob("chest_*.png")))
    check("the lamp is done", [t["verdict"] for k, t in b["things"].items() if "lamp" in k] == ["PASS"])


def t_rounds_end():
    from builder_wishes import rounds
    set_up(family("bad"))
    V.order(0, [], 50)
    n = 0
    while painted():
        V.judge(1, True, says(lambda *_: "REDO"))
        n += 1
        if n > rounds() + 2:
            break
    check("a thing is drawn as often as the setting says, then it stays REDO", n == rounds() and [t["verdict"] for t in V.book()["things"].values()] == ["REDO"], str(n))


def t_a_no_of_the_image_service_stands():
    set_up(family("mine"))
    V.order(0, [], 50)
    q = ROOM / "queue"
    for job in (q / "pending").glob("*.json"):
        (q / "failed" / (job.stem + ".manifest.json")).write_text(json.dumps({"note": "rejected by the safety system"}))
        job.unlink()
    asked = []
    r = V.judge(1, True, says(lambda *_: "PASS", asked))
    check("no judge is asked, nothing is ordered again", not asked and r["ordered_again"] == 0 and not list((q / "pending").glob("*.json")), str(r))
    check("the book says REFUSED", [t["verdict"] for t in V.book()["things"].values()] == ["REFUSED"])
    check("an order of everything leaves it out", V.order(0, [], 50) == 0)


def t_no_verdict_is_no_pass():
    set_up(family("a"))
    V.order(0, [], 50)
    painted()

    def broken(*_):
        raise RuntimeError("the judge left out T1")
    r = V.judge(1, True, broken)
    check("unjudged is counted, and the sheet is judged by the next call", (r["unjudged"], r["passed"]) == (1, 0) and V.judge(1, True, says(lambda *_: "PASS"))["passed"] == 1, str(r))


def t_what_is_kept_is_never_ordered():
    fams = set_up(family("ours", ours=True), family("gate", cls="Building_Door"), family("wall", link="Basic"), family("coat", apparel=True), family("stool"))
    check("only the stool is painted", [f["names"][0] for f in fams] == ["Stool"], str([f["names"] for f in fams]))


def t_an_unknown_name_is_said():
    set_up(family("stool"))
    try:
        V.order(0, ["stol"], 50)
        check("a name that is not in the list stops the order", False)
    except SystemExit as e:
        check("a name that is not in the list stops the order", "stol" in str(e))


# ------------------------------------------------------------------ the mod Repaint (repaint_mod.py)
def t_the_mod_leaves_out_what_may_not_ship():
    import repaint_mod as M
    game = "/x/ludeon.rimworld.core/textures/Things/%s.png"

    def fam(path, n=1, file=game):
        return dict(path="things/" + path, pics=[dict(key="things/%s_%d" % (path, i), file=file % ("%s_%d" % (path, i)), mask=None) for i in range(n)])
    have = {"things/%s_%d.png" % (p, i) for p in ("a/stool", "a/ornatedoor2x1_top", "a/casketopendoor", "a/vent", "a/lamp") for i in range(2)} | {"things/a/bench_0.png"}
    out = {p: M.why_out(fam(p, 2, f), have, {"things/a/lamp_1"}, {"a_vent"}) for p, f in (
        ("a/stool", game), ("a/casketopendoor", game), ("a/ornatedoor2x1_top", game), ("a/vent", game), ("a/lamp", game), ("a/bench", game), ("a/droid", "/src/Droidworks/Textures/Things/%s.png"))}
    check("a whole thing of the game goes in, the open lid of a casket too", out["a/stool"] is None and out["a/casketopendoor"] is None, str(out))
    for p, word in (("a/ornatedoor2x1_top", "door"), ("a/vent", "judge"), ("a/lamp", "another mod of ours"), ("a/bench", "bench_1"), ("a/droid", "another mod, not of the game")):
        check("%s stays out and the reason says why" % p, word in str(out[p]), str(out[p]))


def t_a_stored_picture_fits_the_game():
    import numpy as np
    import repaint_mod as M
    sizes = {"a stool": M.size_for((1, 1), False, (64, 64), (640, 640)), "a bench": M.size_for((3.5, 1.5), False, (224, 96), (1120, 480)), "a wreck": M.size_for((13, 13), False, (1664, 1664), (1664, 1664)),
             "a rough painting": M.size_for((2, 2), False, (64, 64), (128, 128)), "a sign": M.size_for((1, 1), True, (64, 64), (384, 384)), "a wide sign": M.size_for((1, 1), True, (128, 64), (384, 192))}
    check("128 pixels a cell in powers of two, 256 to 1024; a sign 128 in its own shape", sizes == {"a stool": (256, 256), "a bench": (512, 256), "a wreck": (1024, 1024),
          "a rough painting": (128, 128), "a sign": (128, 128), "a wide sign": (128, 64)}, str(sizes))
    src, dst = ROOM / "painted.png", ROOM / "stored.png"
    im = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((100, 100, 400, 400), fill=(200, 150, 90, 255))
    im.save(src)
    M.store(str(src), str(dst), (256, 256), False, False)
    a = np.asarray(Image.open(dst).convert("RGBA")).astype(int)
    clear, body = a[..., 3] == 0, a[..., 3] > 250
    check("no clear point is dark, the body keeps its colour, the corner is clear", abs(a[clear][:, :3] - (200, 150, 90)).max() <= 20 and abs(a[body][:, :3] - (200, 150, 90)).mean() <= 3 and a[2, 2, 3] == 0,
          "%s %s" % (a[clear][:, :3].min(0), a[body][:, :3].min(0)))


def t_a_painting_out_of_its_place_is_put_right():
    import numpy as np
    import repaint_mod as M
    src, dst = ROOM / "off.png", ROOM / "right.png"
    im = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    ImageDraw.Draw(im).rectangle((92, 0, 417, 511), fill=(200, 150, 90, 255))         # a shelf 0.18 of its canvas too far to the right
    im.save(src)
    M.store(str(src), str(dst), (256, 256), False, False, (0, 0, .617, 1))
    solid = np.asarray(Image.open(dst).convert("RGBA"))[..., 3] > 110
    xs, ys = np.where(solid.any(0))[0], np.where(solid.any(1))[0]
    got = [round(float(v), 2) for v in (xs[0] / 256, (xs[-1] + 1) / 256, ys[0] / 256, (ys[-1] + 1) / 256)]
    check("the painted part stands in the box that PUT_RIGHT names", got == [0, .62, 0, 1], str(got))
    M.store(str(src), str(dst), (256, 256), False, False, (.4, 0, .6, .25), .5)
    solid = np.asarray(Image.open(dst).convert("RGBA"))[..., 3] > 110
    check("the top half alone goes into a small box", solid[:64, 102:154].mean() > .95 and solid.sum() <= 66 * 54, str(solid.sum()))
    M.store(M.ALL_RED, str(dst), (256, 256), False, True)
    check("a whole tint mask is red at every point", Image.open(dst).convert("RGB").getcolors() == [(256 * 256, (255, 0, 0))])
    there = {re.sub(r"^.*?/Textures/", "", str(p))[:-4].lower() for p in M.MOD.rglob("Textures/**/*.png")}
    if there:             # a slim clone holds no picture: then only the rule above is tested
        named = {*M.PUT_RIGHT, *M.ALSO, *(re.sub(r"_north$", "", k) + end for k, v in M.ALSO.items() for end, _box, _top in v)}
        named |= M.TINTED | {k + "m" for k in M.TINTED}
        check("each picture that PUT_RIGHT, TINTED or ALSO names is in the mod, and the south sides and the tint masks too", named <= there, str(named - there))


def t_an_expansion_that_is_absent_costs_nothing():
    import shutil
    import repaint_mod as M
    mod = ROOM / "mod"

    def put(rel, size=(256, 256)):
        (mod / rel).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGBA", size, (9, 9, 9, 255)).save(mod / rel)
    put("Textures/Things/A/Bed_south.png")
    put("Biotech/Textures/Things/A/Crib.png")
    check("without the folder rules, each expansion is a fault", sum("LoadFolders" in f for f in M.faults(mod, set())) == 5)
    shutil.copy(M.MOD / "LoadFolders.xml", mod / "LoadFolders.xml")
    check("with the mod's own LoadFolders.xml there is no fault", M.faults(mod, set()) == [], str(M.faults(mod, set())))
    put("Textures/Things/A/Bed_southm.png", (128, 128))
    put("Anomaly/Textures/Things/A/Crib.png")
    put("Textures/Things/A/Odd.png", (300, 256))
    bad = " ".join(M.faults(mod, {"things/a/bed_south"}))
    for word in ("bed_south: its mask has another size", "Crib.png stands in Biotech and in Anomaly", "Odd.png: a size of 300 x 256", "Bed_south.png: another mod of ours"):
        check("the check says: %s" % word, word.lower() in bad.lower(), bad)
    check("a mod with no picture is not clean", M.faults(ROOM / "none", set())[0].startswith("COULD NOT LOOK"))


def t_a_picture_counts_once():
    sys.path.insert(0, str(V.HERE.parents[1] / "Repaint"))
    import repaint_live as R
    want = {"MealSimple": 9, "Steel": 3, "Urn": 2}
    check("a folder of which each picture is drawn once has no fault", R.count_faults("MealSimple=9/18 Steel=3/6 Urn=2/4", want) == [])
    bad = " | ".join(R.count_faults("MealSimple=18/18 Steel=3/6", want))
    check("a folder drawn twice and a thing with no count are faults", "MealSimple: the folder has 9 pictures, the game draws 18" in bad and "Urn" in bad and "Steel" not in bad, bad)


def t_an_old_export_proves_nothing():
    sys.path.insert(0, str(V.HERE.parents[1] / "Repaint"))
    import repaint_live as R
    mod, out = ROOM / "proved", ROOM / "proof"
    for p in (mod / "Textures/Things/A/Urn.png", out / "taken/core_Things_A_Urn.png", ROOM / "ludeon.rimworld.core/textures/Things/A/Urn.png"):
        p.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGBA", (64, 64), (0, 0, 0, 255) if "ludeon" in str(p) else (200, 150, 90, 255)).save(p)         # in taken/: what a run before this one left

    class Game:          # the game takes no picture out this time
        def call(self, tool, **_):
            return {"result": "Urn=2/4"} if tool == "jawa/static_call" else {"success": False}
    was = R.HERE, R.folders, R.win, V.read_census
    R.HERE, R.folders, R.win = mod, lambda: {"Urn": 2}, str
    V.read_census = lambda: [dict(cat="Item", pics=[dict(file=str(ROOM / "ludeon.rimworld.core/textures/Things/A/Urn.png"))])]
    try:
        code = R.prove(Game(), out)
    finally:
        R.HERE, R.folders, R.win, V.read_census = was
    said = (out / "taken.txt").read_text()
    check("a picture that an earlier run left is not reported as taken", code == 1 and "COULD NOT LOOK  core" in said and "TAKEN    " not in said, "%d %s" % (code, said[:200]))


def t_no_board_holds_two_things_in_one_place():
    sys.path.insert(0, str(V.HERE.parents[1] / "Repaint"))
    import repaint_live as R
    rows = [dict(name="t%d" % i, label="thing %d" % i, group="Furniture" if i % 3 else "Items", copies=[dict(w=1 + i % 7, h=1 + i % 5)] * (1 + i % 4)) for i in range(150)]
    wide = [dict(name="low", label="wide and low", group="Items", copies=[dict(w=13, h=1)] * 4),           # 56 cells with the gaps: wider than a board
            dict(name="high", label="wide and high", group="Furniture", copies=[dict(w=13, h=13)] * 4)]     # and its two lines are higher than a board
    rows += wide
    bs = R.boards(rows)
    over = 0
    for b in bs:
        cells = [(c["x"] + dx, c["z"] + dz) for r in b["rows"] for c in r["copies"] for dx in range(c["w"]) for dz in range(c["h"])]
        names = {(x, r["lz"]) for r in b["rows"] for x in range(r["lx"], r["lx"] + r.get("lw", sum(c["w"] + 1 for c in r["copies"])) - 1)}             # the cells under a thing where its name stands
        over += len(cells) != len(set(cells)) or bool(names & set(cells)) or any(not (0 <= x < R.BOARD[0] and 0 <= z < R.BOARD[1]) for x, z in cells + sorted(names))
    placed = sum(len(r["copies"]) for b in bs for r in b["rows"])
    check("each thing stands on a board, inside it, on cells of its own", over == 0 and placed == sum(len(r["copies"]) for r in rows) and {r["name"] for b in bs for r in b["rows"]} == {r["name"] for r in rows},
          "%d boards with a clash, %d copies placed" % (over, placed))
    check("the cell to spawn at: a 2 x 1 bench at x 5 turned south stands on 5 and 6", (R.centre(5, 5, [2, 1], 2), R.centre(5, 5, [2, 1], 0), R.centre(5, 5, [3, 1], 1)) == ((6, 5), (5, 5), (5, 6)))


def t_the_review_save_stands_at_noon():
    sys.path.insert(0, str(V.HERE.parents[1] / "Repaint"))
    import repaint_live as R
    day = [max(0, 1 - abs(h - 12) / 7) ** .3 for h in range(24)]
    plateau = [1.0 if 8 <= h <= 16 else .2 for h in range(24)]
    turned = plateau[14:] + plateau[:14]           # the readings start in the afternoon
    got = [R.middle_of_day(v) for v in (day, plateau, turned, [0.0] * 24, [1.0] * 24)]
    check("noon is the middle of the bright hours, wherever the readings start; a day with no light has none", got == [12, 12, 22, None, 0], str(got))


def main() -> int:
    import shutil
    try:
        t_a_family_never_splits()
        t_small_signs_come_twelve_to_a_sheet()
        t_a_painting_comes_back_in_its_own_place()
        t_a_missing_painting_is_none()
        t_the_mask_covers_the_old_line()
        t_only_the_refused_thing_is_drawn_again()
        t_rounds_end()
        t_a_no_of_the_image_service_stands()
        t_no_verdict_is_no_pass()
        t_what_is_kept_is_never_ordered()
        t_an_unknown_name_is_said()
        t_the_mod_leaves_out_what_may_not_ship()
        t_a_stored_picture_fits_the_game()
        t_a_painting_out_of_its_place_is_put_right()
        t_an_expansion_that_is_absent_costs_nothing()
        t_a_picture_counts_once()
        t_an_old_export_proves_nothing()
        t_no_board_holds_two_things_in_one_place()
        t_the_review_save_stands_at_noon()
    finally:
        shutil.rmtree(ROOM, ignore_errors=True)
    print("%d check(s) failed" % len(FAILS) if FAILS else "all green")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
