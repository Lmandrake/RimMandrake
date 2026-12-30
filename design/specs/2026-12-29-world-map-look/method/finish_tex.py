"""finish_tex.py <Look> [name...]: the drawings of a look -> seamless 2048 px masters ($WLOOK/ship/<Look>/Ground/*.png, Hills.png, Mountains.png, Paper.png).
Each master is a quilt of 16 large pieces of its drawing; broad light is evened out; the mean colour moves towards the colour of the biome (looks_colour.py)."""
import sys, os, cv2, numpy as np
from scipy.ndimage import gaussian_filter as gf
from looks_colour import colour, calm, KEEP
S = 2048; C = 1024; look = sys.argv[1]; os.makedirs(f'ship/{look}/Ground', exist_ok=True)
def flatten(a, k):
    m = np.stack([gf(a[..., i], 170, mode='reflect') for i in range(3)], -1); return np.clip(a*(1-k+k*a.reshape(-1, 3).mean(0)/m), 0, 255)
def path(e):   # the cheapest line from top to bottom through an error strip -> 1 to the right of it
    h, w = e.shape; c = (e+e.mean()*.05)*(1+8*np.abs(np.linspace(-1, 1, e.shape[1]))**6)     # a cut along the rim of a patch is a straight line: keep off it
    c = c.astype(np.float64)
    for y in range(1, h): q = np.pad(c[y-1], 1, constant_values=1e18); c[y] += np.minimum(np.minimum(q[:-2], q[1:-1]), q[2:])
    m = np.zeros((h, w), np.float32); x = int(c[-1].argmin())
    for y in range(h-1, -1, -1):
        m[y, x:] = 1
        if y: lo = max(x-1, 0); x = lo+int(c[y-1, lo:x+2].argmin())
    return m
def quilt(a, seed=3, step=512, ov=144):
    """4 x 4 large patches of the drawing, never mirrored (its light and its grain keep their direction), each from another place, cut along the cheapest line"""
    P = step+ov; n = a.shape[0]-P; out = np.zeros((S, S, 3), np.float32); fill = np.zeros((S, S), np.float32); used = []; rng = np.random.default_rng(seed); yy, xx = np.mgrid[:n+1, :n+1]
    for i in range(S//step):
        for j in range(S//step):
            ix = np.ix_((np.arange(P)+i*step-ov//2) % S, (np.arange(P)+j*step-ov//2) % S); E = out[ix]; M = fill[ix]
            if M.max() == 0: y, x = rng.integers(0, n, 2)
            else:
                r = cv2.matchTemplate(a[::2, ::2], E[::2, ::2], cv2.TM_SQDIFF, mask=np.repeat(M[::2, ::2, None], 3, 2)); r = cv2.resize(r, (n+1, n+1))/M.sum()*4/3; r = r/np.median(r)
                for u, v in used: r = r+1.5*np.exp(-((yy-u)**2+(xx-v)**2)/(2*75.**2))     # a place of the drawing that is already on the picture costs more
                y, x = np.unravel_index(int(r.argmin()), r.shape)
            used.append((y, x)); T = a[y:y+P, x:x+P]; e = ((E-T)**2).sum(-1)*M+1e-3; k = np.ones((P, P), np.float32)
            if M[P//2, :ov].min() > 0: k[:, :ov] *= path(e[:, :ov])
            if M[P//2, -ov:].min() > 0: k[:, -ov:] *= path(e[:, -ov:][:, ::-1])[:, ::-1]
            if M[:ov, P//2].min() > 0: k[:ov] *= path(e[:ov].T).T
            if M[-ov:, P//2].min() > 0: k[-ov:] *= path(e[-ov:][::-1].T).T[::-1]
            k = np.maximum(cv2.GaussianBlur(np.where(M > 0, k, 1), (0, 0), 1.6), 1-M)[..., None]; out[ix] = E*(1-k)+T*k; fill[ix] = 1
    return out
def dunes(a, ov=200, far=110):
    """long ridges from top to bottom: patches would break them. The whole drawing wraps left-right on one cut along the ridges, and is bent a little sideways so that each ridge at the bottom meets one at the top"""
    W = a.shape[1]-ov; k = cv2.GaussianBlur(path(((a[:, W:]-a[:, :ov])**2).sum(-1)+1), (0, 0), 3)[..., None]; b = a[:, :W].copy(); b[:, :ov] = a[:, W:]*(1-k)+a[:, :ov]*k
    H = a.shape[0]-ov; q = cv2.GaussianBlur(b, (0, 0), 4); t, u = q[:ov], q[H:]; D = np.arange(-far, far+1)
    c = np.stack([((np.roll(t, -d, 1)-u)**2).sum(-1).mean(0) for d in D]); c = np.hstack([c, c, c]); g = c.copy(); back = np.zeros(c.shape, int)      # shift x column, smooth from column to column
    for x in range(1, c.shape[1]):
        o = np.stack([np.r_[g[1:, x-1], 1e18], g[:, x-1], np.r_[1e18, g[:-1, x-1]]]); o[[0, 2]] += c.mean()*.6; back[:, x] = o.argmin(0)-1; g[:, x] += o.min(0)
    i = int(g[:, -1].argmin()); d = np.zeros(c.shape[1], np.float32)
    for x in range(c.shape[1]-1, -1, -1): d[x] = D[i]; i = int(np.clip(i-back[i, x], 0, len(D)-1))
    d = gf(d[W:2*W], 12, mode='wrap').astype(np.float32); yy, xx = np.mgrid[:H, :W].astype(np.float32); pad = far+40; w = np.hstack([b[:, -pad:], b, b[:, :pad]])
    o = cv2.remap(w, xx+pad+d[None]*(1-yy/H), yy, cv2.INTER_CUBIC); r = np.linspace(0, 1, ov, dtype=np.float32)[:, None, None]; r = r*r*(3-2*r); o[:ov] = b[H:]*(1-r)+o[:ov]*r
    o = np.pad(o, ((8, 8), (8, 8), (0, 0)), 'wrap'); f = S/H; m = cv2.warpAffine(o, np.float32([[S/W, 0, -8*S/W], [0, f, -8*f]]), (S, S), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return m+.7*(m-np.stack([gf(m[..., i], 2.5, mode='wrap') for i in range(3)], -1))     # the picture grew by half: sharper by as much
names = sys.argv[2:] or [f[len(look)+1:-4] for f in sorted(os.listdir('tex')) if f.startswith(look+'_') and '_Land_' not in f and f.endswith('.png')]
for n in names:
    if n in KEEP.get(look, ()): continue
    a = cv2.imread(f'tex/{look}_{n}.png')[..., :3].astype(np.float32)
    if a.shape[:2] != (1254, 1254): a = cv2.resize(a, (1254, 1254), interpolation=cv2.INTER_AREA)
    a = flatten(a, .85)
    o = dunes(a) if n == 'RM_Stillsand' else quilt(a)
    sat, con = calm(look, n); y = o.mean(-1, keepdims=True); m = o.reshape(-1, 3).mean(0); o = y+(o-y)*sat; o = m+(o-m)*con if con != 1 else o
    want, k = colour(look, n)
    if want is not None:
        m = o.reshape(-1, 3).mean(0); t = np.array(want[::-1], np.float32); o = o*(1-k+k*t/m)
    if n in ('Hills', 'Mountains'):   # alpha: rough ground is high ground
        g = o.mean(-1); m = gf(g, 14, mode='wrap'); sd = np.sqrt(gf((g-m)**2, 14, mode='wrap')); lo, hi = np.percentile(sd, [5, 95]); o = np.dstack([o, np.clip((sd-lo)/(hi-lo), 0, 1)*255])
    p = f'ship/{look}/{n}.png' if n in ('Hills', 'Mountains', 'Paper') else f'ship/{look}/Ground/{n}.png'
    cv2.imwrite(p, np.clip(o, 0, 255).astype(np.uint8)); print(look, n, 'mean colour', o.reshape(-1, o.shape[2]).mean(0)[2::-1].round().astype(int))
