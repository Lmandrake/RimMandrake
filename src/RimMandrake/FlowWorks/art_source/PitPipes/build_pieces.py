"""cut the painted sheet into game pieces at the shipped density (264 px a cell), with the true light of the 3D model put back"""
import json, os
from shape_sheet import *
from pipe3d import HERE, WORK, COPPER, home, stroke, unlit
from PIL import ImageDraw
OUT = os.environ.get("PIECES", home("pieces")); os.makedirs(OUT, exist_ok=True)
SHEETIMG = np.asarray(Image.open(home("paint") + "painted_sheet.png").convert("RGBA")).astype(np.float32)
SHIFT = BEND - OFF             # the pieces start where the bend starts: the bank square keeps its own tile up to the rim
def gb(a, r):
    """Gaussian blur of a float map"""
    n = max(1, int(r * 3 + .5)); k = np.exp(-.5 * (np.arange(-n, n + 1) / r) ** 2); k /= k.sum(); a = np.asarray(a, np.float64)
    for ax in (0, 1):
        q = np.pad(a, [(n, n) if i == ax else (0, 0) for i in (0, 1)], mode="edge"); o = np.zeros_like(a)
        for j, w in enumerate(k): o += w * (q[j:j + a.shape[0]] if ax == 0 else q[:, j:j + a.shape[1]])
        a = o
    return a.astype(np.float32)
def wear(c, al, base, v):
    """what the painter put on the pipe, as a factor near 1: the paint against its own neighbourhood. The colour, the outline and the lines
    along the pipe come from the shipped tile, so the painter's drift in colour or place never reaches the game. v: the place across the pipe
    (0..35); what the paint does all along the pipe at one v is the painter's own line, not wear, and is taken out."""
    w = np.clip(c[..., 3] / 255, 0, 1) * (al > 200); q = c[..., :3].mean(2); lo = base.mean(2)
    q = np.where(w > .5, (q + 12) / (lo + 12), 1.); f = q / np.maximum(broad(q * w, .035 * Z) / np.maximum(broad(w, .035 * Z), 1e-3), 1e-3)
    ok = w > .5; line = np.array([np.median(f[ok & (v == j)]) if (ok & (v == j)).any() else 1. for j in range(36)])
    calm = 1 / (1 + (gb(np.abs(np.gradient(PROF.mean(1)))[:, None], 1.2)[:, 0] / 5) ** 2)       # little wear beside a sharp line: it would double it
    return np.where(ok, 1 + (np.clip(f / line[v], .88, 1.12) - 1) * calm[v], 1.)
def broad(a, r):
    """gb for a wide radius: worked at a quarter of the size, which it cannot be told from"""
    H, W = a.shape; h, w = -(-H // 4) * 4, -(-W // 4) * 4; q = np.pad(a, ((0, h - H), (0, w - W)), mode="edge").reshape(h // 4, 4, w // 4, 4).mean((1, 3))
    return np.asarray(Image.fromarray(gb(q, r / 4), "F").resize((w, h), Image.BILINEAR))[:H, :W]
def piece(name, gp=1.0):
    """painted RGBA at Z px a cell inside the TRUE outline, relit; with box"""
    kind, w, n, bx, at = SHEET[name]
    if kind == "pit": a, m, box, (P, T, s, d, nm) = assembly(w, n, bank=.6, floor=.8, fit="none", box=bx, px=Z, ss=2)
    else:
        a, m, d = ground(w, bx, Z, 2); P, T, s, d = ground_path(w, .30)
    al = down(a, 2)[..., 3]
    # light ratio per pixel
    hit = m["idx"] >= 0; i = m["idx"][hit]; n3 = np.stack([m["nx"][hit], m["ny"][hit]], 1)
    n3 = np.concatenate([n3, np.sqrt(np.clip(1 - (n3 ** 2).sum(1), 0, 1))[:, None]], 1); t = T[i]
    n3 = n3 - (n3 * t).sum(1, keepdims=True) * t; n3 /= np.linalg.norm(n3, axis=1, keepdims=True)
    b = np.stack([-t[:, 1], t[:, 0]], 1); b /= np.linalg.norm(b, axis=1, keepdims=True) + 1e-9; v = (n3[:, :2] * b).sum(1)
    fl = np.concatenate([b * v[:, None], np.sqrt(np.clip(1 - v ** 2, 0, 1))[:, None]], 1)
    k = np.ones(hit.shape, np.float32); k[hit] = (lit(n3) / lit(fl)) ** 1.0
    g = down(np.dstack([k * 100] * 3 + [hit * 255.]), 2)[..., 0] / 100
    g = np.where(al > 0, g, 1); g = gb(g, 4) ** gp
    H, W = al.shape; x, y = at; c = SHEETIMG[y:y + H, x:x + W].copy()
    if not COPPER:
        u = np.zeros(hit.shape + (4,), np.float32); u[hit, :3] = unlit(m, P, T, s, plain=True); u[hit, 3] = 255; base = down(u, 2)[..., :3]
        u[hit, 0] = (stroke(m, P, T, s)[0] + 1) * 18; v = np.clip(down(u, 2)[..., 0], 0, 35).astype(int)
        g = np.minimum(g, 1.0)         # a clean pipe shows a hot rim as a lamp
        if w in "NS": g = broad(g, 26) ** (.68 if kind == "pit" else 1)     # and each quick change of light as a ring
        elif kind == "pit": g = g ** .72                             # the slope is never darker than the floor below it
        g = np.where(al > 0, gb(g, 7), 1)
        return np.dstack([np.clip(base * (wear(c, al, base, v) * g)[..., None], 0, 255), al]), bx
    # paint out to the true edge: fill the few pixels the painter left empty from their neighbours
    pa = c[..., 3:] / 255; rgb = c[..., :3] * pa; wsum = pa.copy()
    for rr in (2, 5):
        im = [gb(q, rr) for q in (*np.moveaxis(rgb, 2, 0), pa[..., 0])]
        fillc = np.stack(im[:3], 2) / np.maximum(im[3], 1e-4)[..., None]; rgb = np.where(wsum < .6, fillc, rgb / np.maximum(wsum, 1e-4)); wsum = np.where(wsum < .6, (im[3] > 1e-3)[..., None], 1.); rgb = rgb * wsum
    out = np.dstack([np.clip(rgb * g[..., None], 0, 255), al]); return out, bx
def earth(C): return (C[..., 3] > 250) & (C[..., 0] > 1.45 * C[..., 2]) & (C[..., 0] > 60)
def hole_foot(C):
    """the row where the black hole ends, below the middle of the ring"""
    dark = (C[480:760, 560:670, :3].max(2) < 10).mean(1) > .5; return 480 + int(np.nonzero(dark)[0].max())
def collar():
    """the painted ground collar; the earth of each look takes the colour of the approved copper's earth, so all four sit in one ground"""
    read = lambda p: np.asarray(Image.open(p + "painted_ground_collar.png").convert("RGBA")).astype(np.float32); C = read(home("paint"))
    if COPPER: return C
    G = read(HERE + "/paint/"); far = np.hypot(*(np.indices(C.shape[:2]) - np.array([590, 617])[:, None, None]) / np.array([270, 345])[:, None, None]) > 1
    C = np.roll(C, hole_foot(G) - hole_foot(C), 0)          # the painter may set the ring a little lower: its hole goes where copper's is
    k = G[earth(G) & far, :3].mean(0) / C[earth(C) & far, :3].mean(0); w = gb(far.astype(np.float32), 6)[..., None]
    C[..., :3] = np.clip(C[..., :3] * (1 + (k - 1) * w), 0, 255); return C
def flat_tile(vertical, L, z=Z, off=0.0):
    t = Image.fromarray(TILE.astype(np.uint8)).resize((z, round(36 / 264 * z)), Image.LANCZOS); t = np.asarray(t).astype(np.float32)
    return t
def melt(p, bx, ends, L=.09):
    """at each flat end cross-fade into the shipped straight tile, so the join is the shipped pipe to the pixel"""
    t = flat_tile(False, 1); h = t.shape[0]; H, W = p.shape[:2]
    X = bx[0] + (np.arange(W) + .5) / Z; Y = bx[3] - (np.arange(H) + .5) / Z
    for axis, line, at, sg in ends:          # axis 'x': pipe runs along x at y=line, its cut end at x=at, the piece lies to sg of it
        if axis == "x":
            y0 = round((bx[3] - line) * Z - h / 2); w = np.clip(1 - sg * (X - at) / L, 0, 1) ** 1.2; col = np.floor(((X - at) % 1) * Z).astype(int) % Z
            q = t[:, col]; r = slice(max(0, y0), min(H, y0 + h)); q = q[r.start - y0:r.stop - y0]
            p[r, :, :3] = p[r, :, :3] * (1 - w[None, :, None]) + q * w[None, :, None]
        else:
            tv = np.rot90(t, 1); x0 = round((line - bx[0]) * Z - h / 2); w = np.clip(1 - sg * (Y - at) / L, 0, 1) ** 1.2; row = np.floor(((-(Y - at)) % 1) * Z).astype(int) % Z
            q = tv[row]; p[:, x0:x0 + h, :3] = p[:, x0:x0 + h, :3] * (1 - w[:, None, None]) + q * w[:, None, None]
    return p
def cut(p, bx, a, nrm, keep=None):
    """keep the half plane (q - a).nrm >= 0"""
    H, W = p.shape[:2]; X = bx[0] + (np.arange(W) + .5) / Z; Y = bx[3] - (np.arange(H) + .5) / Z
    s = (X[None] - a[0]) * nrm[0] + (Y[:, None] - a[1]) * nrm[1]; q = p.copy(); q[..., 3] *= np.clip(s * Z + .5, 0, 1); return q
WALL, TIP, NOSE = (.90, .42, .050) if COPPER else (.95, .52, .025)            # light of the pipe on the far wall; light of the near bend where it turns out of sight, and how round its shade is
BENDS = 1 if COPPER else .5     # how strongly the shoulder and the crease on the far wall are marked
FE = .06                        # every end of a bend fades out over this length, over the plain pipe drawn beneath it
def feather(p, bx, a, nrm):
    """alpha 0 at the line through a, 1 at FE inside (nrm points into the piece)"""
    X, Y = axes(p, bx); s = (X[None] - a[0]) * nrm[0] + (Y[:, None] - a[1]) * nrm[1]; q = p.copy(); t = np.clip(s / FE, 0, 1); q[..., 3] *= t * t * (3 - 2 * t); return q
def cross(p, bx, a, nrm):
    """shade pieces: 1 inside, 0 outside, linear over 2 FE about the line through a (the plain strip does the opposite)"""
    X, Y = axes(p, bx); s = (X[None] - a[0]) * nrm[0] + (Y[:, None] - a[1]) * nrm[1]; q = p.copy(); q[..., 3] *= np.clip(.5 + s / (2 * FE), 0, 1); return q
def fit(p, bx, dst, px=PX):
    """resample box bx (Z px/cell) onto the canvas dst (cells) at px"""
    W, H = round((dst[2] - dst[0]) * px), round((dst[3] - dst[1]) * px); k = Z / px
    pm = np.dstack([p[..., :3] * p[..., 3:] / 255, p[..., 3]]); o = []
    ax0, ay0 = (dst[0] - bx[0]) * Z, (bx[3] - dst[3]) * Z
    for c in range(4):
        im = Image.fromarray(gb(pm[..., c], k * .36), "F")
        o.append(np.asarray(im.transform((W, H), Image.AFFINE, (k, 0, ax0, 0, k, ay0), Image.BICUBIC)))
    o = np.stack(o, 2); a = np.clip(o[..., 3:], 0, 255); return np.dstack([np.clip(o[..., :3] / np.maximum(a / 255, 1e-3), 0, 255), a])
def shadow(p, r=.024, dx=.032, dy=-.042, al=.62):
    a = Image.fromarray(p[..., 3].astype(np.uint8)); a = np.asarray(a.filter(ImageFilter.GaussianBlur(r * PX))).astype(np.float32)
    a = np.roll(a, (round(-dy * PX), round(dx * PX)), (0, 1)); return a * al
def shad(p, dx, dy, ramp=None, r=.022, al=.60):
    """the soft shade a piece lays on the wall: black, alpha only, cut by the same planes as the piece"""
    a = gb(p[..., 3], r * Z); a = np.roll(a, (round(-dy * Z), round(dx * Z)), (0, 1)) * al
    if ramp is not None: a = a * ramp
    return np.dstack([np.zeros(p.shape[:2] + (3,), np.float32), a])
def grow(p, bx, g=.12):
    k = round(g * Z); return np.pad(p, ((k, k), (k, k), (0, 0))), (bx[0] - k / Z, bx[1] - k / Z, bx[2] + k / Z, bx[3] + k / Z)
def sm0(t): t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)
def axes(p, bx):
    H, W = p.shape[:2]; return bx[0] + (np.arange(W) + .5) / Z, bx[3] - (np.arange(H) + .5) / Z
def save(n, a): img(a).save(os.path.join(OUT, n + ".png"))
def blk(a): return np.dstack([np.zeros(a.shape + (3,)), a])
if __name__ == "__main__":
    D = depth3d(20); b = BEND; info = {}
    # --- side wall -------------------------------------------------------------------------------------------------------
    p, bx = piece("wall_W"); xr, yr = OFF + KS[0] * b, -KS[1] * b                    # the rim bend's end on the wall
    xf, yf = OFF + KS[0] * (D - b), -KS[1] * (D - b); u = np.array(KS) * (1, -1); u = u / np.linalg.norm(u); xe = OFF + b + KS[0] * D; ye = -KS[1] * D
    p, bx = grow(p, bx); X, Y = axes(p, bx); pf = p.copy()
    al = lambda a: (X[None] - a[0]) * u[0] + (Y[:, None] - a[1]) * u[1]; ramp = np.clip(1 + al((xr, yr)) / .10, 0, 1) * np.clip(1 - al((xf, yf)) / .13, 0, 1); sh = shad(pf, 0, -.045, ramp)
    rim = feather(feather(p, bx, (-SHIFT - FE, 0), (1, 0)), bx, (xr + u[0] * FE, yr + u[1] * FE), -u); foot = feather(feather(p, bx, (xe + FE, ye), (-1, 0)), bx, (xf - u[0] * FE, yf - u[1] * FE), u)
    save("rim_side", fit(rim, bx, (-SHIFT - .1, -.35, -SHIFT + .4, .15))); f0 = (xf - .15, yf - .25)
    save("foot_side", fit(foot, bx, (f0[0], f0[1], f0[0] + .5, f0[1] + .5)))
    save("rim_side_shade", fit(cross(cut(sh, bx, (-SHIFT, 0), (1, 0)), bx, (xr, yr), -u), bx, (-SHIFT - .1, -.35, -SHIFT + .4, .15)))
    save("foot_side_shade", fit(cross(cut(sh, bx, (xe, ye), (-1, 0)), bx, (xf, yf), u), bx, (f0[0], f0[1], f0[0] + .5, f0[1] + .5)))
    info["side"] = dict(rim=dict(canvas=[.5, .5], rim_at=[.1, .15], leaves_at=[xr + SHIFT, yr]), foot=dict(canvas=[.5, .5], enters_at_canvas=[.15, .25], leaves_from_enter=[xe - xf, ye - yf]), slope=list(u))
    # the straight run, laid level: u along the pipe, no bend in it
    Ln = math.hypot(xf - xr, yf - yr); k = Z / PX; per = np.array([-u[1], u[0]])
    def level(p, hh, e=.02):
        W, H = round((Ln - 2 * e) * PX), round(2 * hh * PX); S = (xr + u[0] * e, yr + u[1] * e); A = ((S[0] + per[0] * hh - bx[0]) * Z, (bx[3] - S[1] - per[1] * hh) * Z)
        q = np.dstack([p[..., :3] * p[..., 3:] / 255, p[..., 3]]); o = []
        for c in range(4):
            o.append(np.asarray(Image.fromarray(gb(q[..., c], k * .36), "F").transform((W, H), Image.AFFINE, (u[0] * k, -per[0] * k, A[0], -u[1] * k, per[1] * k, A[1]), Image.BICUBIC)))
        o = np.stack(o, 2); a = np.clip(o[..., 3:], 0, 255); return np.dstack([np.clip(o[..., :3] / np.maximum(a / 255, 1e-3), 0, 255), a])
    run = level(pf, .10); m = run[..., 3].mean(1); run[..., 3] = m[:, None]; save("run_side", run)
    rs = level(sh, .20); rs[..., 3] = rs[:, rs.shape[1] // 3:2 * rs.shape[1] // 3, 3].mean(1)[:, None]; save("run_side_shade", rs); info["side"]["run"] = dict(length=run.shape[1] / PX, width=.2, shade_width=.4)
    # --- far wall --------------------------------------------------------------------------------------------------------
    p, bx = piece("wall_N", .30); y0 = SHIFT; yr = -OFF - KN * b; yf = -OFF - KN * (D - b); ye = -OFF - b - KN * D
    
    w = .20; p, bx = grow(p, bx); X, Y = axes(p, bx); ramp = np.clip((.0 - Y) / .12, 0, 1) * sm0((Y - ye) / (.24 if COPPER else .14)); sh = shad(p, .035, -.02, ramp[:, None], .022, .42)
    # the wall run faces the viewer and turns from the sky: darker, and its light changes along the round of the pipe, bulging to the viewer
    bul = .045 * np.sqrt(np.clip(1 - (X / R) ** 2, 0, 1))[None]; Q = Y[:, None] + bul; sm = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1))
    for y, ww in ((ye + .02, .95), (y0 + .005, .7)) if COPPER else ():    # a band of green patina right on a join reads as a ring: bare copper there
        k = (ww * np.exp(-((Y - y) / .045) ** 2))[:, None, None]; L = p[..., :3].mean(2, keepdims=True); p[..., :3] = p[..., :3] * (1 - k) + np.clip(L * np.array([1.36, .95, .69]), 0, 255) * k
    arc = lambda y, w: np.exp(-((Q - y) / w) ** 2)          # the light never falls below the floor run's; only the bends are marked: a lit shoulder, a dark crease
    p[..., :3] = np.clip(p[..., :3] * ((1 - (1 - WALL) * sm((.04 - Q) / .18) * sm((Q - (ye + .02)) / .20)) * (1 + BENDS * .08 * arc(.03, .05)) * (1 - BENDS * .14 * arc(-.08, .05)) * (1 - BENDS * .20 * arc(ye + .125, .055)))[..., None], 0, 255)
    save("rim_far_shade", fit(cross(cut(sh, bx, (0, y0), (0, -1)), bx, (0, yr), (0, 1)), bx, (-w, yr - .1, w, y0 + .1))); save("run_far_shade", fit(sh, bx, (-w, yf, w, yr))); save("foot_far_shade", fit(cross(cut(sh, bx, (0, ye), (0, 1)), bx, (0, yf), (0, -1)), bx, (-w, ye - .1, w, yf + .1)))
    save("rim_far", fit(feather(feather(p, bx, (0, y0 + FE), (0, -1)), bx, (0, yr - FE), (0, 1)), bx, (-w, yr - .1, w, y0 + .1)))
    save("run_far", fit(cut(cut(p, bx, (0, yr + .05), (0, -1)), bx, (0, yf - .05), (0, 1)), bx, (-w, yf, w, yr))); save("foot_far", fit(feather(feather(p, bx, (0, yf + FE), (0, -1)), bx, (0, ye - FE), (0, 1)), bx, (-w, ye - .1, w, yf + .1)))
    info["far"] = dict(rim_len=y0 - yr, run_len=yr - yf, foot_len=yf - ye, width=2 * w)
    # --- near lip --------------------------------------------------------------------------------------------------------
    p, bx = piece("lip_S"); top = OFF + R + .02
    save("pump_south", fit(p, bx, (-w, top - .13, w, top)))      # the pipe's plain round end, over the pump's open south mouth
    # the pipe rolls over the lip and is gone behind the edge: its round end lies on the black rim line; the floor run comes out from under that line
    LIP = .13; dy = LIP - (OFF + R + SHIFT) + .048; bx = (bx[0], bx[1] + dy, bx[2], bx[3] + dy); X, Y = axes(p, bx); q = Y[:, None] + SHIFT + NOSE * (X[None] / R) ** 2 - LIP     # 0 at the round end
    p = p.copy(); p[..., :3] = np.clip(p[..., :3] * ((1 - (1 - TIP) * sm0((q + .30) / .30)))[..., None], 0, 255); p[..., 3] *= sm0((.005 - q) / .10); t2 = LIP - SHIFT + .03
    save("lip_near", fit(feather(p, bx, (0, -SHIFT - .19 - FE), (0, 1)), bx, (-w, -SHIFT - .3, w, t2)))
    h, q = round(.60 * PX), round(2 * w * PX); yy = (h - np.arange(h) - .5) / PX; xx = (np.arange(q) + .5) / PX - w
    g = np.clip((.085 - np.abs(xx)) / .02, 0, 1); al = 255 * (1 - TIP / .60) * np.exp(-(np.clip(yy - .10, 0, None) / .22) ** 2)[:, None] * (g * g * (3 - 2 * g))[None]
    save("lip_near_shade", np.dstack([np.zeros((h, q, 3)), al])); info["near"] = dict(top_above_edge=t2 + SHIFT, length=t2 + SHIFT + .3, width=2 * w, shade_length=.60); info["pump_south"] = dict(width=.4, length=.13, bottom_above_cell_edge=.10); info["floor_shade"] = dict(length=1., width=.4, offset=.04, past_each_end=.10, fade=.14); info["ground"] = dict(canvas=[1, 1], enters_at="the middle of the cell edge that the letter names")
    # --- the soft shade of a run that lies on the pit floor: one cell long, laid under the run, to the right of a N-S run and below an E-W run
    c = np.abs((np.arange(round(.4 * PX)) + .5) / PX - .2); prof = gb(np.tile((c < R)[:, None] * 255., (1, 3)), .022 * PX)[:, 1] * .55
    save("floor_shade", blk(np.tile(prof[:, None], (1, PX)).astype(np.float32)))
    # --- into the ground -------------------------------------------------------------------------------------------------
    C = collar(); inner = .20; ks = inner * Z / 484
    ci = Image.fromarray(C.astype(np.uint8)).resize((round(C.shape[1] * ks), round(C.shape[0] * ks)), Image.LANCZOS); C = np.asarray(ci).astype(np.float32)
    hx, hy, rw, rh = 617 * ks, 523 * ks, 241 * ks, 155 * ks          # the hole in each painted collar; selftest_pit_pipes.py measures it
    for d, end, cy in (("W", ("x", 0, -.5, 1), -.115), ("N", ("y", 0, .5, -1), -.125), ("S", ("y", 0, -.5, 1), .045)):
        p, bx = piece("dive_" + d)
        cv = np.zeros((Z, Z, 4), np.float32); X = -.5 + (np.arange(Z) + .5) / Z; Y = .5 - (np.arange(Z) + .5) / Z
        full = np.zeros((Z, Z, 4), np.float32); x0, y0_ = round((bx[0] + .5) * Z), round((.5 - bx[3]) * Z)
        ph, pw = min(p.shape[0], Z - y0_), min(p.shape[1], Z - x0); full[y0_:y0_ + ph, x0:x0 + pw] = p[:ph, :pw]
        if d == "N":   # the painted piece starts at .3: the shipped tile runs in from the edge
            t = np.rot90(flat_tile(0, 1), 1); hw = t.shape[1]; q = full[:, Z // 2 - hw // 2:Z // 2 - hw // 2 + hw]; wy = np.clip((Y - .2) / .07, 0, 1)[:, None, None]
            q[..., :3] = q[..., :3] * (1 - wy) + t * wy; q[..., 3] = np.where(Y[:, None] > .25, 255, q[..., 3])
        else: full = melt(full, (-.5, -.5, .5, .5), [end], .12)
        cxp, cyp = Z / 2, (.5 - cy) * Z; ox, oy = round(cxp - hx), round(cyp - hy); ch, cw = C.shape[:2]
        al = C[..., 3:] / 255; cv[oy:oy + ch, ox:ox + cw] = C
        ex = (np.arange(Z)[None] - cxp) / rw; ey = (np.arange(Z)[:, None] - cyp) / rh; inside = np.clip((1 - np.hypot(ex, ey)) * rh * .9 + .5, 0, 1)
        below = (ey > 0) & (np.abs(ex) < 1.6)
        vis = np.where(ey <= 0, 1, inside) if d != "S" else 1.0
        gl = np.clip((ey + .55) / 1.35, 0, 1) * inside if d != "S" else np.clip((.55 - ey) / 1.0, 0, 1) * 0 + np.clip((-ey + .1) / 1.1, 0, 1) * inside
        full[..., :3] *= (1 - .93 * gl)[..., None]; pa = full[..., 3] * vis
        if d == "S" and not COPPER:         # the round end turns down into the hole: dark at its tip
            tip = np.nonzero(full[..., 3].max(1) > 128)[0].min(); full[..., :3] *= (1 - .72 * sm0(1 - (np.arange(Z) - tip) / (.16 * Z)))[:, None, None]
        # soft shade of the pipe on the ring and earth
        sh = np.asarray(Image.fromarray(np.clip(pa, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.020 * Z))).astype(np.float32); sh = np.roll(sh, (round(.03 * Z), round(.02 * Z)), (0, 1)) / 255 * .6
        cv[..., :3] *= (1 - sh)[..., None]; pa = pa[..., None] / 255
        oa = pa + cv[..., 3:] / 255 * (1 - pa); rgb = (full[..., :3] * pa + cv[..., :3] * cv[..., 3:] / 255 * (1 - pa)) / np.maximum(oa, 1e-4)
        save("ground_" + d, fit(np.dstack([rgb, oa * 255]), (-.5, -.5, .5, .5), (-.5, -.5, .5, .5)))
    Image.open(os.path.join(OUT, "ground_W.png")).transpose(Image.FLIP_LEFT_RIGHT).save(os.path.join(OUT, "ground_E.png"))
    with open(os.path.join(OUT, "sizes.json"), "w") as dst:
        json.dump(info, dst, indent=1)
    fs = sorted(f for f in os.listdir(OUT) if f.endswith(".png")); S = Image.new("RGB", (1500, 900), (104, 86, 70)); x = y = 8; rowh = 0; dr = ImageDraw.Draw(S)
    for f in fs:
        im = Image.open(os.path.join(OUT, f)); im = im.resize((im.width * 5 // 4, im.height * 5 // 4), Image.LANCZOS)
        if x + im.width > 1490: x = 8; y += rowh + 24; rowh = 0
        S.paste(im, (x, y + 14), im); dr.rectangle((x, y + 14, x + im.width, y + 14 + im.height), outline=(150, 130, 110)); dr.text((x, y), f, fill="white"); x += max(im.width, 90) + 14; rowh = max(rowh, im.height)
    S.save(WORK + "pieces.png"); print(json.dumps(info))
