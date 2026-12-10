"""Fit a raw side-view (east) drawing to a picture's south: the silhouette's height = the south's height x scale, its
bottom on the south's feet row, centred; keep the first scale (1.00 down to 0.80) at which facing_scale_lint.truth reads ok.
Used 2026-12-10 for swanimals/Vulptex/VulptexYoung. Usage: fit_east.py <raw.png> <picture prefix (…/VulptexYoung)> <texPath> <out.png>"""
import sys
from pathlib import Path
from PIL import Image
sys.path[:0] = [str(Path(__file__).resolve().parents[4] / "src/RimMandrake/Utils/art")]
import facing_scale_lint as L
raw, prefix, texpath, out = sys.argv[1:5]
src = Image.open(raw).convert("RGBA"); src = src.crop(src.getchannel("A").point(lambda v: 255 if v >= 16 else 0).getbbox())
s16 = L.silhouette(src)  # alpha>=128 extent inside the crop
files = {f: f"{prefix}_{f}.png" for f in ("east", "south", "north")}
so = L.silhouette(Image.open(files["south"]).convert("RGBA")); W, H = so["W"], so["H"]
for sc in [x / 100 for x in range(100, 79, -2)]:
    k = so["h"] * H * sc / (s16["h"] * src.height)      # silhouette height -> south's x scale
    tw, th = round(src.width * k), round(src.height * k)
    if tw > W - 2: continue
    small = src.convert("RGBa").resize((tw, th), Image.LANCZOS).convert("RGBA")
    bottom_in = s16["bottom"] * src.height * k          # silhouette bottom inside the scaled crop
    y = round(so["bottom"] * H - bottom_in); x = (W - tw) // 2
    if y < 1 or y + th > H - 1: continue
    c = Image.new("RGBA", (W, H), (0, 0, 0, 0)); c.alpha_composite(small, (x, y))
    c.putalpha(c.getchannel("A").point(lambda v: 0 if v < 8 else v))
    Path(out).parent.mkdir(parents=True, exist_ok=True); tmp = Path(out).with_suffix(f".try{sc:.2f}.png"); c.save(tmp)
    t = L.truth({**files, "east": str(tmp)}, "elevation", "quadruped", texpath=texpath)
    print(f"scale {sc:.2f}: {t['verdict']} {[(f['facing'], f['key'], round(f['value'], 3)) for f in t['flags']]} {t.get('ratios')}")
    if t["verdict"] == "ok":
        Path(out).parent.mkdir(parents=True, exist_ok=True); c.save(out); print("PASS ->", out); sys.exit(0)
sys.exit("NO SCALE PASSES")
