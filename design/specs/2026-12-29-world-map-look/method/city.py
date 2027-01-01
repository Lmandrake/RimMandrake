"""city.py: the plan of the one city of rust and the great mount in its middle, as they are seen from orbit.
../assets/city/plan.webp and mount.webp (the drawings) -> $WLOOK/ship/Orbit/City.png and CityMount.png -> the mod's Orbit/City.dds and CityMount.dds.
WLOOK and TEXCONV as in pack.py.

  python3 city.py            makes the two pictures of the mod from the drawings
  python3 city.py words heart|wide|mount     the words of a drawing

Three calls made the drawings, each: codex_image.py edit --image IN.png --prompt "$(python3 city.py words NAME)" --out OUT.png
  heart  from a small plan of the user's favourite design (D:\\ClaudeWork\\art\\rust-cathedral-design-pass-2-2026-12-23\\look.html) and a picture of the live globe
  wide   from `heart` at 790 of 1254 pixels in the middle of an empty canvas: the same wheel, and more rings round it -> plan.webp
  mount  from the mount of `heart`, cut out and enlarged -> mount.webp
The foot of the mount of `wide` is 185 of its 1254 pixels wide and the finished picture of the mount is 2 feet wide (ROOM),
so at size="24" of <city> in looks.xml that picture is 24 * 185 / 1254 * 2 = 7.1 tiles wide."""
import argparse
import os
import sys

HEART = """One square picture that fills the whole canvas from edge to edge, with no border and no empty ground: the plan of one vast ancient machine city of rust, seen from orbit, exactly from overhead, a plumb vertical satellite view. The city is hundreds of kilometres wide and is laid out as one single wheel.
Image 1 is a small plan of the heart of the city: take from it the idea of the wheel, the ring of dark sealed halls round the middle and the red-brown, dark and dull bronze-green colours, but not its flat blocky drawing. Image 2 is the painted planet map into which the city goes: match its look exactly, a painterly satellite photograph with natural weathered colour and fine texture; the flat brown area in it is where the city will lie.
THE WHEEL, all rings exactly round and exactly centred in the middle of the canvas: in the very middle one great eight-sided stepped mount of pale worn gold and bronze, one seventh of the canvas wide, its terraces like rings inside each other, brightest at the top, with a small black opening in the middle. Round it a wide dark ring court. Round that a closed ring of huge black sealed halls between short spokes. Then seven more great ring avenues, one outside the other, wide pale brown bands with a thin line of old bronze green in each, evenly spaced to the edge of the canvas and past it. Sixteen straight spoke avenues run from the ring court out to the edge. Four of them are wider.
THE DISTRICTS between the rings and the spokes are packed with the machine city itself: thousands of tiny roofs, finned halls, round houses like small wheels, rows of stalls, pits, pipes, landing rings and dark canyons between them, every block turned to face the middle. Each district has its own tone and its own pattern: red rust, dark iron, orange flakes blown over it, dull bronze green, nearly black. Neighbouring districts clearly differ in light and dark, so that rings and spokes still read when the picture is shrunk to 150 pixels. Farther out the city is more ruined: broken rings, collapsed districts, long tongues of orange rust dust that all lean to the upper right.
Light: strong low sun from the exact LEFT: left faces are bright, short dark shadows fall to the right.
NOTHING FROM EARTH: no cars, no trees, no church, no castle, no stadium, no water. STYLE: a real high-resolution satellite photograph with the richness of a fine painting, natural weathered colour, heavy rust thousands of years old, no text, no lines of a drawing, no glow, no neon."""
WIDE = """Image 1 is a finished picture of the heart of a vast ancient machine city of rust, seen from orbit exactly from overhead, laid out as one wheel. It stands in the middle of a canvas whose outer part is still empty (flat pink). Paint the outer part, and give back the whole square, filled from edge to edge, with no pink left and no visible seam.
KEEP the painted middle as it is: the same eight-sided stepped mount of pale gold, the same dark ring court, the same ring of black halls, the same districts, at the same size and the same place. Do not enlarge the middle: the gold mount stays one seventh of the width of the canvas.
THE OUTER PART continues the same wheel outward to the edges of the canvas: at least four more great ring avenues, exactly round, centred on the gold mount, wide pale brown bands with a thin line of old bronze green, evenly spaced; the sixteen spoke avenues run on, straight, to the edges. Between them more districts of the same machine city: thousands of tiny roofs, finned halls, round houses like small wheels, pits, pipes, landing rings, dark canyons, every block turned to face the middle. Each district has one tone of its own, red rust, dark iron, orange flakes, dull bronze green, nearly black, and neighbouring districts clearly differ in light and dark, so that rings and spokes still read when the picture is shrunk to 150 pixels. The corners are more ruined: some broken rings, collapsed districts, tongues of orange rust dust that lean to the upper right, but the rings still read through them.
Light: strong low sun from the exact LEFT. The same painterly satellite photograph style, natural weathered colour, heavy rust thousands of years old. NOTHING FROM EARTH: no cars, no trees, no church, no castle, no stadium, no water. No text, no glow, no border."""
MOUNT = """Image 1 is a small soft picture of a great stepped mount, seen exactly from overhead out of orbit. Give back the same picture of the same mount, only large and sharp: it fills the canvas from side to side with a narrow empty margin, exactly centred, on a plain flat dark brown background.
KEEP everything of it: a regular eight-sided stepped mount with flat sides at top, right, bottom and left; seven broad plain terraces, one inside the other; four straight plain ways that run from the top to the middle of the top, right, bottom and left side; one small black eight-sided opening exactly in the middle. KEEP its light and its colour: a pale worn gold, bright and pale on the three inner terraces, sliding step by step to a dull pale bronze at the foot; the whole mount is clearly lighter than the dark ground round it, also on its right side.
ADD only the fine grain of real size: it is many kilometres wide, so each terrace is a calm broad plain of thousands of tiny worn plates and hair-thin seams, with soft stains of red rust and a little green old bronze, and a few thin cracks. Each terrace ends in one clean bright edge, with a thin soft shadow on its right side.
NO ornament at all: no knobs, no studs, no stars, no discs, no wheels, no machines, no pipes, no shrines, no railings, no letters, no stairs. Nothing that is known from Earth: no temple, no pyramid of Egypt or Mexico.
Light: strong low sun from the exact LEFT. STYLE: a real high-resolution satellite photograph with the calm richness of a fine painting. No glow, no border."""
HERE = os.path.dirname(os.path.abspath(__file__))
DRAWN = os.path.join(HERE, "..", "assets", "city")
FOOT = (47, 44, 1201, 1200, 325)          # the eight-sided foot on the drawing of the mount: left, top, right, bottom, and how much of each corner is cut off
ROOM = 2.0                                # the picture of the mount is so many times as wide as its foot: its shadow falls into the rest


def plan(im):
    """Larger, and a little lighter and flatter: the land round it is pale and softly painted, and a dark, hard city reads as a hole and as a sticker."""
    from PIL import Image
    import numpy as np
    a = np.asarray(im.convert("RGB").resize((2048, 2048), Image.LANCZOS)).astype(float) / 255
    return Image.fromarray((np.clip(0.055 + 0.93 * a ** 0.90, 0, 1) * 255 + 0.5).astype("uint8"))


def mount(im):
    """The mount alone, in the middle of its picture, with the long shadow to the right that shows its height."""
    from PIL import Image, ImageDraw, ImageFilter
    import numpy as np
    l, t, r, b, c = FOOT
    wide, n = r - l, round((r - l) * ROOM)
    x0, y0 = round((n - wide) / 2) - l, round((n - (b - t)) / 2) - t
    a = np.asarray(im.convert("RGB")).astype(float) / 255
    drawn = Image.new("RGB", (n, n))
    drawn.paste(Image.fromarray((np.clip(a ** 0.85, 0, 1) * 255 + 0.5).astype("uint8")), (x0, y0))

    def side(east, small):                       # the foot of the mount, moved to the east and smaller: what a terrace that lies higher shades
        m = Image.new("L", (n, n), 0)
        mid, half, cut = n / 2, wide / 2 * small, c * small
        at = lambda sx, sy: (mid + east * wide + sx, mid + sy)
        ImageDraw.Draw(m).polygon([at(-half + cut, -half), at(half - cut, -half), at(half, -half + cut), at(half, half - cut), at(half - cut, half), at(-half + cut, half), at(-half, half - cut), at(-half, -half + cut)], fill=255)
        return np.asarray(m).astype(float) / 255
    dark = np.zeros((n, n))
    for k in range(25):
        dark = np.maximum(dark, side(0.84 * k / 24, 1 - 0.85 * k / 24))
    dark = Image.fromarray((dark * 255).astype("uint8"))
    soft = np.maximum(np.asarray(dark.filter(ImageFilter.GaussianBlur(14))).astype(float) * 0.72, np.asarray(Image.fromarray((side(0, 1.0) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(26))).astype(float) * 0.55)
    o = np.zeros((n, n, 4))
    o[..., :3], o[..., 3] = (20, 12, 10), soft
    drawn.putalpha(Image.fromarray((side(0, 1.0) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(1)))
    return Image.alpha_composite(Image.fromarray(o.astype("uint8"), "RGBA"), drawn).resize((2048, 2048), Image.LANCZOS)


if __name__ == "__main__":
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("what", nargs="*", metavar="words NAME", help="print the words of the drawing heart, wide or mount; nothing: make the two pictures of the mod")
    said, drawings = ask.parse_args().what, dict(heart=HEART, wide=WIDE, mount=MOUNT)
    if said and (len(said) != 2 or said[0] != "words" or said[1] not in drawings):
        ask.error("say: words heart, words wide or words mount")
    if said:
        sys.exit(print(drawings[said[1]]))
    from PIL import Image
    sys.path.insert(0, HERE)
    import pack
    pack.W, pack.TC = os.environ["WLOOK"], os.environ["TEXCONV"]
    out = pack.W + "/ship/Orbit/"
    os.makedirs(out, exist_ok=True)
    for name, make, drawing, kind in (("City", plan, "plan", "BC1_UNORM"), ("CityMount", mount, "mount", "BC3_UNORM")):
        make(Image.open(os.path.join(DRAWN, drawing + ".webp"))).save(out + name + ".png")
        pack.run([out + name + ".png"], kind, pack.OUT + "Orbit")
        print(pack.OUT + "Orbit/" + name + ".dds")
