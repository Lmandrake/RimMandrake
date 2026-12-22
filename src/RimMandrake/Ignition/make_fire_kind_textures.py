"""make_fire_kind_textures.py [ART_ROOT] : builds Textures/RM_Ignition/Fire/<Kind>/FireA..D.png from the approved pictures.
Ready pictures (the owner's pick, 2026-12-22): ignition-fire-2026-12-22/frames/{tongues,brushfire,ember,blaze}. The five drawn
later: ignition-fire-kinds-2026-12-22/frames/<kind>; until a folder is there, a tinted ember (or tongues) stands in for it."""
import sys, os, colorsys
import numpy as np
from PIL import Image
ROOT = sys.argv[1] if len(sys.argv) > 1 else "/mnt/d/ClaudeWork/art"
OLD, NEW = ROOT + "/ignition-fire-2026-12-22/frames/", ROOT + "/ignition-fire-kinds-2026-12-22/frames/"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Textures/RM_Ignition/Fire/")
FRAMES = ["FireA", "FireB", "FireC", "FireD"]

def ramp(im, stops):
    """Recolour by brightness: stops = [(value, (r,g,b)), ...], 0..1."""
    a = np.asarray(im.convert("RGBA")).astype(float) / 255
    v = a[..., 0] * 0.35 + a[..., 1] * 0.55 + a[..., 2] * 0.10
    lo, hi = np.percentile(v[a[..., 3] > 0.5], [2, 99]); v = np.clip((v - lo) / (hi - lo), 0, 1)
    xs = [s[0] for s in stops]
    for ch in range(3): a[..., ch] = np.interp(v, xs, [s[1][ch] for s in stops])
    return Image.fromarray((a * 255).round().astype("uint8"), "RGBA")

# kind: (source folder, is it the real picture, px, recolour)
YELLOW = [(0, (.96, .52, .06)), (.35, (1, .78, .14)), (.7, (1, .93, .42)), (1, (1, 1, .86))]
GREASY = [(0, (.42, .08, .03)), (.4, (.80, .26, .06)), (.75, (.96, .52, .14)), (1, (1, .80, .42))]
KINDS = {
    "Hearth": ("tongues", True, 256, None), "Grass": ("brushfire", True, 256, None), "Wood": ("blaze", True, 256, None),
    "Flesh": ("tongues", True, 256, GREASY), "Cloth": ("tongues", True, 256, YELLOW), "Chemfuel": ("ember", True, 512, None),
    "Oil": ("oil", False, 256, [(0, (.16, .02, .01)), (.5, (.50, .07, .03)), (.85, (.82, .20, .05)), (1, (.98, .45, .12))]),
    "Gas": ("gas", False, 256, [(0, (.05, .14, .62)), (.5, (.14, .42, .98)), (.85, (.45, .78, 1)), (1, (.92, .98, 1))]),
    "Electrical": ("electrical", False, 256, [(0, (.30, .42, .85)), (.5, (.62, .80, 1)), (1, (1, 1, 1))]),
    "Strange": ("strange", False, 256, [(0, (.06, .34, .04)), (.5, (.30, .82, .10)), (.85, (.72, 1, .25)), (1, (.96, 1, .70))]),
    "Exotic": ("exotic", False, 256, [(0, (.32, .10, .66)), (.5, (.62, .36, .98)), (.85, (.88, .74, 1)), (1, (1, 1, 1))]),
}
for kind, (src, ready, px, stops) in KINDS.items():
    d, note = OLD + src + "/", ""
    if not ready:
        if os.path.isfile(NEW + src + "/FireA.png"): d, stops = NEW + src + "/", None
        else: d, note = OLD + "ember/", "  STAND-IN (tinted ember)"
    os.makedirs(OUT + kind, exist_ok=True)
    for f in FRAMES + (["FireAnimated"] if kind == "Chemfuel" else []):
        im = Image.open(d + f + ".png").convert("RGBA")
        if stops: im = ramp(im, stops)
        if f != "FireAnimated" and im.width != px: im = im.resize((px, px), Image.LANCZOS)
        im.save(OUT + kind + "/" + f + ".png", optimize=True)
    print(kind, d.split("/")[-2], px, note)
