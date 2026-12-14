"""selftest_smoke_sections_reading: the reading of RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS on made pictures.

The danger it guards: the deciding scene (scene_artboard_smoke_sections.py) calls a capture whole when it cuts the smoke on a
section line (the fault judges read in Explosive Knockback 0.3.0 visit 6), or cut when it is whole. Made pictures of blast a's rect
(8, 44, 16, 13) at ppc 8: a grey ground, and a round dark cloud of radius 3 cells centred on cell (14, 50), whose disc crosses the section
lines x = 17 and z = 51 into all four sections of the rect. The frame pair always draws the disc whole; the capture pair draws it whole, cut to section (0, 2) as the
probe runs saw, a third as dark outside section (0, 2), or not at all.
"""
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke_sections_reading as R  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Utils"))
import scene_artboard_smoke_sections as S  # noqa: E402

RECT, PPC = (8, 44, 16, 13), 8
FAILS = []


def px(x, z):
    """cell centre -> pixel (v down)."""
    x0, z0, w, h = RECT
    return ((x - x0 + 0.5) * PPC, (z0 + h - z - 0.5) * PPC)


def picture(cloud=None, clip=None, dim_out_of=None):
    """ground, plus a cloud disc of radius 3 cells round (14, 50); clip keeps it inside one pixel box; dim_out_of halves its
    darkness to a third outside that box. Boxes are section_boxes' (right and bottom exclusive)."""
    im = Image.new("RGB", (RECT[2] * PPC, RECT[3] * PPC), (150, 130, 100))
    if cloud is None:
        return im
    layer = Image.new("RGB", im.size, (150, 130, 100))
    cx, cy = px(14, 50)
    r = 3 * PPC
    ImageDraw.Draw(layer).ellipse((cx - r, cy - r, cx + r, cy + r), fill=cloud)
    if clip is not None:
        keep = Image.new("L", im.size, 0)
        ImageDraw.Draw(keep).rectangle((clip[0], clip[1], clip[2] - 1, clip[3] - 1), fill=255)
        im.paste(layer, (0, 0), keep)
        return im
    if dim_out_of is not None:
        half = tuple((a + 2 * b) // 3 for a, b in zip(cloud, (150, 130, 100)))
        ImageDraw.Draw(layer).ellipse((cx - r, cy - r, cx + r, cy + r), fill=half)
        keep = Image.new("L", im.size, 0)
        ImageDraw.Draw(keep).rectangle((dim_out_of[0], dim_out_of[1], dim_out_of[2] - 1, dim_out_of[3] - 1), fill=255)
        full = Image.new("RGB", im.size, (150, 130, 100))
        ImageDraw.Draw(full).ellipse((cx - r, cy - r, cx + r, cy + r), fill=cloud)
        layer.paste(full, (0, 0), keep)
    return layer


def check(name, got, want, also=None):
    ok = got["verdict"] == want and (also is None or also(got))
    print("%-4s %-44s %s: %s" % ("ok" if ok else "FAIL", name, got["verdict"], got["why"]))
    if not ok:
        FAILS.append(name)
        for row in got["sections"]:
            print("      ", row)


def main():
    boxes = dict(R.section_boxes(RECT, PPC))
    check_boxes = sorted(boxes) == [(0, 2), (0, 3), (1, 2), (1, 3)] and boxes[(0, 2)] == (0, 6 * PPC, 9 * PPC, 13 * PPC) \
        and boxes[(1, 3)] == (9 * PPC, 0, 16 * PPC, 6 * PPC)
    print("%-4s section boxes of rect %s: %s" % ("ok" if check_boxes else "FAIL", RECT, boxes))
    if not check_boxes:
        FAILS.append("section boxes")
    smoke = (70, 70, 70)
    clean, whole = picture(), picture(smoke)
    first = boxes[(0, 2)]
    check("whole capture reads PASS", R.read(RECT, PPC, clean, whole, clean, whole), "PASS",
          lambda g: {r["section"] for r in g["sections"] if r["call"] == "drawn"} == {(0, 2), (0, 3), (1, 2), (1, 3)})
    check("capture cut to the first section reads FAIL", R.read(RECT, PPC, clean, whole, clean, picture(smoke, clip=first)), "FAIL",
          lambda g: all(str(sec) in g["why"] for sec in ((0, 3), (1, 2), (1, 3))) and "(0, 2)" not in g["why"])
    check("capture a third as dark outside (0,2) reads UNDECIDED", R.read(RECT, PPC, clean, whole, clean, picture(smoke, dim_out_of=first)),
          "UNDECIDED", lambda g: "between" in g["why"])
    check("capture with no smoke at all reads FAIL", R.read(RECT, PPC, clean, whole, clean, clean), "FAIL")
    check("no smoke in the frame reads UNDECIDED", R.read(RECT, PPC, clean, clean, clean, whole), "UNDECIDED")
    check("a wrong-size picture reads UNDECIDED", R.read(RECT, PPC, clean, whole, clean, whole.resize((10, 10))), "UNDECIDED")
    mixed = picture(smoke, dim_out_of=first)
    missing = (1, 3)
    mixed.paste(clean.crop(boxes[missing]), boxes[missing][:2])
    check("a missing section takes priority over a dim one", R.read(RECT, PPC, clean, whole, clean, mixed), "FAIL",
          lambda g: str(missing) in g["why"] and any(r["call"] == "between" for r in g["sections"]))

    single = picture(smoke, clip=first)
    size = (RECT[2] * S.PPC, RECT[3] * S.PPC)
    plate = clean.resize(size, Image.Resampling.NEAREST)
    clean_pair = {"frame": plate, "texture": plate}
    for label, frame, texture, want in (
        ("matching single-section pictures cannot prove the seam", single, single, "UNDECIDED"),
        ("matching four-section pictures prove the seam", whole, whole, "PASS"),
        ("a missing section still fails the proof", single, clean, "FAIL"),
    ):
        smoky_pair = {"frame": frame.resize(size, Image.Resampling.NEAREST),
                      "texture": texture.resize(size, Image.Resampling.NEAREST)}
        check(label, S.blast_rows(RECT, clean_pair, smoky_pair)["texture"], want)
    print("selftest_smoke_sections_reading: %s" % ("FAIL " + ", ".join(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
