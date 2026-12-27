"""guide.py: the geometry guides of the pipe outlet for each look.
<Look>/guide.png: 2 x 2 panels, south, upturned north, east, the look's pump. <Look>/guide_north.png: north, the one that is used.

A true orthographic render under the building camera of the liquid pump (a level circle is an ellipse 0.583 tall). Lengths are
texture pixels of the 512 canvas; the outlet's axis lies at (256, 255). South and east are the model of the approved brass outlet.
North ("N") is level, as the approved one: this camera can never see into a level mouth that faces away (an opening shows only
from 54 degrees of upward tilt). Its rolled lip stands 48 px past the flange, so that a bright sliver of the open end shows over the flange.
The upturned north ("U", 69 degrees, the opening in view) was drawn first; three blind judges, one a look, refused it as a funnel
that points at the sky. It is not used."""
import os
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.normpath(os.path.join(HERE, "../../Textures"))
LOOKS = ("Industrial", "Modern", "Futuristic")
S = 0.583; C = (1 - S * S) ** .5; N = 640; K = N / 512
TILT = np.radians(69); PIVOT = 88; HORN = 169
# pipe, joining flange, valve body, collar / bonnet / mouth, hand wheel, dark hole, rolled lip, bolts, throat
PAL = {
    "Industrial": ((104, 104, 104), (120, 118, 114), (74, 76, 78), (92, 90, 86), (168, 60, 48), (6, 6, 7), (196, 172, 128), (190, 182, 170), (40, 38, 36)),
    "Modern": ((104, 160, 208), (52, 104, 154), (74, 134, 188), (56, 110, 162), (200, 200, 200), (6, 8, 12), (214, 216, 220), (206, 204, 200), (28, 48, 70)),
    "Futuristic": ((224, 224, 230), (180, 180, 178), (232, 232, 238), (186, 186, 184), (196, 196, 194), (6, 8, 10), (236, 236, 238), (196, 194, 186), (54, 62, 68)),
}


def pump(look):
    return Image.open(os.path.join(TEX, "Things/Building/FlowWorks/Machinery/RM_LiquidPump.png") if look == "Scrapper" else
                      os.path.join(TEX, "RimMandrake/FlowWorks/Pump", look, "RM_LiquidPump.png")).convert("RGBA")


def geometry(face):
    """(shade, material, alpha) of one facing; the same for every look."""
    ax = {"S": (0, -1), "N": (0, 1), "U": (0, 1), "E": (1, 0)}[face]
    back, mouth = {"E": (-247, 247), "S": (-326, 262), "U": (-326, 0), "N": (-326, 302)}[face]
    proud = 48 if face == "N" else 12                            # how far the lip stands past the flange
    px, py = np.meshgrid((np.arange(N) + .5) / K - 256, 255 - (np.arange(N) + .5) / K)
    d = np.array([0, C, -S]); up = np.array([0, S, C])           # the view goes north and down
    o = np.stack([px, py * up[1] - d[1] * 600, py * up[2] - d[2] * 600], -1).astype(np.float32)

    def end(s, t, z, m):                                         # the bell, its flange, its lip and its hole, along t to m
        r = np.hypot(s, z)
        cyl = lambda r0, a, b: np.maximum(r - r0, np.maximum(a - t, t - b))
        u = np.clip((t - (m - 100)) / 62, 0, 1) if face != "N" else np.clip((t - (m - 112)) / 46, 0, 1)
        prof = 40 + 24 * u * u * (3 - 2 * u) if face != "N" else 40 + 22 * u
        bell = np.maximum(r - prof, np.maximum(m - (124 if face == "N" else 104) - t, t - m + 4)) * .7
        k = np.pi / 4; aa = np.mod(np.arctan2(z, s), k) - k / 2
        bolt = lambda at, q: np.sqrt((r * np.cos(aa) - 74) ** 2 + (r * np.sin(aa)) ** 2 + (t - at) ** 2) - q
        hole = np.maximum(r - 54, m - 44 - t)
        return [(np.maximum(np.minimum(bell, cyl(86, m - proud - 22, m - proud)), -hole), 3), (np.hypot(r - 60, t - m + 5) - 7, 6),
                (bolt(m - proud + 1, 6.5), 7), (bolt(m - proud - 24, 7), 7), (np.maximum(r - 55, np.maximum(m - 48 - t, t - m + 43)), 5)], r, t

    def sdf(p):
        t = p[..., 0] * ax[0] + p[..., 1] * ax[1]; s = p[..., 0] * ax[1] - p[..., 1] * ax[0]; z = p[..., 2]
        r = np.hypot(s, z); q = np.hypot(s, t)
        cyl = lambda r0, a, b: np.maximum(r - r0, np.maximum(a - t, t - b))
        if face == "U":
            u = (t - PIVOT) * np.cos(TILT) + z * np.sin(TILT); w = z * np.cos(TILT) - (t - PIVOT) * np.sin(TILT); m = HORN
            parts, rm, tm = end(s, u, w, m); r2 = np.hypot(s, w)
            parts += [(cyl(37, back, PIVOT), 0), (np.sqrt(s * s + (t - PIVOT) ** 2 + z * z) - 37, 0), (np.maximum(r2 - 37, np.maximum(-u, u - m + 60)), 0),
                      (np.maximum(r2 - 46, np.abs(u - m + 100) - 6), 3)]
        else:
            m = mouth; parts, rm, tm = end(s, t, z, m); parts.append((cyl(37, back, m - 60), 0))
        parts += [(cyl(51, back, back + 24), 1), (np.hypot(q, z * 1.05) - 70, 2), (cyl(56, -84, -66), 3), (cyl(56, 66, 84), 3),
                  (np.maximum(q - 34, np.maximum(40 - z, z - 84)), 3), (np.maximum(q - 9, np.maximum(40 - z, z - 118)), 7),
                  (np.hypot(q - 46, z - 116) - 7.5, 4),
                  (np.maximum(np.maximum(np.minimum(np.abs(s), np.abs(t)) - 4.5, q - 46), np.abs(z - 116) - 5), 4),
                  (np.maximum(q - 13, np.abs(z - 118) - 9), 4)]
        D = np.stack([a for a, _ in parts]); i = D.argmin(0)
        return D.min(0), np.array([a for _, a in parts])[i], rm, tm, m
    T = np.zeros((N, N), np.float32)
    for _ in range(170):
        T += np.where(T < 1300, sdf(o + T[..., None] * d)[0] * .8, 0)
    P = o + T[..., None] * d; dd, mat, r, t, m = sdf(P); hit = np.abs(dd) < 1.2
    n = np.stack([sdf(P + e)[0] - sdf(P - e)[0] for e in np.eye(3) * .7], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-6
    shade = np.clip(n @ np.array([-.15, -.45, .88]), 0, 1) * .75 + .3
    mat = np.where((t > m - 46) & (r < 55) & (t < m - 2) & (mat == 3), 8, mat)
    return np.where(mat == 5, 1, shade), mat, hit * 255


def paint(g, look):
    shade, mat, a = g
    rgb = np.clip(np.array(PAL[look], float)[mat] * shade[..., None], 0, 255)
    return Image.fromarray(np.dstack([rgb, a]).astype(np.uint8), "RGBA")


if __name__ == "__main__":
    G = [geometry(f) for f in "SUE"]; north = geometry("N")
    for look in LOOKS:
        os.makedirs(os.path.join(HERE, look), exist_ok=True)
        sheet = Image.new("RGBA", (1248, 1248), (0, 0, 0, 0))
        for i, im in enumerate([paint(g, look) for g in G] + [pump(look)]):
            sheet.paste(im.resize((624, 624), Image.LANCZOS), (i % 2 * 624, i // 2 * 624))
        sheet.save(os.path.join(HERE, look, "guide.png"))
        paint(north, look).resize((1024, 1024), Image.LANCZOS).save(os.path.join(HERE, look, "guide_north.png"))
