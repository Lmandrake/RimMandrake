"""Seat a picture's EAST on its SOUTH's feet row by an integer downward shift (no resample).
Used 2026-12-10 for swanimals/Vulptex/VulptexYoung, whose south stood 21 px below its east and could not move up
(its ear tips reach row 8). Usage: shift_east.py <east.png> <south.png> <out.png>. Refuses to drop any pixel of alpha > 8."""
import sys
from pathlib import Path
from PIL import Image
sys.path[:0] = [str(Path(__file__).resolve().parents[4] / "src/RimMandrake/Utils/art")]
import facing_scale_lint as L
east, south, out = sys.argv[1:4]
im = Image.open(east).convert("RGBA")
e = L.silhouette(im); s = L.silhouette(Image.open(south).convert("RGBA"))
dy = round((s["bottom"] - e["bottom"]) * e["H"])
if dy <= 0: sys.exit(f"south is not below east (dy={dy})")
A = im.getchannel("A")
if A.crop((0, im.height - dy, im.width, im.height)).getextrema()[1] > 8: sys.exit("the shift would drop visible pixels")
c = Image.new("RGBA", im.size, (0, 0, 0, 0)); c.alpha_composite(im, (0, dy))
Path(out).parent.mkdir(parents=True, exist_ok=True); c.save(out); print("dy", dy, "->", out)
