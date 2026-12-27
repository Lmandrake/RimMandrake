"""north.py CUE DEPTH GROUND out.png, or north.py sheet out.png (approved beside both): a study, copper only. A pipe that runs north to south through a pit, with small cues that it goes down.
CUE: plain (the approved pieces), shadow (its shade slides away as it drops), bends (a lit shoulder, a dark wall run, a foot bend that shows),
both. The game pieces do not come from here."""
import os
import sys

if __name__ == "__main__":
    # The study compares its cues against the approved copper pieces.
    os.environ["PITPIPES_LOOK"] = "Scrapper"

from scene import *
def smooth(t): t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)
def slide(b, x, z, n):
    """the shade on the far wall: under the pipe at the rim, clear of it at the foot, back to the floor run's shade after the bend"""
    zf = far(b, x, z, n, draw=False); h = z - zf; H, W = b.a.shape[:2]; Y = b.r - (np.arange(H) + .5) / PX; X = (np.arange(W) + .5) / PX
    f = np.clip((z - Y) / h, 0, 1); dx = .04 * f + .085 * np.sin(np.pi * f ** 1.25) ** 1.5; r = .014 + .030 * np.sin(np.pi * f ** 1.25)
    d = np.abs(X[None] - x - dx[:, None]); a = smooth((R + r[:, None] - d) / (2 * r[:, None])) * .50 * (smooth((z - .02 - Y) / .10) * smooth((Y - zf + .06) / .16))[:, None]
    b.a *= (1 - a)[..., None]
def bends(b, x, z, n):
    """light along the pipe; every line across it curves as a ring seen from above does"""
    zf = far(b, x, z, n, draw=False); H, W = b.a.shape[:2]; Y = b.r - (np.arange(H) + .5) / PX; v = ((np.arange(W) + .5) / PX - x) / R
    on = np.clip((1 - np.abs(v)) * 18 + .5, 0, 1); q = Y[:, None] + .050 * np.sqrt(np.clip(1 - v ** 2, 0, 1))[None]; g = lambda c, w: np.exp(-((q - c) / w) ** 2)
    wall = smooth((z - .06 - q) / .07) * smooth((q - zf + .02) / .20)
    k = (1 - .28 * wall) * (1 + .34 * g(z - .005, .035)) * (1 - .16 * g(zf + .11, .045)) * (1 + .22 * g(zf - .02, .055))
    b.a[:] = np.clip(b.a * (1 + (k - 1) * on[None])[..., None], 0, 255)
def north_scene(n, gname, cue):
    b = Board(5, 5, pit_base(n, gname)); c = 2.5; k = tone(n); b.straight(c, 4, c, 5); b.straight(c, 0, c, 1); zn = far(b, c, 4, n, draw=False)
    if cue in ("shadow", "both"): slide(b, c, 4, n)
    b.floor(c, 1.14, c, zn, k); b.straight(c, 1, c, 1.14, k); near_shade(b, c, 1); far(b, c, 4, n); near(b, c, 1)
    if cue in ("bends", "both"): bends(b, c, 4, n)
    return b
def sheet(out):
    from PIL import ImageDraw, ImageFont
    S, M, H, L = 700, 14, 90, 170; F = lambda n: ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", n)
    o = Image.new("RGB", (L + 4 * (S + M) + 30, H + 2 * (S + M)), (24, 24, 26)); d = ImageDraw.Draw(o)
    for r, (n, t) in enumerate(((4, "2 m\ndeep"), (20, "10 m\ndeep"))):
        d.text((L / 2, H + r * (S + M) + S / 2), t, font=F(42), fill="white", anchor="mm", align="center")
        for c, (g, cue) in enumerate((g, q) for g in ("Soil", "PavedTile") for q in ("plain", "both")):
            x = L + c * (S + M) + c // 2 * 24; d.text((x + S / 2, H / 2), "APPROVED" if cue == "plain" else "WITH SHADE AND LIGHT", font=F(38), fill=(150, 150, 155) if cue == "plain" else (255, 190, 120), anchor="mm")
            o.paste(north_scene(n, g, cue).image().crop((110, 110, 1210, 1210)).resize((S, S), Image.LANCZOS), (x, H + r * (S + M)))
    o.save(out)
if __name__ == "__main__":
    if sys.argv[1] == "sheet": sheet(sys.argv[2])
    else: north_scene(int(sys.argv[2]), sys.argv[3], sys.argv[1]).image().save(sys.argv[4])
