#!/usr/bin/env python3
"""selftest_builder_wishes.py: the painters stood idle from midnight to 11 AM on 2026-12-28 while 37 builder lists waited.

Page: design/specs/2026-12-28-builder-wishes/boundary.md; each check names its promise. A temporary HanSolo folder and a
temporary art queue; the real fill_queue.py files into it; no model is asked and no live queue is touched.

    python3 src/RimMandrake/Utils/artpipe/selftest_builder_wishes.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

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


def feeder_cases() -> None:
    with tempfile.TemporaryDirectory() as t:
        _, st = world(Path(t), [TANK])
        r = tick(st)
        check("an-empty-queue-takes-a-builders-wish", pending(st) == ["wish_inhabited_water_tank"] and r["action"] == "FED"
              and r["filed"] == 1, f"{pending(st)} {r}")
        job = json.loads((st / "pending" / "wish_inhabited_water_tank.json").read_text()) if pending(st) else {}
        check("the job carries the wish's words and its size in cells", TANK["draw"] in job.get("prompt", "")
              and job.get("canvas") == {"width": 256, "height": 256} and job.get("drawsize") == 2, str(job)[:400])
        finish(st)
        r = tick(st)
        check("a-wish-is-filed-once", pending(st) == [] and r["action"] == "NOTHING_OWED", f"{pending(st)} {r}")
    with tempfile.TemporaryDirectory() as t:
        _, st = world(Path(t), [])
        r = tick(st)
        check("no-open-wish-says-so", r["action"] == "NOTHING_OWED" and r.get("builders", {}).get("owed") == 0
              and "no open wish" in r["builders"].get("says", ""), str(r))
    with tempfile.TemporaryDirectory() as t:
        _, st = world(Path(t), None)
        r = tick(st)
        check("a-list-without-its-json-is-named", r.get("builders", {}).get("without_json") == [RUN], str(r))
    with tempfile.TemporaryDirectory() as t:
        _, st = world(Path(t), [TANK])
        r = tick(st, owed=2)
        check("the-feeders-own-lists-come-first", pending(st) == [] and r["action"] == "FED", f"{pending(st)} {r}")
    with tempfile.TemporaryDirectory() as t:
        world(Path(t), "[{", run="Broken-20261201T000000Z")
        _, st = world(Path(t), [TANK, {"id": "bell", "thing": "bell"}])
        r = tick(st)
        broken = " ".join(r.get("builders", {}).get("broken", []))
        check("a-broken-list-stops-no-other", pending(st) == ["wish_inhabited_water_tank"] and "Broken-2026" in broken
              and "bell" in broken and "draw" in broken, f"{pending(st)} {r}")


def row_cases() -> None:
    import builder_wishes as B
    with tempfile.TemporaryDirectory() as t:
        _, st = world(Path(t), [dict(TANK, id=f"w{i}", facings=["south", "east", "north"]) for i in range(5)])
        r = B.feed(st, 7, False)
        check("the-cap-counts-drawings", len(pending(st)) == 6 and r["filed"] == 6 and r["owed"] == 9, f"{pending(st)} {r}")
    with tempfile.TemporaryDirectory() as t:
        world(Path(t), [dict(TANK, id="a1"), dict(TANK, id="a2")], run="Abyss-1")
        _, st = world(Path(t), [dict(TANK, id="b1")], run="Bazaar-1")
        B.feed(st, 2, False)
        check("each-run's-first-wish-goes-before-any-second", pending(st) == ["wish_abyss_a1", "wish_bazaar_b1"], str(pending(st)))
    with tempfile.TemporaryDirectory() as t:
        from PIL import Image
        hs, st = world(Path(t))
        pics = hs / "runs" / RUN / "mod"
        pics.mkdir()
        for f in ("south", "east"):
            Image.new("RGBA", (512, 512), (90, 90, 90, 255)).save(pics / f"bird_{f}.png")
        Image.new("RGBA", (256, 128), (90, 90, 90, 255)).save(pics / "tree.png")
        world(Path(t), [{"id": "bird", "thing": "bird", "kind": "animal", "facings": ["south", "east"], "draw": "the breast is bone white",
                         "change_of": "mod/bird_{facing}.png"},
                        {"id": "gone", "thing": "x", "draw": "y", "change_of": "mod/none.png"},
                        {"id": "tree", "thing": "tree", "cells": 6, "draw": "sharper", "change_of": "mod/tree.png"},
                        {"id": "ground", "thing": "ash", "kind": "ground", "draw": "grey ash"}])
        r = B.feed(st, 9, False)
        jobs = {p: json.loads((st / "pending" / f"{p}.json").read_text()) for p in pending(st)}
        check("a-change-keeps-the-picture-it-changes", set(jobs) == {"wish_inhabited_bird_south", "wish_inhabited_bird_east",
              "wish_inhabited_tree", "wish_inhabited_ground"} and jobs["wish_inhabited_bird_south"]["reference"]
              and jobs["wish_inhabited_bird_south"]["canvas"]["width"] == 512, str(sorted(jobs)) + str(r))
        c = jobs.get("wish_inhabited_tree", {}).get("canvas", {})
        check("a small picture of a large thing is drawn as large as its cells need, in its own shape", (c.get("width"), c.get("height")) == (1024, 512), str(c))
        check("a change of a missing picture is named as broken", any("gone" in b and "none.png" in b for b in r["broken"]), str(r))
        g = jobs.get("wish_inhabited_ground", {})
        check("a ground is opaque and tiles", g.get("background") == "opaque" and "seamless" in g.get("prompt", ""), str(g)[:300])
    for name, bad in (("id", dict(TANK, id="Bad Id")), ("round in the id", dict(TANK, id="tank_r2")), ("facing", dict(TANK, facings=["up"])),
                      ("kind", dict(TANK, kind="poster")), ("cells", dict(TANK, cells="big")), ("unknown field", dict(TANK, colour="red")),
                      ("no cells", {k: v for k, v in TANK.items() if k != "cells"})):
        check(f"a-fault-of-form-is-named: {name}", len(B.faults(bad, Path("."))) == 1, str(B.faults(bad, Path("."))))
    check("a good wish has no fault", B.faults(TANK, Path(".")) == [], str(B.faults(TANK, Path("."))))


def judge_cases() -> None:
    import builder_wishes as B
    ok = lambda sheet, text: {"verdict": "PASS", "why": "reads as a tank", "fix": "", "judge": "gemini"}
    no = lambda sheet, text: {"verdict": "REDO", "why": "it floats", "fix": "the three legs stand on one level", "judge": "gemini"}

    def silent(sheet, text):
        raise RuntimeError("NOT JUDGED: no room")
    with tempfile.TemporaryDirectory() as t:
        hs, st = world(Path(t), [TANK, dict(TANK, id="bell", facings=["south", "east"])])
        inbox = hs / "runs" / RUN / "inbox"
        B.feed(st, 9, False)
        finish(st, ["wish_inhabited_water_tank"])
        r = B.deliver(st, ok)
        check("a-letter-waits-for-the-run's-last-drawing", list(inbox.iterdir()) == [] and r["passed"] == 1, str(r))
        finish(st)
        r = B.deliver(st, silent)
        check("no-judge-is-no-verdict", list(inbox.iterdir()) == [] and r["unjudged"] == ["wish_inhabited_bell"], str(r))
        r = B.deliver(st, ok)
        letters, boxes = list(inbox.glob("*.md")), [p for p in inbox.iterdir() if p.is_dir()]
        check("one-letter-for-each-run", len(letters) == 1 and len(boxes) == 1 and r["letters"] == [str(letters[0])], str(r))
        text = letters[0].read_text() if letters else ""
        files = sorted(p.name for p in boxes[0].glob("*.png")) if boxes else []
        check("the letter names each file, its size and its facings", files == ["bell_east.png", "bell_south.png", "water_tank.png"]
              and all(f in text for f in files) and "256 x 256" in text, f"{files} {text}")
        r = B.deliver(st, ok)
        check("a-picture-is-delivered-once", r["letters"] == [] and len(list(inbox.glob("*.md"))) == 1, str(r))
    with tempfile.TemporaryDirectory() as t:
        hs, st = world(Path(t), [TANK])
        inbox = hs / "runs" / RUN / "inbox"
        B.feed(st, 9, False)
        for n in range(1, B.rounds() + 1):
            finish(st)
            r = B.deliver(st, no)
            if n == 1:
                job = json.loads((st / "pending" / "wish_inhabited_water_tank_r2.json").read_text()) if pending(st) else {}
                check("a-refused-drawing-is-asked-for-again-with-the-judges-words", "the three legs stand on one level"
                      in job.get("prompt", ""), f"{pending(st)} {r}")
                check("feed does not file a wish again that is in a later round", B.feed(st, 9, False)["filed"] == 0)
        text = "".join(p.read_text() for p in inbox.glob("*.md"))
        check("after-the-last-round-the-letter-says-refused", pending(st) == [] and "it floats" in text and "water_tank" in text
              and not list(inbox.glob("*/*.png")), f"{pending(st)} {text}")
    with tempfile.TemporaryDirectory() as t:
        hs, st = world(Path(t), [TANK])
        B.feed(st, 9, False)
        p = st / "pending" / "wish_inhabited_water_tank.json"
        p.rename(st / "failed" / p.name)
        (st / "failed" / "wish_inhabited_water_tank.manifest.json").write_text(json.dumps({"note": "refused by the service"}))
        r = B.deliver(st, ok)
        check("a-drawing-that-failed-is-asked-for-again", pending(st) == ["wish_inhabited_water_tank_r2"], f"{pending(st)} {r}")


def main() -> int:
    feeder_cases()
    row_cases()
    judge_cases()
    print(f"\n{'FAILED ' + str(len(FAILS)) if FAILS else 'ALL PASS'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
