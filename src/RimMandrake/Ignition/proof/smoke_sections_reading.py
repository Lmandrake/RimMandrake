"""The reading of RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS: does an off-screen capture draw a smoke cloud in
every map section where the game's own frame draws it?

Each picture of a capture rect (x0, z0, w, h at ppc pixels per cell, v down) is read against the same capture taken before the
smoke (its clean plate). For each 17x17 drawing section that the rect overlaps, the frame's smoke pixels are the pixels of that
section's part of the rect whose largest channel changed by PIXEL_STEP or more in the frame; the section has smoke in the frame
when they cover a quarter cell or more. Over those pixels, the mean absolute RGB change (0..255) of the capture over that of the
frame says how much of the frame's smoke the capture drew there.

The two readings (CLAUDE.md, a check that reads a quantity), written before the first run:
  works   every section with smoke in the frame shows a capture change of at least WHOLE of the frame's
          (the round cloud is drawn in every section);
  fails   some such section shows a capture change of at most CUT of the frame's (the cloud is cut off on the section line:
          the 2026-12-14 probe runs showed none of it in the left-out sections).
A section between CUT and WHOLE, and a picture with no smoke in any section of the frame, decide nothing: UNDECIDED (a look decides).

Pure: Pillow and the standard library only, so the selftest (selftest_smoke_sections_reading.py) runs it on made pictures.
"""
from PIL import Image, ImageChops, ImageStat

SECTION = 17          # Verse.Section.Size
PIXEL_STEP = 6        # a frame pixel whose largest channel changed this much (0..255) is a smoke pixel
WHOLE = 0.5           # capture change / frame change at or over which the section's smoke is drawn
CUT = 0.15            # capture change / frame change at or under which the section's smoke is left out


def section_boxes(rect, ppc):
    """-> [((sx, sz), (left, top, right, bottom))]: the pixel box of each section's part of the capture rect (v down)."""
    x0, z0, w, h = rect
    out = []
    for sx in range(x0 // SECTION, (x0 + w - 1) // SECTION + 1):
        for sz in range(z0 // SECTION, (z0 + h - 1) // SECTION + 1):
            cx0, cx1 = max(x0, sx * SECTION), min(x0 + w, (sx + 1) * SECTION)
            cz0, cz1 = max(z0, sz * SECTION), min(z0 + h, (sz + 1) * SECTION)
            box = ((cx0 - x0) * ppc, (z0 + h - cz1) * ppc, (cx1 - x0) * ppc, (z0 + h - cz0) * ppc)
            out.append(((sx, sz), box))
    return out


def smoke_mask(before, after, box):
    """-> (mask, pixels): the pixels of box whose largest RGB channel changed by PIXEL_STEP or more, as a 0/255 L picture."""
    d = ImageChops.difference(before.convert("RGB"), after.convert("RGB")).crop(box)
    r, g, b = d.split()
    m = ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: 255 if v >= PIXEL_STEP else 0)
    return m, sum(1 for v in m.getdata() if v)


def change(before, after, box, mask):
    """-> the mean absolute RGB difference (0..255) of two same-size pictures over the mask's pixels of box."""
    d = ImageChops.difference(before.convert("RGB"), after.convert("RGB")).crop(box)
    return sum(ImageStat.Stat(d, mask).mean) / 3.0


def read(rect, ppc, frame_clean, frame_smoke, cap_clean, cap_smoke):
    """-> {"verdict": PASS|FAIL|UNDECIDED, "why", "sections": [{"section", "frame", "capture", "ratio", "call"}]}.
    Arguments are PIL images or paths; the frame pair and the capture pair must each be one size (w*ppc x h*ppc)."""
    ims = [Image.open(p) if isinstance(p, str) else p for p in (frame_clean, frame_smoke, cap_clean, cap_smoke)]
    want = (rect[2] * ppc, rect[3] * ppc)
    for im in ims:
        if im.size != want:
            return {"verdict": "UNDECIDED", "why": "a picture is %dx%d, the rect at ppc %d is %dx%d" % (im.size + (ppc,) + want), "sections": []}
    rows = []
    for sec, box in section_boxes(rect, ppc):
        mask, n = smoke_mask(ims[0], ims[1], box)
        if n < ppc * ppc / 4:
            rows.append({"section": sec, "pixels": n, "frame": None, "capture": None, "ratio": None, "call": "no smoke in the frame"})
            continue
        f = change(ims[0], ims[1], box, mask)
        c = change(ims[2], ims[3], box, mask)
        r = c / f
        call = "drawn" if r >= WHOLE else ("left out" if r <= CUT else "between")
        rows.append({"section": sec, "pixels": n, "frame": round(f, 2), "capture": round(c, 2), "ratio": round(r, 3), "call": call})
    smoky = [r for r in rows if r["ratio"] is not None]
    if not smoky:
        return {"verdict": "UNDECIDED", "why": "no section of the frame has a quarter cell of smoke pixels: no smoke to judge", "sections": rows}
    out = [r for r in smoky if r["call"] == "left out"]
    if out:
        return {"verdict": "FAIL", "why": "the capture leaves out the smoke of section(s) %s" % ", ".join(str(r["section"]) for r in out), "sections": rows}
    mid = [r for r in smoky if r["call"] == "between"]
    if mid:
        return {"verdict": "UNDECIDED", "why": "section(s) %s between the readings: a look decides" % ", ".join(str(r["section"]) for r in mid), "sections": rows}
    return {"verdict": "PASS", "why": "the capture draws the smoke in all %d section(s) where the frame draws it" % len(smoky), "sections": rows}
