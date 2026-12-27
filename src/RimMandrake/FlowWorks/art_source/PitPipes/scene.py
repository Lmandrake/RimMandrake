"""scene.py: pits with pipes, drawn only from the pieces (NEW) or by the rules of FlowWorks 0.4.2 (TODAY), in the look that PITPIPES_LOOK names. px = 264 a cell."""
import os, sys, json, math
from functools import lru_cache
import numpy as np
from PIL import Image, ImageFilter
from pipe3d import LOOK, atlas, home, TILE, TEX, OFF, BEND, KN, KS, Hd, Wd, depth3d, PX, R
import pit
P = os.environ.get("PIECES", home("pieces")); W0 = .20
def sp(n): return np.asarray(Image.open(os.path.join(P, n + ".png")).convert("RGBA")).astype(np.float32)
@lru_cache(maxsize=1)
def piece_sizes():
    with open(os.path.join(P, "sizes.json")) as src:
        return json.load(src)
ATLAS = atlas()
def tile(mask):
    x, y = mask % 4, mask // 4; return np.asarray(ATLAS.crop((x * 352 + 44, (3 - y) * 352 + 44, x * 352 + 308, (3 - y) * 352 + 308))).astype(np.float32)
HUB = 52 if LOOK == "Scrapper" else 72        # px from the middle to where the shipped cross and tee are the plain pipe again
def foot_dark(d): return 0 if d <= 0 else (.35 + .15 * d if d <= 3 else min(.95, .80 + .0375 * math.log2(d - 2)))
def tone(h):
    if h <= 0: return 1.
    lo = int(h); g = lambda q: 1 - .5 * foot_dark(q); return g(lo) + (g(lo + 1) - g(lo)) * (h - lo)
class Board:
    def __init__(s, cols, rows, base): s.c, s.r, s.a = cols, rows, base.astype(np.float32)
    def put(s, im, x, z):                       # top-left corner at cell point (x, z)
        pit.over(s.a, im, round(x * PX), round((s.r - z) * PX))
    def t(s, im, k):                            # tone: one number, or an array over the rows / columns
        q = im.copy(); q[..., :3] = q[..., :3] * k; return q
    def rot(s, im, x, z, ang):                  # strip whose left end's middle lies at (x, z), running at ang (deg, screen up positive)
        pad = 8; L = im.shape[1]; h = im.shape[0]; N = 2 * (L + h) + 2 * pad; cv = np.zeros((N, N, 4), np.uint8); c = N // 2
        cv[c - h // 2:c - h // 2 + h, c:c + L] = np.clip(im, 0, 255); q = Image.fromarray(cv, "RGBA")
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang)); fx, fy = x * PX, (s.r - z) * PX; ix, iy = math.floor(fx), math.floor(fy); dx, dy = fx - ix, fy - iy
        cc = c - (h % 2 == 0) * 0.0
        A = (ca, -sa, c - ca * (c + dx) + sa * (c + dy), sa, ca, cc - sa * (c + dx) - ca * (c + dy))
        pm = np.asarray(q).astype(np.float32); pm[..., :3] *= pm[..., 3:] / 255; o = []
        for k in range(4): o.append(np.asarray(Image.fromarray(pm[..., k], "F").transform((N, N), Image.AFFINE, A, Image.BICUBIC)))
        o = np.stack(o, 2); a = np.clip(o[..., 3:], 0, 255); o = np.dstack([np.clip(o[..., :3] / np.maximum(a / 255, 1e-3), 0, 255), a])
        pit.over(s.a, o, ix - c, iy - c)
    def straight(s, x0, z0, x1, z1, k=1.0, var=0):     # level run, axis aligned; k tone
        t = tile(10) if abs(z1 - z0) < 1e-6 else tile(5)
        if abs(z1 - z0) < 1e-6:
            a, b = round(min(x0, x1) * PX), round(max(x0, x1) * PX); col = np.arange(a, b) % PX; q = t[114:150][:, col]; s.put(s.t(q, k), a / PX, z0 + 18 / PX)
        else:
            a, b = round(min(z0, z1) * PX), round(max(z0, z1) * PX); row = (-np.arange(a, b)[::-1] - 1) % PX; q = t[row][:, 114:150]; s.put(s.t(q, k), x0 - 18 / PX, b / PX)
    def floor(s, x0, z0, x1, z1, k):            # a run on the pit floor: its soft shade, then the shipped straight
        a = sp("floor_shade"); e, f = .10, .14          # it runs e past each end, and fades out over f
        def strip(L): w = round((L + 2 * e) * PX); q = a[:, np.arange(w) % PX].copy(); t = (np.arange(w) + .5) / PX; t = np.clip(np.minimum(t, w / PX - t) / f, 0, 1); q[..., 3] *= (t * t * (3 - 2 * t))[None]; return q
        if abs(z1 - z0) < 1e-6: s.put(strip(abs(x1 - x0)), min(x0, x1) - e, z0 + .2 - .04)
        else: s.put(np.rot90(strip(abs(z1 - z0))), x0 - .2 + .04, max(z0, z1) + e)
        s.straight(x0, z0, x1, z1, k)
    def hub(s, x, z, mask=15, k=1.0):
        h = HUB; t = tile(mask)[132 - h:132 + h, 132 - h:132 + h]; s.put(s.t(t, k), x - h / PX, z + h / PX)
    def image(s): return Image.fromarray(np.clip(s.a + .5, 0, 255).astype(np.uint8))

# --------------------------------------------------------------- NEW: one wall crossing from the pieces
def drop_new(n): return KS[1] * depth3d(n)
def side(b, x, z, n, east=False, top=0.0, draw=True):
    """rim at (x, z); the pipe comes from the bank and goes down the wall into the pit. east: the pit's east wall. Returns the floor run's (x, z)."""
    D = depth3d(n); f = -1 if east else 1; fl = (lambda a: a[:, ::-1]) if east else (lambda a: a)
    info = piece_sizes()["side"]
    ex, ez = info["rim"]["leaves_at"]; u = info["slope"]; L = math.hypot(*KS) * (D - 2 * BEND); fx, fz = ex + u[0] * L, ez + u[1] * L; ov = .02
    lx, lz = info["foot"]["leaves_from_enter"]; out = (x + f * (fx + lx), z + fz + lz)
    if not draw: return out
    d1 = BEND / D * n; g = lambda q: tone(top + q * (1 - 0)); ang = math.degrees(math.atan2(u[1], u[0])); ang = 180 - ang if east else ang
    def strip(nm, ov):
        r = sp(nm); w = round((L + 2 * ov) * PX); reps = -(-w // r.shape[1]); r = np.concatenate([r if i % 2 == 0 else r[:, ::-1] for i in range(reps)], 1)[:, :w]
        k = np.interp((np.arange(w) + .5) / PX - ov, [0, max(L, 1e-3)], [0, 1]); r[..., :3] *= np.array([g(d1 + q * (n - 2 * d1)) for q in k])[None, :, None]; 
        if "shade" in nm: q = (np.arange(w) + .5) / PX; r[..., 3] *= np.minimum(np.clip(q / .12, 0, 1), np.clip((w / PX - q) / .12, 0, 1))[None]
        return r[::-1] if east else r
    def spr(nm, k0, k1, x0, x1):
        a = sp(nm); W = a.shape[1]; k = np.interp((np.arange(W) + .5) / PX, [x0, x1], [0, 1]); a[..., :3] *= np.array([g(k0 + q * (k1 - k0)) for q in k])[None, :, None]; return a
    def at(nm, a, dx, dz): b.put(fl(a), x + dx if not east else x - dx - a.shape[1] / PX, z + dz)
    for sh, ov in (("_shade", .06), ("", .01)):
        b.rot(strip("run_side" + sh, ov), x + f * (ex - u[0] * ov), z + ez - u[1] * ov, ang)
        at("f", spr("foot_side" + sh, n - d1, n, .15, .28), fx - .15, fz + .25)
        at("r", spr("rim_side" + sh, 0, d1, .15, .27), -.1, .15)
    return out
def far(b, x, z, n, draw=True):
    """rim at (x, z); down the far wall, whose drawn height is Hd(n). Returns the z where the floor run starts."""
    D = Hd(n) / KN; I = piece_sizes()["far"]; L = KN * (D - 2 * BEND); d1 = BEND / D * n; zr = z - I["rim_len"]; ov = .01
    if not draw: return zr - L - I["foot_len"]
    def ver(a, z0):                              # tone each row by its depth on the wall
        q = z0 - (np.arange(a.shape[0]) + .5) / PX; dd = np.interp(-q, [-z, -zr, -(zr - L), -(zr - L - I["foot_len"])], [0, d1, n - d1, n]); a[..., :3] *= np.array([tone(v) for v in dd])[:, None, None]; return a
    for sh in ("_shade", ""):
        o = .06 if sh else ov; h = round((L + 2 * o) * PX); r = sp("run_far" + sh)
        if sh: r[..., 3] = r[r.shape[0] // 3:2 * r.shape[0] // 3, :, 3].mean(0)[None]
        reps = -(-h // r.shape[0]); r = np.concatenate([r if i % 2 == 0 else r[::-1] for i in range(reps)], 0)[:h]
        if sh: q = (np.arange(h) + .5) / PX; r[..., 3] *= np.minimum(np.clip(q / .12, 0, 1), np.clip((h / PX - q) / .12, 0, 1))[:, None]
        b.put(ver(r, zr + o), x - W0, zr + o); e = .1
        b.put(ver(sp("rim_far" + sh), z + e), x - W0, z + e); b.put(ver(sp("foot_far" + sh), zr - L + e), x - W0, zr - L + e)
    return zr - L - I["foot_len"]
def near_shade(b, x, z): a = sp("lip_near_shade"); b.put(a, x - W0, z + a.shape[0] / PX)
def near(b, x, z): b.put(sp("lip_near"), x - W0, z + piece_sizes()["near"]["top_above_edge"])

def pit_base(n, gname, cols=5, rows=5, hole=(1, 1, 3, 3), tint=(1, 1, 1), bright=1.0):
    G = [[0] * cols for _ in range(rows)]; x0, z0, w, h = hole
    for r in range(rows - z0 - h, rows - z0):
        for c in range(x0, x0 + w): G[r][c] = n
    a = pit.pit(G, pit.ground(gname, cols, rows, PX, tint, None, bright), PX)
    H, W = Hd(n), Wd(n); X = (np.arange(cols * PX) + .5) / PX - x0; Y = (rows - z0) - (rows - (np.arange(rows * PX) + .5) / PX) ; Y = (np.arange(rows * PX) + .5) / PX - (rows - z0 - h)
    X, Y = np.meshgrid(X, Y); ins = (X > 0) & (X < w) & (Y > 0) & (Y < h); lw = np.where(Y < H, W * Y / H, W); k = np.ones(X.shape, np.float32)
    fw = ins & (X < lw); fe = ins & (w - X < lw); fn = ins & (Y < H) & ~fw & ~fe; fl = ins & ~fw & ~fe & ~fn
    k[fn] = 1 - .30 * (Y[fn] / H); k[fw] = 1 - .30 * (X[fw] / np.maximum(lw[fw], 1e-3)); k[fe] = 1 - .30 * ((w - X[fe]) / np.maximum(lw[fe], 1e-3))
    s = .12 * min(1, (n / 4) ** .5) * 3; k[fl] = 1 - .22 * np.maximum(np.clip(1 - (Y[fl] - H) / s, 0, 1), np.clip(1 - (X[fl] - W) / s, 0, 1))
    return a * k[..., None]
def new_scene(n, gname, **kw):
    b = Board(5, 5, pit_base(n, gname, **kw)); c = 2.5; k = tone(n); zf = c - drop_new(n)
    b.straight(0, c, 1, c); b.straight(4, c, 5, c); b.straight(c, 4, c, 5); b.straight(c, 0, c, 1)
    b.floor(c, 1.14, c, zf, k); b.straight(c, 1, c, 1.14, k); near_shade(b, c, 1); 
    xw, xe, zn = side(b, 1, c, n, draw=False)[0], side(b, 4, c, n, True, draw=False)[0], far(b, c, 4, n, draw=False)
    b.floor(xw, zf, xe, zf, k); b.floor(c, zn, c, zf, k); side(b, 1, c, n); side(b, 4, c, n, True); far(b, c, 4, n); near(b, c, 1); b.hub(c, zf, k=k); return b
# --------------------------------------------------------------- TODAY, by FlowWorks 0.4.2 (RM_PipeAtPitMath.CellStrokes / CellFittings, RM_PipeAtPitDraw)
SIDE = [0, .06, .11, .17, .23, .29]; NORTH = [0, .12, .23, .35, .50, .62]
def today_band(b, t, x, z, ln, girth, ew, kk):
    q = Image.fromarray(t[100:164, :24].astype(np.uint8), "RGBA").resize((max(1, round(ln * PX)), round(girth * PX)), Image.LANCZOS)
    if not ew: q = q.transpose(Image.ROTATE_90)
    q = np.asarray(q).astype(np.float32); b.put(b.t(q, kk), x - q.shape[1] / 2 / PX, z + q.shape[0] / 2 / PX)

def today_side_crossing(b, west, east, z, n):
    sd = SIDE[min(n, 5)]
    dr = min(.42, .2 + .04 * n)
    k = tone(n)
    zf = z - dr
    t = tile(10)
    def strip(x0, z0, x1, z1, kk):
        L = math.hypot(x1 - x0, z1 - z0); w = max(1, round(L * PX)); b.rot(b.t(t[114:150][:, np.arange(w) % PX], kk), x0, z0, math.degrees(math.atan2(z1 - z0, x1 - x0)))
    b.straight(west + sd, zf, east - sd, zf, k)
    for i in range(3):
        f0, f1 = i / 3, (i + 1) / 3
        kk = tone(n * (f0 + f1) / 2)
        strip(west + sd * f0, z - dr * f0, west + sd * f1, z - dr * f1, kk)
        strip(east - sd * f0, z - dr * f0, east - sd * f1, z - dr * f1, kk)
    for x, direction in ((west, 1), (east, -1)):
        today_band(b, t, x, z, .13, .24 * 1.7, True, .84)
        today_band(b, t, x + direction * sd, zf, .13, .24 * 1.7, True, .84 * k)
        count = 2 if math.hypot(sd, dr) >= .32 else 1
        for i in range(1, count + 1):
            f = i / (count + 1)
            today_band(b, t, x + direction * sd * f, z - dr * f,
                       .055, .24 * 2.6, False, .42 * tone(n * f))

def today_scene(n, gname, **kw):
    b = Board(5, 5, pit_base(n, gname, **kw)); c = 2.5; nf = max(NORTH[min(n, 5)], Hd(n) if n > 5 else 0); dr = min(.42, .2 + .04 * n)
    k = tone(n); zf = c - dr; t = tile(10)
    b.straight(0, c, 1, c); b.straight(4, c, 5, c); b.straight(c, 4, c, 5); b.straight(c, 0, c, 1)
    gap = min(.6, max(.3, nf)); b.straight(c, 1 + gap, c, zf, k)
    for i, q in enumerate((.62, .38, .2)): r = gap * .6 / 3; b.straight(c, 1 + gap - r * (i + 1), c, 1 + gap - r * i, k * q)
    b.straight(c, 4 - nf - dr, c, zf, k); today_side_crossing(b, 1, 4, c, n)
    for i in range(3):
        f0, f1 = i / 3, (i + 1) / 3; kk = tone(n * (f0 + f1) / 2)
        b.straight(c, 4 - (nf + dr) * f0, c, 4 - (nf + dr) * f1, kk)
    G = .24; NS = (.169, G * 1.7 * 1.35); B = (.055, G * 2.6)
    today_band(b, t, c, 4, *NS, False, .84); today_band(b, t, c, 4 - nf - dr, *NS, False, .84 * k); today_band(b, t, c, 1, *NS, False, .84)
    for i in (1, 2): f = i / 3; today_band(b, t, c, 4 - (nf + dr) * f, *B, False, .42 * tone(n * f))
    today_band(b, t, c, zf, .09, G * .95, True, .84 * k); return b
def into_ground(b, d, x, z, new):
    """the pipe that goes into the ground in cell (x, z), coming from the side d"""
    if new: return b.put(sp("ground_" + d), x, z + 1)
    im = Image.open(TEX + "Pipe/" + LOOK + "/BuriedPipe_Collar.png").convert("RGBA").resize((PX, PX), Image.LANCZOS)
    b.put(np.asarray({"W": im, "E": im.transpose(Image.FLIP_LEFT_RIGHT), "N": im.rotate(-90), "S": im.rotate(90)}[d]).astype(np.float32), x, z + 1)
def ground_scene(gname, new):
    """a pipe goes into the ground from each side"""
    b = Board(4, 4, pit.ground(gname, 4, 4, PX)); b.straight(0, 1.5, 1, 1.5); b.straight(3, 2.5, 4, 2.5); b.straight(1.5, 3, 1.5, 4); b.straight(2.5, 0, 2.5, 1)
    for d, x, z in (("W", 1, 1), ("E", 2, 2), ("N", 1, 2), ("S", 2, 1)): into_ground(b, d, x, z, new)
    return b
if __name__ == "__main__":
    n, g, kind, out = int(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
    (ground_scene(g, kind == "new") if n == 0 else (new_scene if kind == "new" else today_scene)(n, g)).image().save(out)      # depth 0: into the ground
