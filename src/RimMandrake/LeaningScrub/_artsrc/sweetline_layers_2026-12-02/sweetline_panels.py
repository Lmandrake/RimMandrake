"""Judge panels for one Sweetline trunk/canopy pair: registration triptych and true-scale panel."""
import sys
sys.path.insert(0, sys.argv[1])
from PIL import Image, ImageDraw
import gen_plant_register as G
L, trunk, canopy, out = sys.argv[2:6]
t = Image.open(trunk).convert("RGBA"); c = Image.open(canopy).convert("RGBA")
def grid(size, step):
    g = Image.new("RGBA", (size, size), (70, 90, 60, 255)); d = ImageDraw.Draw(g)
    for i in range(0, size, step):
        d.line([(i, 0), (i, size)], fill=(100, 120, 90, 255)); d.line([(0, i), (size, i)], fill=(100, 120, 90, 255))
    return g
def cut(im):
    im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: 255 if v >= 128 else 0)); return im
# close: trunk alone at 128 px/cell (16 cells = 2048 px), shown as the lower-centre crop that holds the trunk
close = grid(2048, 128); close.alpha_composite(cut(t.resize((2048, 2048), Image.LANCZOS)))
bb = cut(t).getchannel("A").getbbox(); k = 2048 / 1280
box = (max(0, int(bb[0] * k) - 64), max(0, int(bb[1] * k) - 64), min(2048, int(bb[2] * k) + 64), min(2048, int(bb[3] * k) + 64))
close.crop(box).convert("RGB").save(f"{out}/close128_{L}.png")
# far: canopy alone and trunk+canopy at 32 px/cell (512 px quad)
s = 512; cg = grid(s, 32); cg.alpha_composite(c.resize((s, s), Image.LANCZOS))
fo = grid(s, 32); fo.alpha_composite(cut(t.resize((s, s), Image.LANCZOS))); fo.alpha_composite(c.resize((s, s), Image.LANCZOS))
tri = Image.new("RGB", (s * 2 + 16, s), (20, 20, 20)); tri.paste(cg.convert("RGB"), (0, 0)); tri.paste(fo.convert("RGB"), (s + 16, 0))
tri.save(f"{out}/far32_{L}.png")
far = Image.new("RGBA", (1280, 1280), (0, 0, 0, 0)); far.alpha_composite(cut(t)); far.alpha_composite(c.resize((1280, 1280), Image.LANCZOS))
G._scale_panel(far, 16, 1, None, Image, ImageDraw).convert("RGB").save(f"{out}/scale_{L}.png")
