#!/usr/bin/env python3
"""Selftest of pick_image.py on a small fixture.

Green when the pick image has one row for each decision and one tile for each option that the row draws, each
tile shows a picture (not bare ground), a row with no new option is one line of text, an option that the question
file does not offer is refused, and a tall sheet splits by decision, never inside one.
Run: python3 src/RimMandrake/Utils/art/selftest_pick_image.py
"""
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from PIL import Image, ImageChops  # noqa: E402

FAILS = []


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def _png(path, size, colour):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", size, colour).save(path)


def _fixture(root, extra_mark=None):
    d = root / "pics"
    row_one_marks = {"A": "thin", "B": "wide"}
    _png(d / "thing_now.png", (300, 400), (200, 40, 40, 255))
    _png(d / "thing_A_thin.png", (300, 400), (40, 200, 40, 255))
    _png(d / "thing_B_wide.png", (300, 400), (40, 40, 200, 255))
    _png(d / "other_now.png", (300, 400), (200, 200, 40, 255))
    _png(d / "icon_A_new.png", (256, 256), (220, 120, 20, 255))
    q = {"label": "Which picture?", "options": [["A", "use A"], ["B", "use B"], ["ship", "keep"], ["redraw", "x"]],
         "rows": {
             "Row_One": {"prefill": "A", "why": "judge pick: thin", "context": "Row one. A: thin. B: wide."},
             "Row_Two": {"prefill": "ship", "why": "no new option", "context": "Row two, as it ships."},
             "Row_Icon": {"prefill": "A", "why": "judge pick", "context": "An icon. A: new icon."},
         }}
    refs = {
        "Row_One": [{"path": "pics/thing_now.png", "size": {"source": "scene with a vanilla human"}},
                    {"path": "pics/thing_A_thin.png", "size": {"source": "scene with a vanilla human"}},
                    {"path": "pics/thing_B_wide.png", "size": {"source": "scene with a vanilla human"}}],
        "Row_Two": [{"path": "pics/other_now.png", "size": {"source": "scene"}}],
        "Row_Icon": [{"path": "pics/icon_A_new.png", "size": {"source": "a 256 px menu icon (UI: no world size)"}}],
    }
    if extra_mark:
        _png(d / f"thing_{extra_mark}_odd.png", (300, 400), (90, 90, 90, 255))
        row_one_marks[extra_mark] = "odd"
        refs["Row_One"].append({"path": f"pics/thing_{extra_mark}_odd.png", "size": {"source": "scene"}})
    (root / "s.question.json").write_text(json.dumps(q))
    (root / "s.references.json").write_text(json.dumps(refs))
    labels = {"title": "A thing: one pick per row", "rows": {
        "Row_One": {"heading": "Row one", "marks": row_one_marks},
        "Row_Two": {"heading": "Row two"},
        "Row_Icon": {"heading": "The icon", "now": "vanilla's door", "marks": {"A": "new icon"}},
    }}
    return root / "s.question.json", root / "s.references.json", labels


def _not_ground(im, box, ground):
    crop = im.crop(box).convert("RGB")
    return ImageChops.difference(crop, Image.new("RGB", crop.size, ground)).getbbox() is not None


def t_a_keep_only_decision_can_show_the_current_picture(pic, result, ground):
    check(len(result["tiles"]) == 1
          and result["tiles"][0]["mark"] == "now"
          and _not_ground(pic, result["tiles"][0]["box"], ground),
          "a keep-only decision can show the current picture")


def t_the_pick_picture_shows_the_supplied_scale_notes(pic, result, ground):
    box = result.get("notes_box")
    check(box is not None and _not_ground(pic, box, ground), "the pick picture shows the supplied scale notes")


def main():
    try:
        import pick_image
    except ImportError as e:
        check(False, f"pick_image imports ({e})")
        return 1
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        qp, rp, labels = _fixture(root)
        parts = pick_image.build(qp, rp, root / "out", "s", labels=labels, root=root)
        check(len(parts) == 1, "a short sheet is one part")
        rows = [r for p in parts for r in p["rows"]]
        check([r["key"] for r in rows] == ["Row_One", "Row_Two", "Row_Icon"], "one row for each decision, in order")
        r1, r2, r3 = rows
        check([t_["mark"] for t_ in r1["tiles"]] == ["now", "A", "B"], "row one: now, A, B")
        check(r1["tiles"][1]["label"].startswith("A: thin"), "an option tile carries its mark and plain label")
        check(r2["tiles"] == [] and "no new option" in r2["text"], "a row with no new option is one line of text")
        current_row = dict(labels["rows"]["Row_Two"], show_now=True, notes="Scale check: current art flagged")
        current_labels = dict(labels, order=["Row_Two"], rows={"Row_Two": current_row})
        current = pick_image.build(qp, rp, root / "current", "s", labels=current_labels, root=root)
        current_result = current[0]["rows"][0]
        with Image.open(current[0]["path"]) as current_pic:
            t_a_keep_only_decision_can_show_the_current_picture(current_pic, current_result, pick_image.GROUND)
            t_the_pick_picture_shows_the_supplied_scale_notes(current_pic, current_result, pick_image.GROUND)
        check([t_["mark"] for t_ in r3["tiles"]] == ["now", "A"], "row with no now picture: now in words, then A")
        check(r3["tiles"][0]["picture"] is None and "door" in r3["tiles"][0]["label"], "now in words names it")
        check(r3["tiles"][1].get("small_box") is not None, "a menu icon is also shown at build-menu size")
        check(r3["tiles"][1]["label"] == "A: new icon", "an option label is its mark once, then its words")
        check(r3["tiles"][1]["box"][0] == pick_image.MARGIN, "a now in words only is its own line, no picture cell")
        im = Image.open(parts[0]["path"])
        check(1400 <= im.width <= 1600, f"width 1400 to 1600 ({im.width})")
        ground = pick_image.GROUND
        for r in (r1, r3):
            for t_ in r["tiles"]:
                if t_["picture"]:
                    check(_not_ground(im, t_["box"], ground), f"{r['key']} {t_['mark']}: its picture is drawn")
        # whole picture: the scaled picture keeps the aspect of its source
        b = r1["tiles"][1]["box"]
        check(abs((b[2] - b[0]) / (b[3] - b[1]) - 300 / 400) < 0.02, "a picture is shown whole, aspect kept")
        # an option that the question file does not offer is refused
        qp2, rp2, labels2 = _fixture(root / "bad", extra_mark="D")
        try:
            pick_image.build(qp2, rp2, root / "out2", "s", labels=labels2, root=root / "bad")
            check(False, "an option that the question does not offer is refused")
        except pick_image.PickImageError as e:
            check("D" in str(e) and "does not offer" in str(e), f"an option that the question does not offer is refused ({e})")
        # a tall sheet splits by decision
        parts3 = pick_image.build(qp, rp, root / "out3", "s", labels=labels, root=root, max_height=700)
        check(len(parts3) >= 2, "a tall sheet is split into parts")
        keys = [r["key"] for p in parts3 for r in p["rows"]]
        check(keys == ["Row_One", "Row_Two", "Row_Icon"], "each decision is in exactly one part")
        check(all(Path(p["path"]).name == f"s_pick_{i + 1}.png" for i, p in enumerate(parts3)), "parts are _pick_N")
        # a part's title, its "(part N of M)" included, ends above its first row
        words, title = "a long title that grows word by word".split(), "A thing with"
        inner = pick_image.WIDTH - 2 * pick_image.MARGIN
        for i in range(200):
            title += " " + words[i % len(words)]
            n_alone = len(pick_image._wrap(title, pick_image.F_TITLE, inner))
            n_part = len(pick_image._wrap(title + " (part 1 of 3)", pick_image.F_TITLE, inner))
            if n_part > n_alone:
                break
        check(n_part > n_alone, "fixture: the part suffix adds a title line")
        long_labels = dict(labels, title=title)
        parts4 = pick_image.build(qp, rp, root / "out4", "s", labels=long_labels, root=root, max_height=700)
        check(all(p["rows_top"] >= p["title_bottom"] for p in parts4),
              "each part's title ends above its first row: " + str([(p.get("title_bottom"), p.get("rows_top"))
                                                                       for p in parts4]))
    return 1 if FAILS else 0


if __name__ == "__main__":
    rc = main()
    print("RESULT", "FAIL" if rc else "PASS", f"({len(FAILS)} failed)")
    sys.exit(rc)
