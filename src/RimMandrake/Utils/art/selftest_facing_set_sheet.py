#!/usr/bin/env python3
"""selftest_facing_set_sheet.py — the facing-set sheet shows canon beside our pictures (owner, 2026-11-28).

Rule: design/RimMandrake/standing_rulings.md §Canon stands beside every creature picture he judges.

Two promises, each checked on the PNG that the tool draws, not only on its facts record:
  canon_row_shows_canon_pictures   a creature with a canon folder gets a labelled canon row that holds its
                                   canon pictures (a fixture canon picture is pure magenta; the PNG must hold it)
  canon_row_says_no_canon          a creature with no canon folder gets the canon row with the words
                                   "no canon in the library" (and no canon picture)
Fixtures only: a temporary canon library, generated pictures, an explicit drawSize. No def dump, no network.
"""
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from PIL import Image, ImageChops, ImageDraw  # noqa: E402

import facing_set_sheet as FS  # noqa: E402

MAGENTA = (255, 0, 255)
FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))
    if not ok:
        FAILS.append(name)


def magenta_px(png: Path) -> int:
    import numpy as np
    a = np.asarray(Image.open(png).convert("RGB")).astype(int)
    return int(((a[..., 0] > 235) & (a[..., 1] < 25) & (a[..., 2] > 235)).sum())


def shows_no_canon_message(png):
    phrase = "no canon in the library."
    font = FS.f(24)
    bounds = font.getbbox(phrase)
    width, height = bounds[2] - bounds[0], bounds[3] - bounds[1]
    expected = Image.new("RGB", (width, height), FS.BG[:3])
    ImageDraw.Draw(expected).text((-bounds[0], -bounds[1]), phrase, font=font, fill=FS.COLOURS["red"])
    with Image.open(png) as sheet:
        x = 20 + bounds[0]
        return any(
            ImageChops.difference(expected, sheet.crop((x, y, x + width, y + height))).getbbox() is None
            for y in range(sheet.height - height + 1)
        )


def fixture(root: Path):
    canon = root / "canon_references"
    beast = canon / "testbeast"
    beast.mkdir(parents=True)
    (beast / "description.md").write_text("# Test beast\n\n**defName**: `RSW_TestBeast`\n\n## Visual brief\nmagenta.\n")
    Image.new("RGB", (300, 200), MAGENTA).save(beast / "wookieepedia_canon_1.png")
    Image.new("RGB", (200, 300), MAGENTA).save(beast / "wookieepedia_canon_2.png")
    views = {}
    for v, col in (("east", (40, 120, 40, 255)), ("south", (40, 40, 160, 255)), ("north", (160, 120, 40, 255))):
        im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
        im.paste(Image.new("RGBA", (160, 120), col), (48, 70))
        p = root / f"beast_{v}.png"
        im.save(p)
        views[v] = str(p)
    return canon, views


def spec_for(def_name, views, out):
    return {
        "num": 1, "title": "test beast", "def": def_name, "texPath": "test/Beast", "mod": "TestMod",
        "drawSize": [1.5, 1.5],
        "rows": [{"title": "Installed in the game now", "true_size": True,
                  "tiles": [{"view": v, "path": p, "tag": "the picture you kept", "colour": "gold"}
                            for v, p in views.items()]}],
        "out": str(out),
    }


def band(facts, kind):
    return next((b for b in facts.get("bands", []) if b.get("kind") == kind), None)


def main():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        canon, views = fixture(root)

        out1 = root / "with_canon.png"
        facts1 = FS.build(spec_for("RSW_TestBeast", views, out1), canon_root=canon)
        b1 = band(facts1, "canon")
        check("canon_row_shows_canon_pictures: the sheet has a canon row", b1 is not None, f"bands={facts1.get('bands')}")
        if b1:
            check("canon_row_shows_canon_pictures: the row is labelled as canon",
                  "canon" in (b1.get("title") or "").lower(), b1.get("title"))
            check("canon_row_shows_canon_pictures: the row holds both canon pictures",
                  sorted(Path(p).name for p in b1.get("images", [])) == ["wookieepedia_canon_1.png",
                                                                          "wookieepedia_canon_2.png"],
                  b1.get("images"))
        n1 = magenta_px(out1)
        check("canon_row_shows_canon_pictures: the PNG shows the canon pictures", n1 > 5000, f"magenta px={n1}")

        two = spec_for("RSW_TestBeast", views, root / "two_rows.png")
        two["drawSize"] = [6, 6]   # large enough that a one-picture row would get a bigger scale on its own
        two["rows"].append({"title": "One view only", "true_size": True,
                            "tiles": [{"view": "north", "path": views["north"], "tag": "redraw", "colour": "red"}]})
        ppcs = [b["ppc"] for b in FS.build(two, canon_root=canon)["bands"] if b["kind"] == "true_size"]
        check("one_scale_per_sheet: every true-size row of a sheet has the same px per cell",
              len(ppcs) == 2 and len(set(ppcs)) == 1, ppcs)

        opaque = Image.new("RGBA", (32, 32), MAGENTA + (255,))
        facings = [(opaque, label, FS.COLOURS["text"]) for label in ("side view", "front view", "back view")]
        scaled, ppc = FS.true_scale_row(facings, (8, 8), "Three full canvases")
        magenta = dict((colour, count) for count, colour in scaled.getcolors(scaled.width * scaled.height)).get(
            MAGENTA + (255,), 0)
        check("true_size_shows_whole_canvases: all three 8-cell squares are fully visible",
              magenta == 3 * (8 * ppc) ** 2, (magenta, ppc))

        named = spec_for("RM_NoSuchBeast", views, root / "named.png")
        named["rows"][0]["title"] = "Option A: turned steeply"
        cap = band(FS.build(named, canon_root=canon), "true_size").get("caption") or ""
        check("true_size_caption_keeps_option_letter: only the first letter of the row title is lowered",
              "option A: turned steeply" in cap, cap)

        out2 = root / "no_canon.png"
        facts2 = FS.build(spec_for("RM_NoSuchBeast", views, out2), canon_root=canon)
        b2 = band(facts2, "canon")
        check("canon_row_says_no_canon: the sheet has a canon row", b2 is not None, f"bands={facts2.get('bands')}")
        if b2:
            check("canon_row_says_no_canon: the row says 'no canon in the library'",
                  "no canon in the library" in " ".join(b2.get("text_lines", [])), b2.get("text_lines"))
            check("canon_row_says_no_canon: the row holds no picture", not b2.get("images"), b2.get("images"))
        check("no_canon_heading_names_no_source: an empty canon row does not claim Star Wars source pictures",
              (b2 or {}).get("heading") == "Canon", (b2 or {}).get("heading"))
        check("canon_row_says_no_canon: the PNG renders the no-canon message", shows_no_canon_message(out2))
        n2 = magenta_px(out2)
        check("canon_row_says_no_canon: the PNG shows no canon picture", n2 == 0, f"magenta px={n2}")

    print("FAILED: " + ", ".join(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
