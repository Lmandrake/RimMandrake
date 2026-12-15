#!/usr/bin/env python3
"""render_span_sway_frames.py - draw the offline span sway frames (SpanSwayFrameChecks.cs --span-sway-dump) as a strip.

One row per arm (native sway, the Ignition path as it stood, the production path), one column per consecutive frame at
60 fps, each frame drawn as the three strands of a 10-cell east-west span between two pole tops, plus a last column
that overlays all the frames of the row (a smooth sway shows a thin fan; a stepping sway shows separate lines).

Run: python3 src/RimMandrake/GimmeSomeSlack/selftest_gimmesomeslack.py --span-sway-only --span-sway-dump DIR
     python3 src/RimMandrake/GimmeSomeSlack/render_span_sway_frames.py DIR/span_sway_frames.json OUT.png
"""
import json
import sys

from PIL import Image, ImageDraw, ImageFont

PX = 22            # pixels per cell
WIRE_PX = 3        # a span's drawn width (0.17 cells at about 18 px per cell)
LABELS = {"native": "native sway (no Ignition)", "planted": "Ignition path as on the walk build",
          "production": "Ignition path now"}


def main(src, out):
    d = json.load(open(src))
    arms = [a for a in ("native", "planted", "production") if a in d["arms"]]
    span = d["span_len"]
    fw, fh = int(span * PX) + 2 * PX, int(2.8 * PX)
    nf = max(len(d["arms"][a]) for a in arms)
    lw = 230
    img = Image.new("RGB", (lw + (nf + 1) * (fw + 6), len(arms) * (fh + 8) + 24), (196, 176, 140))
    dr = ImageDraw.Draw(img)
    font = ImageFont.load_default()
    for c in range(nf):
        dr.text((lw + c * (fw + 6) + 4, 4), "frame %d" % (d["from_frame"] + c), fill=(0, 0, 0), font=font)
    dr.text((lw + nf * (fw + 6) + 4, 4), "all frames overlaid", fill=(0, 0, 0), font=font)

    def draw(ox, oy, strands, colour):
        for s in strands:
            pts = [(ox + PX + x * PX, oy + int(0.9 * PX) - z * PX) for x, z in s]
            dr.line(pts, fill=colour, width=WIRE_PX, joint="curve")

    for r, arm in enumerate(arms):
        oy = 20 + r * (fh + 8)
        dr.text((6, oy + fh // 2 - 6), LABELS[arm], fill=(0, 0, 0), font=font)
        frames = d["arms"][arm]
        for c, strands in enumerate(frames):
            ox = lw + c * (fw + 6)
            dr.rectangle([ox, oy, ox + fw, oy + fh], outline=(120, 100, 70))
            for px in (0, span):
                dr.ellipse([ox + PX + px * PX - 4, oy + int(0.9 * PX) - 4, ox + PX + px * PX + 4, oy + int(0.9 * PX) + 4 + int(0.24 * PX)], fill=(90, 60, 30))
            draw(ox, oy, strands, (20, 20, 20))
        ox = lw + nf * (fw + 6)
        dr.rectangle([ox, oy, ox + fw, oy + fh], outline=(120, 100, 70))
        for strands in frames:
            draw(ox, oy, strands[:1], (20, 20, 20))
    img.save(out)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
