"""Re-taper one prong flank along a quadratic curve: anti-aliased removal plus bark shading inside the new edge."""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

def taper(src, dst, p0, c, p2, side=+1, ss=4, shade=0.25, band=3):
    im = Image.open(src).convert("RGBA"); W, H = im.size
    pts = [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p2[0],
            (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p2[1]) for t in np.linspace(0, 1, 64)]
    far = W if side > 0 else 0
    poly = [(p0[0], p0[1] - 4)] + pts + [(far, p2[1]), (far, p0[1] - 4)]
    m = Image.new("L", (W * ss, H * ss), 0)
    ImageDraw.Draw(m).polygon([(x * ss, y * ss) for x, y in poly], fill=255)
    cut = np.asarray(m.resize((W, H), Image.BOX)).astype(np.float32) / 255
    rgba = np.asarray(im).astype(np.float32)
    rgba[..., 3] *= 1 - cut
    # Bark turns away from the eye at the new flank: darken a thin band just inside it.
    near = np.asarray(Image.fromarray((cut > 0.02).astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(2 * band + 1))) > 0
    inside = near & (cut <= 0.02) & (rgba[..., 3] > 0)
    rgba[..., :3][inside] *= 1 - shade
    Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8)).save(dst, optimize=True)

if __name__ == "__main__":
    src, dst = sys.argv[1:3]
    p0, c, p2 = [tuple(map(float, s.split(","))) for s in sys.argv[3:6]]
    taper(src, dst, p0, c, p2)
