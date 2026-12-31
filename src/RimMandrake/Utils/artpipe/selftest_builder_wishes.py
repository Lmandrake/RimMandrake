#!/usr/bin/env python3
"""selftest_builder_wishes.py: the painters stood idle from midnight to 11 AM on 2026-12-28 while 37 builder lists waited.

Page: design/specs/2026-12-28-builder-wishes/boundary.md; each `t_` function is one promise by name. A temporary HanSolo folder and a
temporary art queue; the real fill_queue.py files into it; no model is asked and no live queue is touched.

    python3 src/RimMandrake/Utils/artpipe/selftest_builder_wishes.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

FAILS: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


TANK = {"id": "water_tank", "thing": "the town's water tank", "kind": "building", "cells": 2,
        "draw": "a tall riveted water tank on three legs, with a brass tap low on its front"}
RUN = "Inhabited-20261223T203450Z"
ROOM = None         # the temporary folder of this call of main()


def vanilla_human(folder: Path) -> None:
    """Stand-ins for the vanilla human of the judge's sheet. Guardian has no vanilla picture cache, and no real judge looks here."""
    from PIL import Image
    folder.mkdir()
    for name in ("Naked_Male_south", "ShirtBasic_Male_south", "Male_Average_Normal_south", "Mop_south"):
        Image.new("RGBA", (128, 128), (200, 200, 200, 255)).save(folder / (name + ".png"))
    os.environ["RM_VANILLA_TEX"] = str(folder)      # scale_panel reads it when it is imported: set it before any test runs


def world(tmp: Path, wishes=None, run=RUN):
    """-> (HanSolo folder, queue folder), with one run whose list holds `wishes` (None: it has only its art_wanted.md)."""
    hs, st = tmp / "hansolo", tmp / "artpipe"
    for d in ("pending", "active", "done", "failed", "status", "_artsrc"):
        (st / d).mkdir(parents=True, exist_ok=True)
    out = hs / "runs" / run / "outbox"
    out.mkdir(parents=True, exist_ok=True)
    (hs / "runs" / run / "inbox").mkdir(exist_ok=True)
    (out / "art_wanted.md").write_text("# Art wanted\n")
    if wishes is not None:
        (out / "art_wanted.json").write_text(wishes if isinstance(wishes, str) else json.dumps(wishes))
    os.environ["HANSOLO_HOME"], os.environ["ARTPIPE_STATE_DIR"], os.environ["ARTPIPE_STATE"] = str(hs), str(st), str(st)
    return hs, st


def tick(st: Path, owed: int = 0):
    """One real tick of the feeder with its own two lists empty (or `owed` rows filed from them)."""
    import idle_fill as IF

    def build(out_dir):
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "jobs.json").write_text("{}")
        return out_dir / "jobs.json"
    return IF.tick(st, low_water=3, cap=40, max_age_h=20, dry=False, build=build,
                   submit=lambda jobs, cap, dry: {"rc": 0, "filed": owed},
                   people=lambda cap, dry: {"rc": 0, "filed": 0, "owed": 0, "undescribed": 0})


def pending(st: Path) -> list[str]:
    return sorted(p.stem for p in (st / "pending").glob("*.json"))


def finish(st: Path, ids=None, colour=(120, 90, 60, 255)):
    """The painters draw: each pending job becomes a done job with a picture."""
    from PIL import Image
    for p in sorted((st / "pending").glob("*.json")):
        if ids and p.stem not in ids:
            continue
        job = json.loads(p.read_text())
        im = Image.new("RGBA", (job["canvas"]["width"], job["canvas"]["height"]), (0, 0, 0, 0))
        im.paste(colour, (im.width // 4, im.height // 4, im.width * 3 // 4, im.height * 3 // 4))
        (st / "_artsrc" / p.stem).mkdir(exist_ok=True)
        im.save(st / "_artsrc" / p.stem / f"{p.stem}.png")
        p.rename(st / "done" / p.name)


def queue(wishes, run=RUN):
    """-> (HanSolo folder, queue folder) in a new temporary folder that main() removes."""
    return world(Path(tempfile.mkdtemp(dir=ROOM)), wishes, run)


OK = lambda sheet, text: {"verdict": "PASS", "why": "reads as a tank", "fix": "", "judge": "gemini"}  # noqa: E731
NO = lambda sheet, text: {"verdict": "REDO", "why": "it floats", "fix": "the three legs stand on one level", "judge": "gemini"}  # noqa: E731


def t_an_empty_queue_takes_a_builders_wish():
    _, st = queue([TANK])
    r = tick(st)
    check("the tick files the wish", pending(st) == ["wish_inhabited_water_tank"] and r["action"] == "FED" and r["filed"] == 1,
          f"{pending(st)} {r}")
    job = json.loads((st / "pending" / "wish_inhabited_water_tank.json").read_text()) if pending(st) else {}
    check("the job carries the wish's words and its size in cells", TANK["draw"] in job.get("prompt", "")
          and job.get("canvas") == {"width": 256, "height": 256} and job.get("drawsize") == 2, str(job)[:400])


MAULITH = {"id": "maulith_folds", "thing": "the maulith, a squat fleshy plant", "kind": "plant", "cells": 1.9,
           "draw": "a squat, rounded mass of plant flesh with thick folded lobes", "put": "Textures/Things/Plant/Tst_Curtain/Tst_Curtain_a.png"}
CURTAIN = "A crossbeam of stiff branches carrying a dense curtain of ribbon-leaves."


def plant_mod(hs: Path, text: str) -> None:
    """The run's own mod holds the plant that the wish's texture path belongs to."""
    d = hs / "runs" / RUN / "mod" / "Tst" / "Defs"
    d.mkdir(parents=True)
    (d / "Plants.xml").write_text(
        "<Defs><ThingDef><defName>Tst_Curtain</defName><description>%s</description><graphicData><texPath>Things/Plant/Tst_Curtain/"
        "Tst_Curtain_a</texPath><graphicClass>Graphic_Single</graphicClass></graphicData><plant/></ThingDef></Defs>" % text)


def t_a_plant_is_drawn_and_judged_by_its_own_text():
    import builder_wishes as B
    hs, st = queue([MAULITH])
    plant_mod(hs, CURTAIN)
    tick(st)
    job = json.loads((st / "pending" / "wish_inhabited_maulith_folds.json").read_text()) if pending(st) else {}
    check("the order holds the plant's text and calls it a plant", CURTAIN in job.get("prompt", "") and "The subject is a plant" in
          job.get("prompt", ""), str(job)[:500])
    asked = []
    finish(st)
    B.deliver(st, judge=lambda sheet, text: asked.append(text) or OK(sheet, text))
    check("the judge reads the plant's text", asked and CURTAIN in asked[0], str(asked))


def t_a_text_that_was_made_to_fit_the_picture_is_not_the_plant():
    hs, st = queue([MAULITH])
    lump = "A squat, rounded mass with thick folded lobes."
    mound = "A low mound with a smooth crown."
    plant_mod(hs, mound)
    where = "Tst/Defs/Plants.xml Tst_Curtain.description"
    (hs / "runs" / RUN / "outbox" / "text_pass.json").write_text(json.dumps({"changed": [
        {"where": where, "was": CURTAIN, "now": lump},
        {"where": where, "was": lump, "now": mound}]}))
    tick(st)
    job = json.loads((st / "pending" / "wish_inhabited_maulith_folds.json").read_text()) if pending(st) else {}
    check("the order holds the words from before the rewrite", CURTAIN in job.get("prompt", ""), str(job)[:500])


def t_a_plant_that_nobody_can_look_up_is_named_not_drawn():
    _, st = queue([dict(MAULITH, put="a new plant"), TANK, dict(MAULITH, id="new_plant", put="a new plant", **{"def": "none"})])
    r = tick(st)
    check("the plant is named with its repair, the others are filed", pending(st) == ["wish_inhabited_new_plant",
          "wish_inhabited_water_tank"] and any("maulith_folds" in b and "def" in b for b in r["builders"]["broken"]), f"{pending(st)} {r}")


def t_a_wish_is_filed_once():
    _, st = queue([TANK])
    tick(st)
    finish(st)
    r = tick(st)
    check("a drawn wish is not filed again", pending(st) == [] and r["action"] == "NOTHING_OWED", f"{pending(st)} {r}")


def t_no_open_wish_says_so():
    _, st = queue([])
    r = tick(st)
    check("the status says that no wish is open", r["action"] == "NOTHING_OWED" and r.get("builders", {}).get("owed") == 0
          and "no open wish" in r["builders"].get("says", ""), str(r))


def t_a_list_without_its_json_is_named():
    _, st = queue(None)
    r = tick(st)
    check("the run stands by name", r.get("builders", {}).get("without_json") == [RUN], str(r))


def t_the_feeders_own_lists_come_first():
    _, st = queue([TANK])
    r = tick(st, owed=2)
    check("the builders' lists are not read", pending(st) == [] and r["action"] == "FED" and "builders" not in r, f"{pending(st)} {r}")


def t_a_broken_list_stops_no_other():
    hs, st = queue([TANK, {"id": "bell", "thing": "bell"}, dict(TANK, id="bad_kind", kind=[])])
    world(hs.parent, "[{", run="Broken-20261201T000000Z")
    r = tick(st)
    broken = " ".join(r.get("builders", {}).get("broken", []))
    check("the good wish is filed and both faults are named", pending(st) == ["wish_inhabited_water_tank"] and "Broken-2026" in broken
          and "bell" in broken and "draw" in broken and "bad_kind" in broken and "kind []" in broken, f"{pending(st)} {r}")


def t_the_cap_counts_drawings():
    import builder_wishes as B
    _, st = queue([dict(TANK, id=f"w{i}", facings=["south", "east", "north"]) for i in range(5)])
    r = B.feed(st, 7, False)
    check("two wishes of three facings fit in seven", len(pending(st)) == 6 and r["filed"] == 6 and r["owed"] == 9, f"{pending(st)} {r}")


def t_the_first_wish_of_each_run_goes_before_any_second():
    import builder_wishes as B
    hs, st = queue([dict(TANK, id="a1"), dict(TANK, id="a2")], run="Abyss-1")
    world(hs.parent, [dict(TANK, id="b1")], run="Bazaar-1")
    B.feed(st, 2, False)
    check("one of each run", pending(st) == ["wish_abyss_a1", "wish_bazaar_b1"], str(pending(st)))


def t_a_change_keeps_the_picture_it_changes():
    import builder_wishes as B
    from PIL import Image
    hs, st = queue(None)
    pics = hs / "runs" / RUN / "mod"
    pics.mkdir()
    for f, shade in (("south", 90), ("east", 120)):
        Image.new("RGBA", (512, 512), (shade, shade, shade, 255)).save(pics / f"bird_{f}.png")
    Image.new("RGBA", (256, 128), (90, 90, 90, 255)).save(pics / "tree.png")
    world(hs.parent, [{"id": "bird", "thing": "bird", "kind": "animal", "facings": ["south", "east"], "draw": "the breast is bone white",
                       "change_of": "mod/bird_{facing}.png"},
                      {"id": "gone", "thing": "x", "draw": "y", "change_of": "mod/none.png"},
                      {"id": "tree", "thing": "tree", "cells": 6, "draw": "sharper", "change_of": "mod/tree.png"},
                      {"id": "ground", "thing": "ash", "kind": "ground", "draw": "grey ash"}])
    r = B.feed(st, 9, False)
    jobs = {p: json.loads((st / "pending" / f"{p}.json").read_text()) for p in pending(st)}
    tree, ground = (jobs.get("wish_inhabited_" + n, {}) for n in ("tree", "ground"))
    check("the two bird facings, tree and ground are filed", len(jobs) == 4, str(sorted(jobs)) + str(r))
    for f in ("south", "east"):
        bird = jobs.get(f"wish_inhabited_bird_{f}", {})
        ref = Path(bird["reference"]) if bird.get("reference") else None
        check(f"bird {f} uses its own source picture at its own size",
              ref is not None and ref.is_file() and ref.read_bytes() == (pics / f"bird_{f}.png").read_bytes()
              and bird.get("canvas") == {"width": 512, "height": 512}, str(bird))
    check("a small picture of a large thing is drawn as large as its cells need", tree.get("canvas") == {"width": 1024, "height": 512},
          str(tree.get("canvas")))
    check("a change of a missing picture is named as broken", any("gone" in b and "none.png" in b for b in r["broken"]), str(r))
    check("a ground is opaque and tiles", ground.get("background") == "opaque" and "seamless" in ground.get("prompt", ""), str(ground)[:300])


def t_a_wish_for_a_new_outline_says_so_to_the_painter_and_to_the_check():
    """The FlowWorks heaps of 2026-12-31: the order said "keep the silhouette" and "a crowd of about ten", and 78 were refused."""
    import builder_wishes as B
    from PIL import Image
    hs, st = queue(None)
    old = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    old.paste((90, 90, 90, 255), (70, 16, 186, 240))
    (hs / "runs" / RUN / "mod").mkdir()
    old.save(hs / "runs" / RUN / "mod" / "bottle.png")
    heap = {"id": "heap", "thing": "bottles", "draw": "ten of exactly this bottle, heaped", "change_of": "mod/bottle.png", "outline": "new"}
    world(hs.parent, [heap, dict(heap, id="red", draw="it is red", outline=None)])
    B.feed(st, 9, False)
    jobs = {n: json.loads((st / "pending" / f"wish_inhabited_{n}.json").read_text()) for n in ("heap", "red")}
    check("the order of a heap does not ask for the old silhouette, and tells the check", jobs["heap"].get("outline") == "new"
          and "silhouette" not in jobs["heap"]["prompt"], str(jobs["heap"])[:400])
    check("the order of a plain change asks for it as before", "outline" not in jobs["red"] and "silhouette" in jobs["red"]["prompt"])
    new = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    new.paste((90, 90, 90, 255), (60, 40, 170, 220))
    for n in ("heap", "red"):
        (st / "_artsrc" / f"wish_inhabited_{n}").mkdir()
        new.save(st / "_artsrc" / f"wish_inhabited_{n}" / f"wish_inhabited_{n}.png")
        (st / "pending" / f"wish_inhabited_{n}.json").rename(st / "done" / f"wish_inhabited_{n}.json")
    B.deliver(st, OK)
    got = {n: Image.open(next((hs / "runs" / RUN / "inbox").glob(f"*/{n}.png"))).getbbox() for n in ("heap", "red")}
    check("the heap is delivered as drawn; the plain change lies where the old one lay",
          got == {"heap": (60, 40, 170, 220), "red": (70, 16, 186, 240)}, str(got))
    check("one fault: outline without change_of", len(B.faults(dict(TANK, outline="new"), Path("."))) == 1)
    check("one fault: another word for outline", len(B.faults(dict(heap, outline="wider"), hs / "runs" / RUN)) == 1)


def t_a_fault_of_form_is_named():
    import builder_wishes as B
    for name, bad in (("id", dict(TANK, id="Bad Id")), ("round in the id", dict(TANK, id="tank_r2")), ("facing", dict(TANK, facings=["up"])),
                      ("kind", dict(TANK, kind="poster")), ("cells", dict(TANK, cells="big")), ("unknown field", dict(TANK, colour="red")),
                      ("no cells", {k: v for k, v in TANK.items() if k != "cells"})):
        check(f"one fault: {name}", len(B.faults(bad, Path("."))) == 1, str(B.faults(bad, Path("."))))
    check("a good wish has no fault", B.faults(TANK, Path(".")) == [], str(B.faults(TANK, Path("."))))
    hs, _ = queue([dict(TANK, kind="poster")])
    said = subprocess.run([sys.executable, str(HERE / "builder_wishes.py"), "check", str(hs / "runs" / RUN / "outbox" / "art_wanted.json")],
                          capture_output=True, text=True)
    check("`check FILE` names the wish, the field and its repair", said.returncode == 1
          and f"{RUN} wish water_tank: kind 'poster': use one of thing, building" in said.stdout, f"{said.returncode} {said.stdout}{said.stderr}")


def t_a_letter_waits_for_the_last_drawing_of_the_run():
    import builder_wishes as B
    hs, st = queue([TANK, dict(TANK, id="bell")])
    B.feed(st, 9, False)
    finish(st, ["wish_inhabited_water_tank"])
    r = B.deliver(st, OK)
    check("judged, and no letter yet", list((hs / "runs" / RUN / "inbox").iterdir()) == [] and r["passed"] == 1, str(r))


def t_a_letter_waits_for_an_unfiled_wish():
    import builder_wishes as B
    hs, st = queue([TANK, dict(TANK, id="bell")])
    inbox = hs / "runs" / RUN / "inbox"
    B.feed(st, 1, False)
    finish(st)
    r = B.deliver(st, OK)
    check("no letter while the second wish is unfiled", not list(inbox.iterdir()) and r["passed"] == 1, str(r))
    B.feed(st, 1, False)
    finish(st)
    B.deliver(st, OK)
    files = sorted(p.name for p in inbox.glob("*/*.png"))
    check("one letter contains both pictures", len(list(inbox.glob("*.md"))) == 1
          and files == ["bell.png", "water_tank.png"], str(files))


def t_a_letter_waits_when_filing_a_retry_fails():
    import builder_wishes as B
    hs, st = queue([TANK])
    inbox = hs / "runs" / RUN / "inbox"
    B.feed(st, 1, False)
    finish(st)
    with patch.object(B, "rounds", return_value=2):
        with patch.object(B, "file_rows", return_value=(1, 0, "filing failed")):
            r = B.deliver(st, NO)
        check("a failed retry filing leaves the letter unsent", r["rc"] == 1 and not list(inbox.iterdir()), str(r))
        r = B.deliver(st, NO)
        check("the next delivery tries filing again", r["asked_again"] == 1 and not list(inbox.iterdir()), str(r))
        finish(st)
        r = B.deliver(st, OK)
    check("the recovered retry sends the picture", len(r["letters"]) == 1
          and len(list(inbox.glob("*/*.png"))) == 1, str(r))


def t_no_judge_is_no_verdict():
    import builder_wishes as B

    def silent(sheet, text):
        raise RuntimeError("NOT JUDGED: no room")
    hs, st = queue([TANK])
    B.feed(st, 9, False)
    finish(st)
    r = B.deliver(st, silent)
    check("no letter, and the picture is named", list((hs / "runs" / RUN / "inbox").iterdir()) == []
          and r["unjudged"] == ["wish_inhabited_water_tank"], str(r))
    check("the next call asks again", B.deliver(st, OK)["passed"] == 1)


def t_a_changed_picture_that_drifted_is_put_back_in_its_place():
    import builder_wishes as B
    from PIL import Image
    hs, st = queue(None)
    old = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    old.paste((90, 90, 90, 255), (40, 60, 200, 220))
    (hs / "runs" / RUN / "mod").mkdir()
    old.save(hs / "runs" / RUN / "mod" / "coat.png")
    world(hs.parent, [{"id": "coat", "thing": "coat", "draw": "it is red", "change_of": "mod/coat.png"}])
    B.feed(st, 9, False)
    job, new = "wish_inhabited_coat", Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    new.paste((200, 0, 0, 255), (50, 66, 190, 210))        # 160 x 160 asked for, 140 x 144 drawn
    (st / "_artsrc" / job).mkdir()
    new.save(st / "_artsrc" / job / f"{job}.png")
    (st / "pending" / f"{job}.json").rename(st / "failed" / f"{job}.json")
    (st / "failed" / f"{job}.manifest.json").write_text(json.dumps({"worker_status": "worker_reported_ok_but_invalid"}))
    r = B.deliver(st, OK)
    files = list((hs / "runs" / RUN / "inbox").glob("*/coat.png"))
    box = Image.open(files[0]).getbbox() if files else None
    check("the drawing that the queue refused for its drift is judged, and lies where the old one lay", box == (40, 60, 200, 220),
          f"{box} {r}")
    small, suit = Image.new("RGBA", (256, 256), (0, 0, 0, 0)), Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    small.paste((40, 0, 60, 255), (87, 74, 169, 205))      # the north view of the Cauldron's suit, as it was drawn on 2026-12-28
    suit.paste((255, 255, 255, 255), (36, 35, 92, 114))
    check("a body drawn a third too narrow gets the old one's size", B.put_back(small, suit).getbbox() == (72, 70, 184, 228))
    grown = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    grown.paste((90, 90, 90, 255), (10, 20, 250, 250))
    check("a drawing that is much bigger than the old one was meant so", B.put_back(grown, old).getbbox() == (10, 20, 250, 250))
    check("a drawing of another shape is left as it was drawn", B.put_back(Image.new("RGBA", (60, 160), (1, 1, 1, 255)), old).size == (60, 160))


def t_a_run_gets_one_letter():
    import builder_wishes as B
    hs, st = queue([TANK, dict(TANK, id="bell", facings=["south", "east"])])
    inbox = hs / "runs" / RUN / "inbox"
    B.feed(st, 9, False)
    finish(st)
    expected = ["bell_east.png", "bell_south.png", "water_tank.png"]
    pictures_at_page_write = []
    write_text = Path.write_text

    def record_page_write(path, *args, **kwargs):
        if path.parent == inbox and path.suffix == ".md":
            pictures_at_page_write.append(sorted(p.name for p in path.with_suffix("").glob("*.png")))
        return write_text(path, *args, **kwargs)

    with patch.object(Path, "write_text", record_page_write):
        r = B.deliver(st, OK)
    check("all pictures are in place when the page is written", pictures_at_page_write == [expected],
          str(pictures_at_page_write))
    letters, boxes = list(inbox.glob("*.md")), [p for p in inbox.iterdir() if p.is_dir()]
    check("one page and one folder", len(letters) == 1 and len(boxes) == 1 and r["letters"] == [str(letters[0])], str(r))
    text = letters[0].read_text() if letters else ""
    files = sorted(p.name for p in boxes[0].glob("*.png")) if boxes else []
    check("the letter names each file, its size and its facings", files == expected
          and all(f in text for f in files) and "256 x 256" in text, f"{files} {text}")


def t_a_picture_is_delivered_once():
    import builder_wishes as B
    hs, st = queue([TANK])
    B.feed(st, 9, False)
    finish(st)
    B.deliver(st, OK)
    r = B.deliver(st, OK)
    check("no second letter", r["letters"] == [] and len(list((hs / "runs" / RUN / "inbox").glob("*.md"))) == 1, str(r))


def t_a_refused_drawing_is_asked_for_again_with_the_words_of_the_judge():
    import builder_wishes as B
    _, st = queue([TANK])
    B.feed(st, 9, False)
    finish(st)
    r = B.deliver(st, NO)
    job = json.loads((st / "pending" / "wish_inhabited_water_tank_r2.json").read_text()) if pending(st) else {}
    check("the second drawing carries them", "the three legs stand on one level" in job.get("prompt", ""), f"{pending(st)} {r}")
    check("feed does not file a wish again that is in a later round", B.feed(st, 9, False)["filed"] == 0)


def t_after_the_last_round_the_letter_says_refused():
    import builder_wishes as B
    hs, st = queue([TANK])
    inbox = hs / "runs" / RUN / "inbox"
    B.feed(st, 9, False)
    for _ in range(B.rounds()):
        finish(st)
        B.deliver(st, NO)
    text = "".join(p.read_text() for p in inbox.glob("*.md"))
    check("the letter gives the reason and no picture", pending(st) == [] and "it floats" in text and "water_tank" in text
          and not list(inbox.glob("*/*.png")), f"{pending(st)} {text}")


def t_a_drawing_that_failed_is_asked_for_again():
    import builder_wishes as B
    _, st = queue([TANK])
    B.feed(st, 9, False)
    p = st / "pending" / "wish_inhabited_water_tank.json"
    p.rename(st / "failed" / p.name)
    (st / "failed" / "wish_inhabited_water_tank.manifest.json").write_text(json.dumps({"note": "refused by the service"}))
    r = B.deliver(st, OK)
    check("the second round is filed", pending(st) == ["wish_inhabited_water_tank_r2"], f"{pending(st)} {r}")


def none_left_out(tests) -> None:
    left_out = sorted({n for n in globals() if n.startswith("t_")} - {t.__name__ for t in tests})
    check("main() runs every test of this file", not left_out, str(left_out))


def main() -> int:
    global ROOM
    with tempfile.TemporaryDirectory() as ROOM:
        vanilla_human(Path(ROOM) / "vanilla")
        tests = (t_an_empty_queue_takes_a_builders_wish, t_a_plant_is_drawn_and_judged_by_its_own_text,
                  t_a_text_that_was_made_to_fit_the_picture_is_not_the_plant, t_a_plant_that_nobody_can_look_up_is_named_not_drawn,
                  t_a_wish_is_filed_once, t_no_open_wish_says_so,
                  t_a_list_without_its_json_is_named, t_the_feeders_own_lists_come_first, t_a_broken_list_stops_no_other,
                  t_the_cap_counts_drawings, t_the_first_wish_of_each_run_goes_before_any_second,
                  t_a_change_keeps_the_picture_it_changes, t_a_wish_for_a_new_outline_says_so_to_the_painter_and_to_the_check,
                  t_a_fault_of_form_is_named, t_a_letter_waits_for_the_last_drawing_of_the_run,
                  t_a_letter_waits_for_an_unfiled_wish, t_a_letter_waits_when_filing_a_retry_fails,
                  t_no_judge_is_no_verdict, t_a_changed_picture_that_drifted_is_put_back_in_its_place, t_a_run_gets_one_letter, t_a_picture_is_delivered_once,
                  t_a_refused_drawing_is_asked_for_again_with_the_words_of_the_judge, t_after_the_last_round_the_letter_says_refused,
                  t_a_drawing_that_failed_is_asked_for_again)
        none_left_out(tests)
        for t in tests:
            print(t.__name__)
            t()
    print(f"\n{'FAILED ' + str(len(FAILS)) if FAILS else 'ALL PASS'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
