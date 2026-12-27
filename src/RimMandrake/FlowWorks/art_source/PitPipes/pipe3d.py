"""pipe3d.py: a copper pipe over the rim of a pit, built in 3D and seen through FlowWorks' own pit camera.

The tube is a swept sphere along a 3D centre line (ground run, round elbow, wall run, round elbow, floor run), z-buffered,
so the outline of every bend is the true one. The colour of each point is the SHIPPED straight tile
(Pipe/Scrapper/UniversalPipe_Straights.png) read at the same place across the tube, times how the light falls on the tube
there against how it falls on a tube that lies flat. So a flat end is the shipped pipe to the pixel; no picture is squeezed.
Units: cells. x east, y north (up the screen). (0,0) is where the pipe's axis crosses the rim."""
import math, os
import numpy as np
from PIL import Image, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.environ.get("PITPIPES_WORK", os.path.join(HERE, "work")) + "/"; os.makedirs(WORK, exist_ok=True)      # pictures to look at
MOD = os.environ.get("FW_MOD", os.path.dirname(os.path.dirname(HERE)))
TEX = MOD + "/Textures/RimMandrake/FlowWorks/"
PX = 264                       # the shipped atlas: 264 px a cell
SS = 3
R = 18 / 264                   # the shipped pipe's half width
BEND = 0.14                    # radius of an elbow's centre line
OFF = 0.10                     # the axis stands this far off the wall
KN = 0.43                      # far/near wall: screen fall for 1 cell of depth
KS = (0.20, 0.25)              # side wall: screen (in, down) for 1 cell of depth
def Hd(n): return 0.72 * (1 - math.exp(-0.21 * n)) + (0.2 * (1 - math.exp(-(n - 8) / 6)) if n > 8 else 0)
def Wd(n): return 0.34 * (1 - math.exp(-0.21 * n))
def depth3d(n): return Wd(n) / KS[0]      # true length of the wall, cells
_S = np.asarray(Image.open(TEX + "Pipe/Scrapper/UniversalPipe_Straights.png").convert("RGB")).astype(np.float32)
TILE = _S[44 + 114:44 + 150, 44:308]            # 36 x 264, east-west
IRON = np.array([104, 92, 82], np.float32)
PROF = TILE.mean(1); LUM = PROF.mean(1) / PROF.mean(1).max()
LIGHT = np.array([-0.36, 0.36, 0.86]); LIGHT = LIGHT / np.linalg.norm(LIGHT)
def lit(n): return 0.50 + 0.50 * np.clip((n * LIGHT).sum(-1), 0, None)

def path(wall, D, bank=0.5, floor=0.6, step=0.0016):
    """samples: pos(x,y,t), tangent, true length s (0 at the rim), depth d, part"""
    b, o = BEND, OFF; run = max(0.0, D - 2 * b)
    seg = [("bank", bank + o - b), ("rim", b * math.pi / 2), ("wall", run), ("foot", b * math.pi / 2), ("floor", floor)]
    L = sum(l for _, l in seg); n = int(L / step); out = []
    for i in range(n + 1):
        s = L * i / n; q = s
        for name, l in seg:
            if q <= l or name == "floor": break
            q -= l
        if name == "bank": X, d = -bank + q, 0.0
        elif name == "rim": a = q / b; X, d = o - b + b * math.sin(a), b - b * math.cos(a)
        elif name == "wall": X, d = o, b + q
        elif name == "foot": a = q / b; X, d = o + b - b * math.cos(a), D - b + b * math.sin(a)
        else: X, d = o + b + q, D
        out.append((X, d, s - bank, name))
    X = np.array([p[0] for p in out]); d = np.array([p[1] for p in out]); s = np.array([p[2] for p in out])
    names = [p[3] for p in out]
    if wall == "N": x, y, k = 0 * X, -X - KN * d, KN
    elif wall == "S": x, y, k = 0 * X, X - KN * d, KN
    elif wall == "W": x, y, k = X + KS[0] * d, -KS[1] * d, math.hypot(*KS)
    else: x, y, k = -X - KS[0] * d, -KS[1] * d, math.hypot(*KS)
    P = np.stack([x, y, -d * math.sqrt(1 - k * k)], 1)
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
    return P, T, s, d, names

def beads(s, marks, w=0.030, up=0.20):
    """radius along the pipe: a fitting's raised band at each mark"""
    r = np.ones_like(s); m = np.zeros_like(s)
    for c in marks:
        k = np.clip((w - np.abs(s - c)) / 0.007, 0, 1); r = np.maximum(r, 1 + up * k); m = np.maximum(m, (k > 0).astype(float))
    return r * R, m

def sweep(P, T, s, rad, iron, box, tex_s=None, px=PX, ss=SS, keep=None):
    """box (x0,y0,x1,y1) cells -> dict of supersampled maps"""
    K = px * ss; x0, y0, x1, y1 = box; W, H = round((x1 - x0) * K), round((y1 - y0) * K)
    zb = np.full((H, W), -1e9, np.float32); idx = np.full((H, W), -1, np.int32); nx = np.zeros((H, W), np.float32); ny = nx.copy()
    for i in range(len(P)):
        if keep is not None and not keep[i]: continue
        cx, cy, r = (P[i, 0] - x0) * K, (y1 - P[i, 1]) * K, rad[i] * K
        a0, a1, b0, b1 = max(0, int(cx - r)), min(W, int(cx + r) + 2), max(0, int(cy - r)), min(H, int(cy + r) + 2)
        if a0 >= a1 or b0 >= b1: continue
        dx = (np.arange(a0, a1) + .5 - cx) / r; dy = (cy - np.arange(b0, b1) - .5) / r
        q = 1 - dx[None] ** 2 - dy[:, None] ** 2; ok = q > 0
        z = P[i, 2] + rad[i] * np.sqrt(np.clip(q, 0, None)); w = ok & (z > zb[b0:b1, a0:a1] + 1e-7)
        zb[b0:b1, a0:a1][w] = z[w]; idx[b0:b1, a0:a1][w] = i
        nx[b0:b1, a0:a1][w] = np.broadcast_to(dx[None], w.shape)[w]; ny[b0:b1, a0:a1][w] = np.broadcast_to(dy[:, None], w.shape)[w]
    return dict(idx=idx, nx=nx, ny=ny, z=zb, K=K, ss=ss, origin=(x0, y1))

def shade(m, P, T, s, iron, tex_s, spec=0.30):
    hit = m["idx"] >= 0; i = m["idx"][hit]; n = np.stack([m["nx"][hit], m["ny"][hit]], 1)
    nz = np.sqrt(np.clip(1 - (n ** 2).sum(1), 0, 1)); n = np.concatenate([n, nz[:, None]], 1)
    t = T[i]; n = n - (n * t).sum(1, keepdims=True) * t; n /= np.linalg.norm(n, axis=1, keepdims=True)
    b = np.stack([-t[:, 1], t[:, 0]], 1); b /= np.linalg.norm(b, axis=1, keepdims=True) + 1e-9     # left of travel, on screen
    v = (n[:, :2] * b).sum(1); flat = np.concatenate([b * v[:, None], np.sqrt(np.clip(1 - v ** 2, 0, 1))[:, None]], 1)
    row = np.clip((0.5 - v / 2) * 36, 0, 35.99).astype(int); col = np.floor(tex_s[i] * 264).astype(int) % 264
    # Give every supersample of a flat copper pixel the same texture lookup.
    level = (t[:, 2] == 0) & (iron[i] == 0)
    if np.any(level):
        py, px = np.nonzero(hit)
        ss = m["ss"]
        x0, y1 = m["origin"]
        x = x0 + (px[level] // ss + .5) * ss / m["K"]
        y = y1 - (py[level] // ss + .5) * ss / m["K"]
        delta = np.stack([x, y], 1) - P[i[level], :2]
        across = (delta * b[level]).sum(1) / R
        along = (delta * t[level, :2]).sum(1)
        row[level] = np.clip((.5 - across / 2) * 36, 0, 35.99).astype(int)
        col[level] = np.floor((tex_s[i[level]] + along) * PX).astype(int) % PX
    c = TILE[row, col].copy()
    fe = iron[i] > 0; c[fe] = IRON * (LUM[row[fe]] ** 0.8)[:, None] * 1.35
    k = lit(n) / lit(flat)
    h = np.array([-0.22, 0.30, 0.93]); h /= np.linalg.norm(h)
    sp = spec * (np.clip((n * h).sum(1), 0, 1) ** 26 - np.clip((flat * h).sum(1), 0, 1) ** 26)
    c = c * k[:, None] + 255 * np.clip(sp, 0, 1)[:, None] * np.array([1, .85, .68])
    out = np.zeros(hit.shape + (4,), np.float32); out[hit, :3] = np.clip(c, 0, 255); out[hit, 3] = 255
    return out

def down(a, ss=SS):
    H, W = a.shape[0] // ss, a.shape[1] // ss; a = a[:H * ss, :W * ss].reshape(H, ss, W, ss, 4)
    al = a[..., 3:].sum((1, 3)); rgb = (a[..., :3] * a[..., 3:]).sum((1, 3)) / np.maximum(al, 1e-6)
    return np.concatenate([rgb, al / ss / ss], -1)
def img(a): return Image.fromarray(np.clip(a + .5, 0, 255).astype(np.uint8), "RGBA")

def edge_line(a, ss=SS, w=2.0, dark=0.45):
    """the shipped 2 px dark rim, also where a bend ends the outline"""
    from numpy.lib.stride_tricks import sliding_window_view as sw
    al = a[..., 3] > 0; k = int(w * ss); m = Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(2 * k // 2 * 2 + 1))
    e = al & (np.asarray(m) == 0); return e

def assembly(wall, n, bank=.5, floor=.6, fit="iron", box=None, px=PX, ss=SS, squash=0.55):
    D = depth3d(n); P, T, s, d, names = path(wall, D, bank, floor); nm = np.array(names)
    b = BEND * math.pi / 2; s0 = OFF - BEND; run = max(0, D - 2 * BEND)
    marks = {"iron": [s0 - .02, s0 + b + run + b + .02], "none": [], "all": [s0 - .02, s0 + b + .03, s0 + b + run - .03, s0 + 2 * b + run + .02]}[fit]
    rad, iron = beads(s, marks)
    tex = s.copy(); w = nm == "wall"; ds = np.diff(s, prepend=s[0]); ds[w] *= squash; tex = np.cumsum(ds) - bank
    keep = None
    if wall == "S": keep = d < BEND * 1.02
    if box is None: box = (P[:, 0].min() - .2, P[:, 1].min() - .2, P[:, 0].max() + .2, P[:, 1].max() + .2)
    m = sweep(P, T, s, rad, iron, box, px=px, ss=ss, keep=keep)
    a = shade(m, P, T, s, iron, tex)
    return a, m, box, (P, T, s, d, nm)
if __name__ == "__main__":
    import sys
    S = Image.new("RGB", (4 * 420, 3 * 420), (104, 86, 70))
    for j, fit in enumerate(("none", "iron", "all")):
        for i, w in enumerate("WENS"):
            bx = {"W": (-.5, -.7, .9, .3), "E": (-.9, -.7, .5, .3), "N": (-.5, -.95, .5, .45), "S": (-.5, -.5, .5, .5)}[w]
            a, *_ = assembly(w, 4, fit=fit, box=bx); im = img(down(a)); S.paste(im, (i * 420 + 5, j * 420 + 5), im)
    S.save(WORK + "a.png")
