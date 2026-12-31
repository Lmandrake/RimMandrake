#!/usr/bin/env python3
"""Tests for design/specs/2026-12-31-check-of-a-drawing/boundary.md: which drawings the art daemon's check refuses, and how a
drawing that a wrong check refused comes back. The real validate_sprite.py on small painted pictures; no network, no Codex.

    python3 src/RimMandrake/Utils/artpipe/selftest_check_of_a_drawing.py [t_name ...]     exit 0 all pass, 1 a failure
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import traceback
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ.setdefault("ARTPIPE_STATE_DIR", tempfile.mkdtemp(prefix="check_state_"))
import art_finish  # noqa: E402
import artpiped  # noqa: E402
import common  # noqa: E402

SHEET = "a sheet of parts for the living faces mod"
W, H = 384, 256                                                              # four columns and two rows of 96 x 128
HEADS = ((20, 60, 70, 110), (116, 60, 166, 110), (212, 60, 262, 110), (308, 60, 358, 110))      # the top row only
SHAPE = {"no_subject": SHEET}
HAND = (120, 110, 100, 255)


def paint(path: Path, boxes, size=(W, H), colour=HAND, ground=(0, 0, 0, 0), mode="RGBA") -> Path:
    im = Image.new("RGBA", size, ground)
    for n, b in enumerate(boxes):
        ImageDraw.Draw(im).rectangle((b[0], b[1], b[2] - 1, b[3] - 1), fill=(colour[0] + n, *colour[1:]))
    path.parent.mkdir(parents=True, exist_ok=True)
    im.convert(mode).save(path)
    return path


def moved(boxes, dx=0, dy=0, grow=0):
    return [(a + dx - grow, b + dy - grow, c + dx + grow, d + dy + grow) for a, b, c, d in boxes]


def judged(tmp: Path, drawn: Path, ref: Path, size=(W, H), **job) -> dict:
    """What the daemon says of a drawing, by the real validator."""
    j = {"id": drawn.stem, "canvas": {"width": size[0], "height": size[1]}, "drawsize": 1.5, "reference": str(ref), "background": "transparent",
         "prompt": "x", **job}
    with mock.patch.object(artpiped, "placeholder_failure", return_value=""):       # the test pictures are plain blocks on purpose
        return artpiped._check_size_and_validate({}, j, str(ref), drawn, common.DEFAULT_VALIDATOR)


def refused_for(r: dict, *words) -> None:
    said = [x for x in r.get("validator_findings") or [] if x.startswith("REJECT")]
    assert r["status"] == "failed" and r["validator"] == "REJECT", "it passed: %s" % r
    for w in words:
        assert any(w in x for x in said), "%r is not among %s" % (w, said)


def passed(r: dict) -> None:
    assert (r["status"], r.get("validator")) == ("ok", "PASS"), "refused: %s" % [x for x in r.get("validator_findings") or [r] if "REJECT" in str(x)]


# ------------------------------------------------------------------------------------------------------- the check
def t_a_sheet_of_parts_is_not_held_against_the_place_of_its_guide():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        ref = paint(tmp / "ref.png", HEADS)
        passed(judged(tmp, paint(tmp / "lower.png", moved(HEADS, dy=60)), ref, **SHAPE))
        passed(judged(tmp, paint(tmp / "one_column.png", HEADS[:3]), ref, **SHAPE))                  # a column that was to stay empty
        passed(judged(tmp, paint(tmp / "smaller.png", moved(HEADS, grow=-10)), ref, **SHAPE))


def t_a_drawing_that_stands_on_the_map_is_held_against_it():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        ref = paint(tmp / "ref.png", [(60, 60, 200, 200)], (256, 256))
        out = paint(tmp / "building.png", [(60, 100, 200, 240)], (256, 256))
        refused_for(judged(tmp, out, ref, (256, 256), target_def="RM_Tank"), "origin y=100")
        # a builder's wish has no def yet and carries `no_subject` too, but it stands on the map
        refused_for(judged(tmp, out, ref, (256, 256), no_subject="HanSolo wish of Abyss: a tank"), "origin y=100")
        wide = paint(tmp / "wide.png", [(20, 60, 240, 200)], (256, 256))
        refused_for(judged(tmp, wide, ref, (256, 256), target_def="RM_Tank"), "overlaps neighbouring buildings")


def t_a_sheet_is_refused_for_what_harms_a_sheet():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        ref = paint(tmp / "ref.png", HEADS)
        refused_for(judged(tmp, paint(tmp / "empty.png", []), ref, **SHAPE), "effectively empty")
        refused_for(judged(tmp, paint(tmp / "same.png", HEADS), ref, **SHAPE), "nothing changed")
        refused_for(judged(tmp, paint(tmp / "solid.png", HEADS, ground=(90, 90, 90, 255)), ref, **SHAPE), "corners are opaque")
        refused_for(judged(tmp, paint(tmp / "rgb.png", HEADS, mode="RGB"), ref, **SHAPE), "no alpha channel")
        cut = paint(tmp / "cut.png", (*HEADS[:3], (320, 60, W, 110)))
        refused_for(judged(tmp, cut, ref, **SHAPE), "cut off", "right")
        haze = paint(tmp / "haze.png", HEADS)
        with Image.open(haze) as im:
            ImageDraw.Draw(im).rectangle((20, 120, 69, 199), fill=(*HAND[:3], 20))          # too faint to be a part, far below them
            im.save(haze)
        refused_for(judged(tmp, haze, ref, **SHAPE), "faint pixels")
        r = judged(tmp, paint(tmp / "tall.png", HEADS, (W, 300)), ref, **SHAPE)
        assert (r["status"], r["worker_status"]) == ("failed", "size_mismatch"), r


def t_a_guide_that_fills_its_canvas_may_be_answered_in_kind():
    """The eye strips of the faces: the guide itself meets the left edge and has solid corners there."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        ref = paint(tmp / "ref.png", [(0, 0, 300, H)])
        passed(judged(tmp, paint(tmp / "eyes.png", [(0, 0, 300, H)], colour=(200, 0, 0, 255)), ref, **SHAPE))
        refused_for(judged(tmp, paint(tmp / "ground.png", [(0, 0, W, H)], colour=(200, 0, 0, 255)), ref, **SHAPE), "corners are opaque")
        near = paint(tmp / "near.png", [(20, 60, 300, H - 1)])                # the guide ends one pixel from the edge: nothing is cut off
        passed(judged(tmp, paint(tmp / "meets.png", [(20, 60, 300, H)]), near, **SHAPE))


def t_a_picture_that_was_ordered_opaque_owes_no_transparency():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        ref = paint(tmp / "ref.png", [], ground=(90, 80, 70, 255))
        new = paint(tmp / "ground.png", [], ground=(60, 80, 70, 255), mode="RGB")
        passed(judged(tmp, new, ref, background="opaque", target_def="RM_Ash"))
        refused_for(judged(tmp, new, ref, target_def="RM_Ash"), "no alpha channel")


def t_a_drawing_on_the_canvas_that_was_ordered_is_judged_at_its_scale():
    """The repair cradle: 224 x 166 redrawn at three times that size, and refused because 672 x 498 is no square."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        ref = paint(tmp / "ref.png", [(17, 10, 208, 150)], (224, 166))
        passed(judged(tmp, paint(tmp / "cradle.png", [(51, 30, 624, 450)], (672, 498)), ref, (672, 498), target_def="RM_Cradle"))
        refused_for(judged(tmp, paint(tmp / "small.png", [(51, 30, 400, 280)], (672, 498)), ref, (672, 498), target_def="RM_Cradle"), "subject width")
        refused_for(judged(tmp, paint(tmp / "odd.png", [(51, 30, 624, 450)], (672, 500)), ref, (672, 500), target_def="RM_Cradle"), "canvas is 672x500")


def t_an_order_for_a_new_outline_is_not_refused_for_it():
    """A heap of the one bottle, a slimmer tree: the order itself asks for another outline. A drawing far too small stays refused."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        ref = paint(tmp / "ref.png", [(70, 16, 186, 240)], (256, 256))
        heap = paint(tmp / "heap.png", [(20, 30, 240, 232)], (256, 256))
        passed(judged(tmp, heap, ref, (256, 256), no_subject="HanSolo wish of FlowWorks: a heap", outline="new"))
        refused_for(judged(tmp, heap, ref, (256, 256), no_subject="HanSolo wish of FlowWorks: a heap"), "subject width")
        tiny = paint(tmp / "tiny.png", [(90, 90, 160, 220)], (256, 256))
        refused_for(judged(tmp, tiny, ref, (256, 256), outline="new", target_def="RM_Heap"), "too small")


# ------------------------------------------------------------------------------------------------------- the finish
def t_the_finish_leaves_the_parts_of_a_sheet_where_they_were_painted():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        guide = paint(tmp / "guide.png", HEADS)
        for n, boxes in enumerate((HEADS, HEADS[:2], [(2, 60, 380, 110)])):                    # the last one wider than an object's margin
            job = {"id": "s", "prompt": "Repaint the heads of the top row.", "canvas": {"width": W, "height": H}, "reference": str(guide), **SHAPE}
            art_finish.finish(paint(tmp / "render.png", moved(boxes, dy=2)), job, tmp / f"out{n}.png", guide)
            got = Image.open(tmp / f"out{n}.png").getchannel("A").getbbox()
            want = (boxes[0][0], 62, boxes[-1][2], 112)
            assert all(abs(a - b) <= 1 for a, b in zip(got, want)), "painted at %s, finished at %s" % (want, got)


# ------------------------------------------------------------------------------------------------------- brought back
def queue(tmp: Path, name: str, boxes, **job):
    """A drawing that the check refused, as the daemon leaves it."""
    ref = tmp / "ref.png"
    if not ref.is_file():
        paint(ref, HEADS)
    dirs = [tmp / d for d in ("pending", "active", "done", "failed", "_artsrc")]
    for d in dirs:
        d.mkdir(exist_ok=True)
    if boxes is not None:
        paint(tmp / "_artsrc" / name / f"{name}.png", boxes)
    (tmp / "failed" / f"{name}.json").write_text(json.dumps({"id": name, "rimflow_item_id": "RM_X", "prompt": "x", "canvas": {"width": W, "height": H},
                                                             "reference": str(ref), "background": "transparent", "drawsize": 1.5, **job}))
    (tmp / "failed" / f"{name}.manifest.json").write_text(json.dumps({"id": name, "status": "failed", "worker_status": "worker_reported_ok_but_invalid",
                                                                      "validator": "REJECT", "elapsed_s": 41.0, "validator_findings": ["REJECT subject origin"]}))
    return ["--pending-dir", str(dirs[0]), "--active-dir", str(dirs[1]), "--done-dir", str(dirs[2]), "--failed-dir", str(dirs[3]), "--artsrc-dir", str(dirs[4]),
            "--logs-dir", str(tmp / "logs"), "--status-dir", str(tmp / "status"), "--throughput-log", str(tmp / "throughput.jsonl")]


def where(tmp: Path, name: str) -> list[str]:
    return sorted("%s/%s" % (d, f.name) for d in ("done", "failed", "pending", "active") for f in (tmp / d).glob(name + ".*"))


def t_a_drawing_that_was_refused_wrongly_comes_back_with_no_new_drawing():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        args = queue(tmp, "sheet_v1", moved(HEADS, dy=60), **SHAPE)
        before = (tmp / "_artsrc/sheet_v1/sheet_v1.png").read_bytes()
        assert artpiped.main(["--recheck", "sheet_v1", *args]) == 0
        assert where(tmp, "sheet_v1") == ["done/sheet_v1.json", "done/sheet_v1.manifest.json"], where(tmp, "sheet_v1")
        m = json.loads((tmp / "done/sheet_v1.manifest.json").read_text())
        assert (m["status"], m["validator"], m["elapsed_s"]) == ("ok", "PASS", 41.0), m
        assert m["rechecked"]["was"] == ["REJECT subject origin"], m["rechecked"]
        assert (tmp / "_artsrc/sheet_v1/sheet_v1.png").read_bytes() == before, "the picture itself was changed"
        assert not (tmp / "throughput.jsonl").exists(), "a second look is no drawing and has no row of spend"


def t_a_drawing_that_is_still_refused_stays_where_it_is():
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        args = queue(tmp, "tank", moved(HEADS, dy=60), target_def="RM_Tank")
        queue(tmp, "never_drawn", None, **SHAPE)
        queue(tmp, "stopped", moved(HEADS, dy=60), **SHAPE)
        (tmp / "failed/stopped.manifest.json").write_text(json.dumps({"id": "stopped", "status": "failed", "worker_status": "banned_output", "validator": "BANNED"}))
        kept = {f: f.read_bytes() for f in (tmp / "failed").iterdir()}
        assert artpiped.main(["--recheck", "tank", "never_drawn", "stopped", "no_such_id", *args]) == 1
        assert kept == {f: f.read_bytes() for f in (tmp / "failed").iterdir()} and not list((tmp / "done").iterdir())


def none_left_out(tests) -> None:
    left_out = {n for n in globals() if n.startswith("t_")} - {t.__name__ for t in tests}
    assert not left_out, "main() runs every test of this file: %s" % left_out


def main() -> int:
    tests = (t_a_sheet_of_parts_is_not_held_against_the_place_of_its_guide,
             t_a_drawing_that_stands_on_the_map_is_held_against_it,
             t_a_sheet_is_refused_for_what_harms_a_sheet,
             t_a_guide_that_fills_its_canvas_may_be_answered_in_kind,
             t_a_picture_that_was_ordered_opaque_owes_no_transparency,
             t_a_drawing_on_the_canvas_that_was_ordered_is_judged_at_its_scale,
             t_an_order_for_a_new_outline_is_not_refused_for_it,
             t_the_finish_leaves_the_parts_of_a_sheet_where_they_were_painted,
             t_a_drawing_that_was_refused_wrongly_comes_back_with_no_new_drawing,
             t_a_drawing_that_is_still_refused_stays_where_it_is)
    none_left_out(tests)
    todo = [t for t in tests if not sys.argv[1:] or t.__name__ in sys.argv[1:]]
    bad = 0
    for t in todo:
        try:
            t()
            print("PASS", t.__name__)
        except BaseException:  # noqa: BLE001 - each test stands alone
            bad += 1
            print("FAIL", t.__name__)
            traceback.print_exc()
    print("%d of %d pass" % (len(todo) - bad, len(todo)))
    return 1 if bad or not todo else 0


if __name__ == "__main__":
    sys.exit(main())
