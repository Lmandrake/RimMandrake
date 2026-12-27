"""pipe3d.py: a pipe over the rim of a pit, built in 3D and seen through FlowWorks' own pit camera.
PITPIPES_LOOK names the look: Scrapper (copper, the default), Industrial, Modern or Futuristic.

The tube is a swept sphere along a 3D centre line (ground run, round elbow, wall run, round elbow, floor run), z-buffered,
so the outline of every bend is the true one. The colour of each point is the SHIPPED straight tile
(copper: Pipe/Scrapper/UniversalPipe_Straights.png; the others: their atlas) read at the same place across the tube, times how the light falls on the tube
there against how it falls on a tube that lies flat. So a flat end is the shipped pipe to the pixel; no picture is squeezed.
Units: cells. x east, y north (up the screen). (0,0) is where the pipe's axis crosses the rim."""
import math, os
import numpy as np
from PIL import Image, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); WORK = os.environ.get("PITPIPES_WORK", os.path.join(HERE, "work")) + "/"; os.makedirs(WORK, exist_ok=True)      # pictures to look at
MOD = os.environ.get("FW_MOD", os.path.dirname(os.path.dirname(HERE)))
TEX = MOD + "/Textures/RimMandrake/FlowWorks/"
LOOKS = ("Scrapper", "Industrial", "Modern", "Futuristic"); LOOK = os.environ.get("PITPIPES_LOOK", "Scrapper"); COPPER = LOOK == "Scrapper"
if LOOK not in LOOKS: raise SystemExit(f"PITPIPES_LOOK={LOOK}: no such look; one of {', '.join(LOOKS)}")
def home(folder): return os.path.join(HERE, folder, "" if COPPER else LOOK + "/")      # copper lies in the folder itself, each other look in its own
PX = 264                       # every piece: 264 px a cell (the copper atlas has that; the other atlases have 132 and are enlarged)
SS = 3
R = 18 / 264                   # the shipped pipe's half width
BEND = 0.14                    # radius of an elbow's centre line
OFF = 0.10                     # the axis stands this far off the wall
KN = 0.43                      # far/near wall: screen fall for 1 cell of depth
KS = (0.20, 0.25)              # side wall: screen (in, down) for 1 cell of depth
def Hd(n): return 0.72 * (1 - math.exp(-0.21 * n)) + (0.2 * (1 - math.exp(-(n - 8) / 6)) if n > 8 else 0)
def Wd(n): return 0.34 * (1 - math.exp(-0.21 * n))
def depth3d(n): return Wd(n) / KS[0]      # true length of the wall, cells
def atlas():
    """the look's shipped atlas as RGBA at 264 px a cell; enlarged in premultiplied colour, so no dark rim comes in"""
    im = Image.open(TEX + f"Pipe/{LOOK}/UniversalPipe_Atlas.png").convert("RGBA")
    if im.width == 1408: return im
    a = np.asarray(im).astype(np.float32); a[..., :3] *= a[..., 3:] / 255
    a = np.stack([np.asarray(Image.fromarray(a[..., c], "F").resize((1408, 1408), Image.BILINEAR)) for c in range(4)], 2)
    a[..., :3] /= np.maximum(a[..., 3:] / 255, 1e-3); return Image.fromarray(np.clip(a + .5, 0, 255).astype(np.uint8), "RGBA")
def straight_tile():
    """36 x 264 RGB, the east-west straight"""
    if COPPER: return np.asarray(Image.open(TEX + "Pipe/Scrapper/UniversalPipe_Straights.png").convert("RGB")).astype(np.float32)[44 + 114:44 + 150, 44:308]
    t = np.asarray(Image.open(TEX + f"Pipe/{LOOK}/UniversalPipe_Atlas.png").convert("RGBA")).astype(np.float32); k = t.shape[1] // 4; m = k // 8; t = t[k + m:2 * k - m, 2 * k + m:3 * k - m]
    on = np.nonzero(t[..., 3].min(1) > 250)[0]; girth = len(on) / t.shape[1]
    if abs(girth - 36 / 264) > 1e-6: raise SystemExit(f"{LOOK}: the shipped pipe is {girth:.4f} cell thick; these tools draw {36 / 264:.4f}")
    return np.stack([np.asarray(Image.fromarray(t[on[0]:on[-1] + 1, :, c], "F").resize((264, 36), Image.BILINEAR)) for c in range(3)], 2)
TILE = straight_tile()
SHEEN = np.array([1, .85, .68]) if COPPER else np.array([1, 1, 1])
IRON = np.array([104, 92, 82], np.float32)
PROF = TILE.mean(1) if COPPER else np.concatenate([TILE[:, :24], TILE[:, -24:]], 1).mean(1); LUM = PROF.mean(1) / PROF.mean(1).max()
LIGHT = np.array([-0.36, 0.36, 0.86]); LIGHT = LIGHT / np.linalg.norm(LIGHT)
def lit(n): return 0.50 + 0.50 * np.clip((n * LIGHT).sum(-1), 0, None)

def round_bends(x, y, xe, ye):
    """side wall, seen on the screen: each bend as an arc of a circle between the same two ends, .03 cell longer at each: within the soft end. The 3D curve turns most of its way in a few
    pixels, and the inner edge of the pipe then folds into a corner, which a clean pipe shows and mottled copper hides."""
    a = math.atan2(KS[1], KS[0]); t = KS[1] * BEND / math.sin(a) + .03; rad = t / math.tan(a / 2)
    def top(q): return np.where(q < -t, 0, rad - np.sqrt(np.clip(rad ** 2 - np.clip(q + t, 0, rad * math.sin(a)) ** 2, 0, None)))     # drop below the level line; q from the corner of the two lines
    c0 = OFF; c1 = xe - BEND; hi = x < c0 + t * math.cos(a); lo = x > c1 - t * math.cos(a)
    return np.where(hi, -top(x - c0), np.where(lo, ye + top(-(x - c1)), y))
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
    if wall in "WE" and not COPPER: f = 1 if wall == "W" else -1; y = round_bends(f * x, y, o + b + KS[0] * D, -KS[1] * D)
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
    return dict(keep=keep, idx=idx, nx=nx, ny=ny, z=zb, K=K, ss=ss, origin=(x0, y1))

def soft_texel(v, s):
    """the tile between its pixels; s None: the mean across the pipe, with no mark along it"""
    r = np.clip((.5 - v / 2) * 36 - .5, 0, 35); r0 = np.minimum(r.astype(int), 34); f = (r - r0)[:, None]
    if s is None: return PROF[r0] * (1 - f) + PROF[r0 + 1] * f
    c = (s * 264 - .5) % 264; c0 = c.astype(int) % 264; g = (c - np.floor(c))[:, None]; c1 = (c0 + 1) % 264
    return (TILE[r0, c0] * (1 - f) + TILE[r0 + 1, c0] * f) * (1 - g) + (TILE[r0, c1] * (1 - f) + TILE[r0 + 1, c1] * f) * g
def nearest(q, Q):
    """distance to and index of the nearest line sample, by every fourth sample (0.0064 cell apart: far below a pixel's width across the pipe)"""
    c = np.unique(np.r_[np.arange(0, len(Q), 4), len(Q) - 1]); C = Q[c].astype(np.float32); d = np.empty(len(q), np.float32); i = np.empty(len(q), int)
    for a in range(0, len(q), 20000):
        b = q[a:a + 20000].astype(np.float32); e = (b[:, :1] - C[None, :, 0]) ** 2 + (b[:, 1:] - C[None, :, 1]) ** 2; j = e.argmin(1); i[a:a + 20000] = c[j]; d[a:a + 20000] = np.sqrt(e[np.arange(len(b)), j])
    return d, i
def stroke(m, P, T, s):
    """for each drawn point: its place across the pipe as it lies on the screen (-1..1), its place along it, its distance from the outline
    in half widths. A line painted on the pipe (the Futuristic stripe) then follows the bend; read off the 3D surface it makes a hook there."""
    k = np.arange(len(P)) if m["keep"] is None else np.nonzero(m["keep"])[0]; Q = P[k, :2]; t = np.gradient(Q, axis=0); L = np.linalg.norm(t, axis=1, keepdims=True)
    t = np.where(L > 1e-7, t / np.maximum(L, 1e-7), [0, 1]); py, px = np.nonzero(m["idx"] >= 0); x0, y1 = m["origin"]
    q = np.stack([x0 + (px + .5) / m["K"], y1 - (py + .5) / m["K"]], 1); d, i = nearest(q, Q); e = q - Q[i]
    return np.clip((e * np.stack([-t[i, 1], t[i, 0]], 1)).sum(1) / R, -1, 1), s[k][i], np.clip(1 - d / R, 0, 1)
def unlit(m, P, T, s, plain=False):
    """the pipe's own colour at each drawn point, before the light of the bend; the round end carries the outline too"""
    v, a, rim = stroke(m, P, T, s); c = soft_texel(v, None if plain else a); w = np.clip(1 - rim * 18 / 2, 0, 1)[:, None]
    return c * (1 - w) + np.minimum(c, PROF[0]) * w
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
    c = TILE[row, col].copy() if COPPER else unlit(m, P, T, tex_s)
    fe = iron[i] > 0; c[fe] = IRON * (LUM[row[fe]] ** 0.8)[:, None] * 1.35
    k = lit(n) / lit(flat)
    h = np.array([-0.22, 0.30, 0.93]); h /= np.linalg.norm(h)
    sp = spec * (np.clip((n * h).sum(1), 0, 1) ** 26 - np.clip((flat * h).sum(1), 0, 1) ** 26)
    c = c * k[:, None] + 255 * np.clip(sp, 0, 1)[:, None] * SHEEN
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
