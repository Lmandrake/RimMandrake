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
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace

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


def t_a_hold_stops_an_order_and_a_second_round():
    import control
    import vanilla_hold as H
    set_up(family("lamp"), family("chest"))
    waiting = lambda: sorted(p.stem for p in (ROOM / "queue/pending").glob("*.json"))
    control.switch(H.SCOPE, True, "a test", extra={"standing": {"rule": "until the talk"}})
    try:
        V.order(0, [], 50)
        said = ""
    except SystemExit as e:
        said = str(e)
    check("the order is refused with the reason and the command that lifts it", "a test" in said and H.LIFT in said and not waiting() and not V.book()["sheets"], said)
    control.switch(H.SCOPE, False, "a test")
    V.order(0, [], 50)
    painted()
    control.switch(H.SCOPE, True, "a test", extra={"standing": {"rule": "until the talk"}})
    no = says(lambda n, told: "REDO" if "chest" in told[int(n[1:]) - 1] else "PASS")
    r = V.judge(1, True, no)
    chest = next(t for k, t in V.book()["things"].items() if "chest" in k)
    check("what is drawn is judged, the refused thing waits and keeps its verdict", (r["passed"], r["ordered_again"], waiting(), chest["verdict"], chest["rounds"]) == (1, 0, [], "REDO", 1) and "a test" in str(r.get("held")), "%s %s" % (r, chest))
    control.switch(H.SCOPE, False, "a test")
    r = V.judge(1, True, no)
    check("after the lift the next call draws it again", (r["ordered_again"], len(waiting())) == (1, 1) and "held" not in r, str(r))


def t_a_hold_stops_an_order_of_the_games_garments():
    """Utils/clothes/orders.py, up to its first look at the game; nothing is filed."""
    import subprocess
    import control
    import vanilla_hold as H
    program = "import sys; sys.path.insert(0, %r); import orders; orders.garments = lambda: sys.exit('it went on'); orders.file(sys.argv[1:], 'v0', 50)" % str(HERE.parent / "clothes")
    ask = lambda *slugs: subprocess.run([sys.executable, "-c", program, *slugs], capture_output=True, text=True, timeout=600).stderr
    control.switch(H.SCOPE, True, "a test", extra={"standing": {"rule": "until the talk"}})
    held = ask("cowboyhat", "marine@Fat")
    import own_looks
    own_slug = next(iter(own_looks.OWN))
    own = ask(own_slug)
    mixed = ask(own_slug, "cowboyhat")
    control.switch(H.SCOPE, False, "a test")
    check("a garment of the game is refused, one of ours goes on", "NOT ORDERED" in held and H.LIFT in held and "it went on" in own, held[-300:] + own[-300:])
    check("a mixed order carrying a garment of the game is refused too", "NOT ORDERED" in mixed and H.LIFT in mixed, mixed[-300:])
    check("after the lift the game's garment goes on", "it went on" in ask("cowboyhat"))


def t_what_is_kept_is_never_ordered():
    fams = set_up(family("ours", ours=True), family("gate", cls="Building_Door"), family("wall", link="Basic"), family("coat", apparel=True), family("muffalo", cat="Pawn"), family("stool"))
    check("only the stool is painted", [f["names"][0] for f in fams] == ["Stool"], str([f["names"] for f in fams]))

    # a living beast has no ThingDef picture: it would come in by its PawnKindDef, at the census
    def kind(name, path):
        return ("Core", ET.fromstring("<PawnKindDef><defName>%s</defName><race>%s</race><lifeStages><li><bodyGraphicData><texPath>%s</texPath></bodyGraphicData></li></lifeStages></PawnKindDef>" % (name, name, path)))
    kinds = {"Muffalo": "Things/Pawn/Animal/Muffalo/Muffalo", "Toughspike": "Things/Pawn/Fleshbeast/Toughspike/Toughspike"}     # the second is no beast and is painted
    defs = [kind(n, p) for n, p in kinds.items()] + [("Core", ET.fromstring("<ThingDef><defName>%s</defName></ThingDef>" % n)) for n in kinds]
    got: dict = {}
    V.more(got, SimpleNamespace(load_defs=lambda _tags: defs), {p.lower() + "_south": "x.png" for p in kinds.values()}, set(), lambda e, t: (e.findtext(t) or "").strip())
    check("the census takes no living beast", [f["names"][0] for f in got.values()] == ["Toughspike"], str(list(got)))


def t_a_part_filed_is_in_the_book():
    import builder_wishes
    was = V.lay, V.words, builder_wishes.file_rows, V.WORK
    fam = lambda i: dict(id=i, names=[i], cat="Building", draw=[1, 1])
    try:
        V.WORK = ROOM / "part"
        V.lay, V.words = (lambda sheet, guide: [1]), (lambda sheet, fixes: "x")
        builder_wishes.file_rows = lambda root, rows, dry: (1, 1, "1 job(s) filed\n  /x/pending/%s.json\nERROR skipped row: row '%s' is not wanted" % (rows[0]["id"], rows[1]["id"]))
        try:
            V.file_sheets([[(fam("goes"), 0)], [(fam("stays"), 0)]], dict(sheets={}, things={}), {}, 5)
            said = ""
        except RuntimeError as e:
            said = str(e)
        b = V.book()
    finally:
        V.lay, V.words, builder_wishes.file_rows, V.WORK = was
    check("the sheet that was filed is in the book, so its paintings come home and nobody orders it twice", list(b["things"]) == ["goes"] and b["things"]["goes"]["rounds"] == 1 and len(b["sheets"]) == 1, str(b))
    check("the sheet that was refused is said", "is not wanted" in said, said)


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
    left = next(iter(M.LEAVE_OUT))
    left_fam = dict(path=left, pics=[dict(key="%s_%d" % (left, i), file="/x/ludeon.rimworld.core/textures/%s_%d.png" % (left, i), mask=None) for i in range(2)])
    why_left = M.why_out(left_fam, have | {"%s_%d.png" % (left, i) for i in range(2)}, set(), set())
    check("a thing that LEAVE_OUT names stays out with its reason", why_left == M.LEAVE_OUT[left], str(why_left))


def t_a_creature_goes_in_when_every_look_of_it_is_painted():
    import repaint_mod as M
    room = ROOM / "ludeon.rimworld.anomaly" / "textures" / "Things" / "Pawn" / "Beast"
    room.mkdir(parents=True, exist_ok=True)
    for look in "AB":
        for side in ("south", "east"):
            Image.new("RGBA", (4, 4)).save(room / ("Beast_%s_%s.png" % (look, side)))
    Image.new("RGBA", (4, 4)).save(room / "Beast_Armour_south.png")
    fam = dict(path="things/pawn/beast/beast_a", pics=[dict(key="things/pawn/beast/beast_a_" + s, file=str(room / ("Beast_A_%s.png" % s)), mask=None) for s in ("south", "east")])
    one = {"things/pawn/beast/beast_a_south.png", "things/pawn/beast/beast_a_east.png"}
    both = one | {"things/pawn/beast/beast_b_south.png", "things/pawn/beast/beast_b_east.png"}
    why = M.why_out(fam, one, set(), set())
    check("a pack would be half painted and half the game's: the beast stays out, and the reason names the looks", "beast_b_south" in str(why) and "armour" not in str(why), str(why))
    check("it goes in by itself when the last look has passed", M.why_out(fam, both, set(), set()) is None, str(M.why_out(fam, both, set(), set())))


def t_a_picture_has_the_spelling_that_the_game_asks_for():
    import repaint_mod as M
    asked = M.asked(["<HairDef><texPath>Things/Pawn/Hairs/FancyBun</texPath></HairDef><graphicData><texPath>Things/A/Stool</texPath></graphicData>"])
    got = [M.spelled(r, asked) for r in ("Things/Pawn/Hairs/Fancybun_east.png", "Things/A/stool.png", "Things/A/Stool_north.png", "Things/A/Bench_east.png")]
    check("a mod's picture is found by its exact letters, the game's own by any", got == ["Things/Pawn/Hairs/FancyBun_east.png", "Things/A/Stool.png", "Things/A/Stool_north.png", "Things/A/Bench_east.png"], str(got))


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
    im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    draw.rectangle((40, 40, 215, 215), fill=(120, 80, 40, 255))             # a brown frame
    draw.rectangle((70, 70, 185, 185), fill=(150, 200, 255, 80))           # a light blue pane in it, seen through
    im.save(src)
    M.store(str(src), str(dst), (256, 256), False, False)
    a = np.asarray(Image.open(dst).convert("RGBA")).astype(int)
    pane = a[75:181, 75:181]                  # one side of the pane lies near the frame, its middle far from it
    check("a half-clear area beside a solid body keeps its own colour and clearness", abs(pane - (150, 200, 255, 80)).max() <= 6, "%s %s" % (a[128, 75], a[128, 128]))


def t_a_glow_keeps_its_place():
    import numpy as np
    import repaint_mod as M
    theirs, solid, dst = ROOM / "obelisk_m.png", ROOM / "passed_m.png", ROOM / "stored_m.png"
    im = Image.new("RGBA", (128, 128), (255, 255, 255, 0))
    ImageDraw.Draw(im).rectangle((40, 40, 79, 79), fill=(255, 255, 255, 255))      # a glowing vein; round it the thing keeps its own colour
    im.save(theirs)
    im.convert("RGB").save(solid)
    pic, have = dict(mask="/x/ludeon.rimworld.core/textures/Things/A/Obelisk_m.png", file=""), {"things/a/obelisk_m.png": solid}
    was, M.their_mask = M.their_mask, lambda p: str(theirs)
    try:
        for shader, name, want in (("CutoutComplexBlend", "the glow of the game stands where the game has it, and the rest is clear", [255, 0]),
                                   ("CutoutComplex", "a mask of another shader is solid", [255, 255])):
            src, mask = M.mask_from(dict(shader=shader), pic, have)
            M.store(src, str(dst), (256, 256), False, mask)
            a = np.asarray(Image.open(dst).convert("RGBA"))[..., 3]
            check(name, [int(a[120, 120]), int(a[20, 20])] == want, str([int(a[120, 120]), int(a[20, 20])]))
    finally:
        M.their_mask = was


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
    im = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    draw.rectangle((92, 0, 417, 255), fill=(200, 60, 60, 255))
    draw.rectangle((92, 256, 417, 511), fill=(60, 60, 200, 255))
    im.save(src)
    M.store(str(src), str(dst), (256, 256), False, False, (.4, 0, .6, .25), .5)
    rgba = np.asarray(Image.open(dst).convert("RGBA"))
    solid = rgba[..., 3] > 110
    check("the top half alone goes into a small box",
          solid[:64, 102:154].mean() > .95 and solid.sum() <= 66 * 54 and (rgba[solid][:, 0] > 180).all() and (rgba[solid][:, 2] < 80).all(),
          "%d %s" % (solid.sum(), (rgba[solid][:, 0].min(), rgba[solid][:, 2].max()) if solid.any() else None))
    im = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    ImageDraw.Draw(im).rectangle((200, 40, 203, 470), fill=(120, 100, 80, 255))        # the string of a bow: 4 points wide, less than one on the screen
    ImageDraw.Draw(im).rectangle((300, 40, 303, 470), fill=(90, 50, 30, 255))
    im.save(src)
    M.store(str(src), str(dst), (256, 256), False, False, thick=((.33, .09, .43, .92), .014))
    solid = np.asarray(Image.open(dst).convert("RGBA"))[..., 3] > 110
    check("the line that THICKER names is thick enough to be seen in play, and no other line grows", solid[128, 90:120].sum() >= 8 and solid[128, 140:].sum() <= 3, "%d %d" % (solid[128, 90:120].sum(), solid[128, 140:].sum()))
    M.store(M.ALL_RED, str(dst), (256, 256), False, True)
    check("a whole tint mask is red at every point", Image.open(dst).convert("RGB").getcolors() == [(256 * 256, (255, 0, 0))])
    there = {re.sub(r"^.*?/Textures/", "", str(p))[:-4].lower() for p in M.MOD.rglob("Textures/**/*.png")}
    if there:             # a slim clone holds no picture: then only the rule above is tested
        named = {*M.PUT_RIGHT, *M.ALSO, *M.THICKER, *(re.sub(r"_north$", "", k) + end for k, v in M.ALSO.items() for end, _box, _top in v)}
        named |= M.TINTED | {k + "m" for k in M.TINTED}
        check("each picture that PUT_RIGHT, TINTED, THICKER or ALSO names is in the mod, and the south sides and the tint masks too", named <= there, str(named - there))
        lost = {k for k in M.COLOUR if not any(t == k or t.startswith(k + "/") or t.startswith(k + "_") or t.startswith(k) for t in there)}
        check("each thing that COLOUR names is in the mod, and nothing that LEAVE_OUT names", not lost and not [t for t in there for k in M.LEAVE_OUT if t == k or t.startswith(k + "/")], str(lost))


def t_the_black_line_of_the_game_goes_with_its_picture():
    import repaint_mod as M
    game = ROOM / "ludeon.rimworld.anomaly/textures/Things/Building"
    for n in ("Mass/Large/MassA.png", "Mass/Outline_Large/MassA_Outline.png", "Mass/Large/MassB.png"):
        (game / n).parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGBA", (128, 128), (0, 0, 0, 255)).save(game / n)
    got = [M.line_of(str(game / ("Mass/Large/Mass%s.png" % x))) for x in "AB"]
    check("the picture that the game draws under a thing as its black line is found; a thing without one has none", got == [str(game / "Mass/Outline_Large/MassA_Outline.png"), None], str(got))
    M.store(M.ALL_CLEAR, str(ROOM / "line_out.png"), (128, 128), False, False)
    check("in its place stands a clear picture", Image.open(ROOM / "line_out.png").convert("RGBA").getchannel("A").getextrema() == (0, 0))
    there = {re.sub(r"^.*?/Textures/", "", str(p))[:-4].lower() for p in M.MOD.rglob("Textures/**/*.png")}
    if there:
        lines = {k for k in there if k.endswith("_outline")}
        check("each void metal mass of the mod has its clear line", len([k for k in lines if "voidmetalmass" in k]) == len([k for k in there if "voidmetalmass" in k and k not in lines]) > 0, str(sorted(lines)))


def t_a_picture_that_looks_the_same_is_not_written_again():
    import numpy as np
    import repaint_mod as M
    rng, a, b = np.random.default_rng(5), ROOM / "stands.png", ROOM / "new.png"
    base = np.concatenate([rng.integers(90, 160, (256, 256, 3)), np.full((256, 256, 1), 255)], -1).astype(np.uint8)
    base[:, :60, 3] = 0
    Image.fromarray(base).save(a)
    noise, spot, rim = base.copy(), base.copy(), base.copy()
    noise[..., :3] += rng.integers(0, 3, (256, 256, 3)).astype(np.uint8)         # what another run of the packing changes
    noise[:, :60, :3] = 7                                                        # nobody sees the colour of a clear point
    spot[100:116, 100:116, :3] = 220
    rim[:, 60:68, 3] = 0
    got = []
    for x in (noise, spot, rim):
        Image.fromarray(x).save(b)
        got.append(M.looks_same(a, b))
    Image.new("RGBA", (128, 128)).save(b)
    check("the noise of the packing is no change; a spot, an edge that moved and another size are", [*got, M.looks_same(a, b), M.looks_same(ROOM / "none.png", b)] == [True, False, False, False, False], str(got))

    # put_in() itself, on a mod with two pictures that stand; the art ledger is stood in for
    mod = ROOM / "put"
    made = {mod / "Textures/Things/Same.png": ROOM / "made_noise.png", mod / "Textures/Things/Spot.png": ROOM / "made_spot.png"}
    Image.fromarray(noise).save(ROOM / "made_noise.png")
    Image.fromarray(spot).save(ROOM / "made_spot.png")
    for dst in made:
        dst.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(base).save(dst)
    stood = a.read_bytes()
    ledger = SimpleNamespace(install_bytes=lambda dst, data, **_: {"status": "installed", "bytes": Path(dst).write_bytes(data)},
                             retire=lambda p, **_: {"status": "retired", "gone": p.unlink()})
    was = sys.modules.get("artledger")
    sys.modules["artledger"] = ledger
    try:
        M.put_in(mod, made)
    finally:
        sys.modules.pop("artledger") if was is None else sys.modules.update(artledger=was)
    same, changed = made
    check("the build leaves the picture that stands when nobody can tell the new one from it", same.read_bytes() == stood)
    check("the build writes a picture that looks different", changed.read_bytes() == made[changed].read_bytes())


def t_a_material_keeps_its_colour():
    import numpy as np
    import repaint_mod as M
    rng = np.random.default_rng(3)
    grain = rng.integers(-25, 25, (256, 256, 1))
    ours = np.concatenate([np.clip(np.array([150, 120, 90]) + grain, 0, 255), np.full((256, 256, 1), 255)], -1).astype(np.uint8)       # dark, brown and with a grain
    ours[:, :20, 3] = 0
    game = np.full((64, 64, 4), 255, np.uint8)
    game[..., :3], game[:4], game[-4:] = 210, (0, 0, 0, 255), (0, 0, 0, 255)                # pale and flat, with a black line that is no material
    half = np.zeros((64, 64, 3), np.uint8)
    half[:, 32:, 0] = 255                                                                   # the material is on the right half alone
    src, dst, own, mask, big = (ROOM / n for n in ("tinted.png", "tinted_out.png", "own.png", "half.png", "half_big.png"))
    Image.fromarray(ours).save(src), Image.fromarray(game).save(own), Image.fromarray(half).save(mask), Image.fromarray(half).resize((256, 256), Image.NEAREST).save(big)
    like = M.own_colour(str(own), None)
    check("the colour of the game's picture is read without its black line", like is not None and np.allclose(like, 210, atol=1), str(like))
    M.store(str(src), str(dst), (256, 256), False, False, like=like)
    a = np.asarray(Image.open(dst).convert("RGBA")).astype(float)
    body = a[..., 3] > 250
    got = a[body][:, :3].mean(0)
    check("a brown and dark painting of a material becomes as pale and as plain as the game's", abs(got - 210 * M.NEAR).max() <= 6, str(got))
    was = ours[..., :3][body].astype(float).mean(1)
    check("the grain of the painting stays", np.corrcoef(was, a[body][:, :3].mean(1))[0, 1] > .9 and a[body][:, :3].mean(1).std() > .4 * was.std(), str(a[body][:, :3].mean(1).std()))
    M.store(str(src), str(dst), (256, 256), False, False, like=M.own_colour(str(own), str(mask)), where=str(big))
    a = np.asarray(Image.open(dst).convert("RGBA")).astype(float)
    check("what the mask leaves out keeps the painter's colour", abs(a[20:-20, 40:110, :3].mean((0, 1)) - (150, 120, 90)).max() <= 6 and abs(a[20:-20, 150:, :3].mean((0, 1)) - 210 * M.NEAR).max() <= 8,
          "%s %s" % (a[20:-20, 40:110, :3].mean((0, 1)), a[20:-20, 150:, :3].mean((0, 1))))
    check("a picture that is a black line alone gives no colour", M.own_colour(str(ROOM / "line.png"), None) is None if Image.new("RGBA", (64, 64), (0, 0, 0, 255)).save(ROOM / "line.png") is None else False)
    fam = lambda path, **m: family(path, ("",), **m)
    says_ = [M.takes_colour(fam("bed", stuff=True)), M.takes_colour(fam("cloth", colours=[[91, 75, 65]])), M.takes_colour({**fam("x"), "path": "things/building/misc/ideogram/iconmorbid/iconmorbida"}),
             M.takes_colour(fam("oven")), M.takes_colour({**fam("x"), "path": "things/item/fish/flounder"}), M.takes_colour(fam("lancer", cat="Machine"))]
    check("what takes a colour is known: a material, a colour of the def, an ideogram; an oven keeps the painter's colour; a fish of COLOUR and a mechanoid take the game's", says_ == [True, True, True, False, True, True], str(says_))


def built_mod_check():
    """build() itself, on one Core thing with a mask, one Biotech thing, one Anomaly thing with a black line and two things of a material (one of them with a mask);
    the art ledger is stood in for."""
    import numpy as np
    import repaint_mod as M

    def thing(pack, name, side, mask=False):
        rel = "Things/B/%s_%s" % (name, side)
        path = "../ludeon.rimworld.%s/textures/%s" % (pack, rel)      # beside ROOM/Textures, as the census names the game's own
        f = family("b/" + name.lower(), ("_" + side,))
        f["pics"] = [dict(key=rel.lower(), file=os.path.normpath(picture(path, (20, 30, 107, 99))),
                           mask=os.path.normpath(picture(path + "m", (20, 30, 107, 99), (255, 0, 0))) if mask else None)]
        return f
    mass = family("c/mass", ("_south",))
    of_game = "../ludeon.rimworld.anomaly/textures/Things/C/Mass/"
    mass["pics"] = [dict(key="things/c/mass/large/massc", file=os.path.normpath(picture(of_game + "Large/MassC", (20, 30, 107, 99))), mask=None)]
    picture(of_game + "Outline_Large/MassC_Outline", (20, 30, 107, 99), (0, 0, 0))
    of_stuff = {**thing("core", "Workbench", "south"), "stuff": True}
    half_stuff = {**thing("core", "Bed", "south", mask=True), "stuff": True, "shader": "CutoutComplex"}
    set_up(thing("core", "Stool", "south", mask=True), thing("biotech", "Crib", "north"), mass, of_stuff, half_stuff)
    for rel, size in (("B/Stool_south", 640), ("B/Stool_southm", 512), ("B/Crib_north", 640), ("C/Mass/Large/MassC", 640), ("B/Workbench_south", 640), ("B/Bed_south", 640)):
        p = V.WORK / "passed/Things" / (rel + ".png")
        p.parent.mkdir(parents=True, exist_ok=True)
        im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(im).rectangle((size // 4, size // 4, size * 3 // 4, size * 3 // 4), fill=(200, 150, 90, 255))
        im.save(p)
    half = Image.new("RGB", (640, 640), (0, 0, 0))
    ImageDraw.Draw(half).rectangle((320, 0, 639, 639), fill=(255, 0, 0))          # the material of the bed is its right half alone
    half.save(V.WORK / "passed/Things/B/Bed_southm.png")
    mod, got, seen, points = ROOM / "built", {}, {}, {}

    def put_in(mod_, made):          # read while the made pictures still stand
        for dst, src in made.items():
            with Image.open(src) as im:
                got[str(dst.relative_to(mod_))] = (im.size, im.convert("RGBA").getchannel("A").point(lambda v: 255 * (v > 110)).getbbox())
                seen[str(dst.relative_to(mod_))] = im.convert("RGBA").getchannel("A").getextrema()
                points[str(dst.relative_to(mod_))] = np.asarray(im.convert("RGBA")).astype(float)
        return {}
    (ROOM / "none_dropped.txt").write_text("")
    was = M.ours, M.put_in, M.DROPPED, M.PUT_RIGHT, M.ALSO, M.TINTED, M.asked_by_the_game
    M.ours, M.put_in, M.DROPPED = set, put_in, ROOM / "none_dropped.txt"
    # the defs of the game, stood in for: one def spells its picture with other letters than the file has
    M.asked_by_the_game = lambda: M.asked(["<graphicData><texPath>Things/B/WorkBench</texPath></graphicData>"])
    M.PUT_RIGHT = {"things/b/stool_south": (0, 0, .5, 1)}
    M.ALSO = {"things/b/crib_north": [("_south", None, 1)]}
    M.TINTED = {"things/b/crib_north"}
    try:
        M.build(mod, ROOM / "left_out.txt")
    finally:
        M.ours, M.put_in, M.DROPPED, M.PUT_RIGHT, M.ALSO, M.TINTED, M.asked_by_the_game = was
    check("the build puts a picture of the game into Textures and one of an expansion into that expansion's folder",
          set(got) == {"Textures/Things/B/Stool_south.png", "Textures/Things/B/Stool_southm.png", "Biotech/Textures/Things/B/Crib_north.png", "Biotech/Textures/Things/B/Crib_south.png",
                       "Anomaly/Textures/Things/C/Mass/Large/MassC.png", "Anomaly/Textures/Things/C/Mass/Outline_Large/MassC_Outline.png",
                       "Biotech/Textures/Things/B/Crib_northm.png", "Textures/Things/B/WorkBench_south.png", "Textures/Things/B/Bed_south.png", "Textures/Things/B/Bed_southm.png"}, str(sorted(got)))
    check("the build writes each picture with the letters of the def", "Textures/Things/B/WorkBench_south.png" in got, str(sorted(got)))
    none = np.zeros((8, 8, 4))

    def mean(rel, x0, x1):          # the mean colour of a band of the painted square, x0 to x1 as parts of the canvas
        a = points.get("Textures/Things/B/" + rel, none)
        h, w = a.shape[:2]
        return a[int(h * .35):int(h * .65), int(w * x0):int(w * x1), :3].mean((0, 1))
    pale, brown = 180 * M.NEAR, (200, 150, 90)          # 180: the grey of the game's picture
    bench = mean("WorkBench_south.png", .3, .7)
    check("the build gives a thing of a material the colour of the game's picture", abs(bench - pale).max() <= 6, str(bench))
    left, right = mean("Bed_south.png", .3, .45), mean("Bed_south.png", .55, .7)
    check("the build colours a masked material where its mask says and nowhere else", abs(left - brown).max() <= 6 and abs(right - pale).max() <= 6, "%s %s" % (left, right))
    tint, its = points.get("Biotech/Textures/Things/B/Crib_northm.png", none), points.get("Biotech/Textures/Things/B/Crib_north.png")
    check("the build writes the tint mask that TINTED names, red at every point and of the size of its picture",
          its is not None and tint.shape == its.shape and bool((tint[..., :3] == (255, 0, 0)).all()), "%s %s" % (tint.shape, None if its is None else its.shape))
    line = seen.get("Anomaly/Textures/Things/C/Mass/Outline_Large/MassC_Outline.png")
    check("the build puts a clear picture in the place of the black line of the game", line == (0, 0), str(line))
    size, box = got.get("Textures/Things/B/Stool_south.png", ((0, 0), None))
    check("the built mask has the size of its picture", got.get("Textures/Things/B/Stool_southm.png", (None,))[0] == size, str(got))
    check("the build puts a picture that PUT_RIGHT names into its box", box is not None and box[0] == 0 and abs(box[2] - size[0] // 2) <= 1, "%s %s" % (size, box))


def t_an_expansion_that_is_absent_costs_nothing():
    import shutil
    import repaint_mod as M
    built_mod_check()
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



def t_a_wait_of_the_caller_never_reaches_the_bridge():
    """repaint_live.py gives its long calls `_timeout`. The bridge refuses a parameter that a tool does not declare
    (UnknownParameterError), so with it in the call no map was ever made (2027-01-01, Steve2)."""
    import io
    sys.path.insert(0, str(V.HERE.parents[1] / "SouthDrawsFront"))
    import stage_draw_order_live as S
    g = S.Game("Steve2")
    class P:                                        # a bridge client that answers each call
        stdin, stdout = io.StringIO(), iter(['\x01{"success": true}\n'])
        poll = staticmethod(lambda: None)
    g.p = P
    said = g.call("rimworld/start_debug_game_ready", _timeout=280, pauseIfNeeded=True)
    sent = json.loads(P.stdin.getvalue())["args"]
    check("the wait of the caller is not sent to the bridge", said == {"success": True} and sent == {"pauseIfNeeded": True}, str(sent))

def t_a_picture_counts_once():
    sys.path.insert(0, str(V.HERE.parents[1] / "Repaint"))
    import repaint_live as R
    want = {"MealSimple": 9, "Steel": 3, "Urn": 2}
    check("a folder of which each picture is drawn once has no fault", R.count_faults("MealSimple=9/18 Steel=3/6 Urn=2/4", want) == [])
    bad = " | ".join(R.count_faults("MealSimple=18/18 Steel=3/6", want))
    check("a folder drawn twice and a thing with no count are faults", "MealSimple: the folder has 9 pictures, the game draws 18" in bad and "Urn" in bad and "Steel" not in bad, bad)


def t_what_the_game_held_before_the_mods_is_ours():
    sys.path.insert(0, str(V.HERE.parents[1] / "Repaint"))
    import repaint_live as R
    check("all is renewed", R.held_faults("renewed fields=120 materials=2 left=0 ") == [])
    bad = R.held_faults("renewed fields=119 materials=1 left=2 TexCommand.Draft Cutout_WindTurbineBlades")
    check("who still holds the game's own picture is named", bad == ["still the game's own picture: TexCommand.Draft", "still the game's own picture: Cutout_WindTurbineBlades"], str(bad))
    check("a start that renewed nothing, and no answer, are faults", len(R.held_faults("renewed fields=0 materials=0 left=0 ")) == 1 and len(R.held_faults("")) == 1)
    held_pictures_run()
    held_pictures_are_asked(R)


def held_pictures_run() -> None:
    """The mod's own HeldPictures.cs, compiled against stub types (selftest_held_pictures/) and run."""
    import shutil
    import subprocess
    name = "HeldPictures.cs, compiled and run against stub types"
    dotnet = shutil.which("dotnet") or os.path.expanduser("~/.dotnet/dotnet")
    if not os.path.isfile(dotnet):
        check(name, False, "NOT RUN: no dotnet on this machine")
        return
    work, out = ROOM / "held", ROOM / "held/out"
    shutil.copytree(HERE / "selftest_held_pictures", work, ignore=shutil.ignore_patterns("bin", "obj"))
    # WSL has no ICU package, and its runtime can be newer than the net8.0 of the project
    env = dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1", DOTNET_ROLL_FORWARD="Major")
    b = subprocess.run([dotnet, "build", str(work / "HeldPictures.SelfTest.csproj"), "-o", str(out), "--nologo", "-v", "quiet", "-nodeReuse:false", "--disable-build-servers",
                        "-p:HeldPicturesCs=" + str(HERE.parents[1] / "Repaint/Source/HeldPictures.cs")], capture_output=True, text=True, env=env)
    if b.returncode:
        check(name, False, "it does not compile\n" + b.stdout + b.stderr)
        return
    r = subprocess.run([dotnet, str(out / "HeldPictures.SelfTest.dll")], capture_output=True, text=True, env=env)
    print(r.stdout + r.stderr, end="")
    check(name, r.returncode == 0 and "all passed" in r.stdout, "exit %d" % r.returncode)


def held_pictures_are_asked(R) -> None:
    """prove() itself, on a game that takes each of our pictures and counts each folder right: only the held pictures decide."""
    import shutil
    mod, out = ROOM / "asked", ROOM / "asked_proof"
    mine, theirs = mod / "Textures/Things/A/Urn.png", ROOM / "ludeon.rimworld.core/textures/Things/A/Urn.png"
    for p, colour in ((mine, (200, 150, 90, 255)), (theirs, (0, 0, 0, 255))):
        p.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGBA", (64, 64), colour).save(p)
    out.mkdir()

    class Game:
        def __init__(self, held):
            self.held = held

        def call(self, tool, **a):
            if tool == "jawa/texture_export":
                shutil.copy(mine, out / "taken" / a["path"].replace("\\", "/").rsplit("/", 1)[-1])
                return {"success": True}
            if tool == "jawa/static_call":
                return {"result": self.held if a["type"].endswith("HeldPictures") and a["method"] == "Report" else "Urn=2/4"}
            return {}
    was = R.HERE, R.folders, R.win, V.read_census
    R.HERE, R.folders, R.win = mod, lambda: {"Urn": 2}, str
    V.read_census = lambda: [dict(cat="Item", pics=[dict(file=str(theirs))])]
    try:
        got = []
        for held in ("renewed fields=1 materials=0 left=1 TexCommand.Draft", "renewed fields=1 materials=0 left=0 "):
            code = R.prove(Game(held), out)
            got.append((code, (out / "taken.txt").read_text()))
    finally:
        R.HERE, R.folders, R.win, V.read_census = was
    check("the proof fails and names a button that still holds the game's own picture", got[0][0] == 1 and "still the game's own picture: TexCommand.Draft" in got[0][1], "%d %s" % (got[0][0], got[0][1][:300]))
    check("the proof passes when nothing holds an old picture", got[1][0] == 0, "%d %s" % (got[1][0], got[1][1][:300]))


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


class Map:
    """A running game that keeps what it was asked, in order."""

    def __init__(self):
        self.asked, self.ticks = [], 1000

    def call(self, tool, **a):
        self.asked.append((tool, a))
        if tool == "jawa/time_set_ticks":
            self.ticks = a["ticks"]
        glow = 1.0 if ((self.ticks - 1000) // 2500) % 24 in (9, 10, 11) else .1
        return {"success": True, "ticksGame": self.ticks, "maps": [{"glowNow": glow}], "result": "3",
                "ops": [dict(ok=True, id=o.split("|")[0][3:], thingId="T" + o.split("|")[0][3:]) for o in a.get("ops", "").split("\n") if o.startswith("id=")]}


def t_both_looks_have_one_ground_and_one_light():
    sys.path.insert(0, str(V.HERE.parents[1] / "Repaint"))
    import repaint_live as R
    was, R.time.sleep = R.time.sleep, lambda _s: None
    g = Map()
    try:
        R.new_map(g, "2,2,99,99", lambda _s: None)
    finally:
        R.time.sleep = was
    tools = [a.get("method") or t for t, a in g.asked]
    check("a steam geyser, which no clearing takes away, is off the map before a board is built", "DespawnUndestroyables" in tools and tools.index("DespawnUndestroyables") > tools.index("jawa/clear_area"), str(tools))
    check("the boards stand at noon before their pictures are taken", (g.ticks - 1000) // 2500 == 10, str(g.ticks))
    risky = [n for n in ("Hive", "BroadshieldProjector", "BurningPowerCell") if not R.RISKY.search(n)]
    check("what burns or ends by itself is not in the review save", not risky, str(risky))


def t_each_age_of_a_pawn_has_its_own_look():
    sys.path.insert(0, str(V.HERE.parents[1] / "Repaint"))
    import repaint_live as R
    looks, ages = ["A/New", "A/Old"], [0.0, 100.0]
    got = [R.age_of_look("a/new", looks, ages), R.age_of_look("a/old", looks, ages), R.age_of_look("a/young", ["A/Baby", "A/Young", "A/Big"], [0.0, .02, .05])]
    check("a pawn is as old as the look that is wanted", got[0] < 100 <= got[1] and .02 <= got[2] < .05, str(got))
    rows = [dict(name="Horror", label="horror", group="Entities and insects", age=y, copies=[dict(w=2, h=2, rot=r) for r, _ in R.SIDES]) for y in (.01, .03, .5)]
    was = R.pawns, R.new_map, R.pictures
    R.pawns, R.new_map, R.pictures = lambda: (rows, []), lambda *_: True, lambda *_: None
    g, out = Map(), ROOM / "pawns"
    out.mkdir()
    try:
        R.stage_pawns(g, out)
    finally:
        R.pawns, R.new_map, R.pictures = was
    aged = sorted(a["biologicalYears"] for t, a in g.asked if t == "jawa/set_pawn_age")
    check("one kind of pawn stands once for each of its ages", aged == [.01] * 3 + [.03] * 3 + [.5] * 3, str(aged))


def no_test_is_forgotten():
    forgotten = sorted(n for n in globals() if n.startswith("t_") and n not in main.__code__.co_names)
    check("main() runs every test of this file", not forgotten, ", ".join(forgotten))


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
        t_a_hold_stops_an_order_and_a_second_round()
        t_a_hold_stops_an_order_of_the_games_garments()
        t_what_is_kept_is_never_ordered()
        t_a_part_filed_is_in_the_book()
        t_an_unknown_name_is_said()
        t_the_mod_leaves_out_what_may_not_ship()
        t_a_creature_goes_in_when_every_look_of_it_is_painted()
        t_a_picture_has_the_spelling_that_the_game_asks_for()
        t_a_stored_picture_fits_the_game()
        t_a_glow_keeps_its_place()
        t_a_painting_out_of_its_place_is_put_right()
        t_the_black_line_of_the_game_goes_with_its_picture()
        t_a_picture_that_looks_the_same_is_not_written_again()
        t_a_material_keeps_its_colour()
        t_an_expansion_that_is_absent_costs_nothing()
        t_a_picture_counts_once()
        t_what_the_game_held_before_the_mods_is_ours()
        t_an_old_export_proves_nothing()
        t_no_board_holds_two_things_in_one_place()
        t_the_review_save_stands_at_noon()
        t_both_looks_have_one_ground_and_one_light()
        t_each_age_of_a_pawn_has_its_own_look()
        t_a_wait_of_the_caller_never_reaches_the_bridge()
        no_test_is_forgotten()
    finally:
        shutil.rmtree(ROOM, ignore_errors=True)
    print("%d check(s) failed" % len(FAILS) if FAILS else "all green")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
