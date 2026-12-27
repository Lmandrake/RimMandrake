"""the shape sheet for the painter, and where each piece lies on it"""
import json, sys
from pipe3d import WORK
from pipe3d import *
Z = 704                                   # px a cell on the sheet
def ground_path(wall, D=0.42, bank=0.5, k=0.60, b=0.11, step=0.0016):
    """a pipe that lies on the ground and curls down into a hole at (0,0) to depth D"""
    b = min(b, D)
    L = bank - b + b * math.pi / 2 + (D - b); n = int(L / step); X = []; d = []; s = []
    for i in range(n + 1):
        q = L * i / n; s.append(q - bank)
        if b == 0 or q <= bank - b: X.append(-bank + q); d.append(0.)
        elif q <= bank - b + b * math.pi / 2: a = (q - bank + b) / b; X.append(-b + b * math.sin(a)); d.append(b - b * math.cos(a))
        else: X.append(0.); d.append(b + q - (bank - b + b * math.pi / 2))
    X, d, s = map(np.array, (X, d, s)); o = 0 * X
    x, y = {"W": (X, o), "E": (-X, o), "N": (o, -X), "S": (o, X)}[wall]
    P = np.stack([x, y - k * d, -d * math.sqrt(1 - k * k)], 1); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
    return P, T, s, d
def ground(wall, box, px, ss, D=0.30):
    P, T, s, d = ground_path(wall, D); keep = d < 0.13 if wall == "S" else None
    m = sweep(P, T, s, np.full(len(s), R), 0 * s, box, px=px, ss=ss, keep=keep)
    return shade(m, P, T, s, 0 * s, s), m, d
SHEET = {   # name: (kind, wall, n, box, at)
 "wall_W": ("pit", "W", 20, (-.5, -.60, .90, .12), (20, 30)),
 "wall_N": ("pit", "N", 20, (-.12, -1.25, .12, .15), (1330, 20)),
 "lip_S": ("pit", "S", 20, (-.12, -.45, .12, .2), (1090, 20)),
 "dive_W": ("dive", "W", 0, (-.5, -.36, .12, .12), (20, 600)),
 "dive_N": ("dive", "N", 0, (-.12, -.36, .12, .3), (560, 545)),
 "dive_S": ("dive", "S", 0, (-.12, -.5, .12, .12), (820, 540))}
if __name__ == "__main__":
    S = Image.new("RGBA", (1536, 1024), (0, 0, 0, 0))
    for k, (kind, w, n, bx, at) in SHEET.items():
        if kind == "pit": a, *_ = assembly(w, n, bank=.6, floor=.8, fit="none", box=bx, px=Z, ss=2)
        else: a, *_ = ground(w, bx, Z, 2)
        S.alpha_composite(img(down(a, 2)), at)
    S.save(WORK + "shapes.png"); b = Image.new("RGBA", S.size, (104, 86, 70, 255)); b.alpha_composite(S); b.convert("RGB").save(WORK + "shapes_v.png")
