"""The glass of the Twilight Sea, offline. Needs moderngl, a graphics card and the folder that export.py filled.

    SEA_WORK=<scratch> python glass.py [panes] [paneLight]     both as RM_WorldSeaLooks.cs writes them

Pictures to <scratch>/out at four heights, then two checks at three times of the clock:
  cut      the shader looks for panes one place round. A search two places round must draw the same; a difference is a rim cut in a line.
  covered  the share of the sea that lies under glass.
Exit 0, or 1 when a cut shows or glass covers less than 90 % of the sea."""
import argparse, os, shutil, struct, sys
import numpy as np
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 4, "src/RimMandrake/TerminalBiomes/1.7/Shaders")
NAME = "RM_WorldTwilightPanes.frag.glsl"
WIDE = (("middle[25]", "middle[49]"), ("grown[25]", "grown[49]"), ("i + x + 5 * y", "i + x + 7 * y"), ("i < 25", "i < 49"),
        ("vec2(i % 5 - 2, i / 5 - 2)", "vec2(i % 7 - 3, i / 7 - 3)"), ("n < 9", "n < 25"), ("m < 9", "m < 25"),
        ("6 + m % 3 + 5 * (m / 3)", "8 + m % 5 + 7 * (m / 5)"), ("vec2(j % 5 - 2, j / 5 - 2)", "vec2(j % 7 - 3, j / 7 - 3)"))


def main():
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("panes", nargs="?", default="7.2,0.05,0.12,1.8")
    ask.add_argument("paneLight", nargs="?", default="1.4,0.75,1.22")
    ask = ask.parse_args()
    W = os.environ["SEA_WORK"] + "/"
    a = [[float(x) for x in s.split(",")] for s in (ask.panes, ask.paneLight)]
    a = a[0] + (a[1] + [0.0])[:4]
    here = os.environ["SH"] = W + "shaders"
    shutil.rmtree(here, ignore_errors=True)
    shutil.copytree(SRC, here)
    os.makedirs(W + "out", exist_ok=True)
    import prev
    from PIL import Image
    text = open(os.path.join(here, NAME)).read()

    def draw(shader, views, name, t=100.0):
        open(os.path.join(here, NAME), "w").write(shader)
        prev.shots("twi", views, name, t, extra=lambda t: struct.pack("12f", *a, t, 0, 0, 0))
        return [np.asarray(Image.open(W + "out/twi_%s_%s.png" % (v, name)), int) for v in views]

    wide, bad = text, 0
    for old, new in WIDE:
        assert old in wide, old
        wide = wide.replace(old, new)
    at = text.rindex("    outColor =")
    cover = text[:at] + "    outColor = vec4(cover > 0.5 ? 0.0 : 1.0, cover > 0.5 ? 1.0 : 0.0, 1.0, 1.0);\n}\n"
    draw(text, ["globe", "mid", "near", "close"], "glass")
    for t in (100.0, 2500.0, 5200.0):
        cut = max(int((abs(x - y).max(2) > 6).sum()) for x, y in zip(draw(text, ["mid", "near"], "one", t), draw(wide, ["mid", "near"], "two", t)))
        p = draw(cover, ["mid"], "cover", t)[0]
        share = 100 * (p[..., 1][p[..., 2] > 250] > 127).mean()
        bad |= cut > 0 or share < 90
        print("second %d: %d pixels cut, glass covers %.1f %% of the sea" % (t, cut, share))
    return int(bad)


if __name__ == "__main__":
    sys.exit(main())
