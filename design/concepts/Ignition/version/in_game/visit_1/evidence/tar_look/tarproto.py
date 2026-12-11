"""Offline prototype of Ignition's tar dissolve paint: current (hard cutout lobes) vs rim passes. Not shipped."""
import numpy as np, math, sys
from PIL import Image

def hash01(x, z, k):
    x = np.asarray(x, dtype=np.int64); z = np.asarray(z, dtype=np.int64)
    v = ((x * 73856093) & 0xFFFFFFFF) ^ ((z * 19349663) & 0xFFFFFFFF) ^ ((k * 83492791) & 0xFFFFFFFF)
    v = v & 0xFFFFFFFF
    v ^= v >> 13; v = (v * 0x5bd1e995) & 0xFFFFFFFF; v ^= v >> 15; v = (v * 0x27d4eb2d) & 0xFFFFFFFF; v ^= v >> 16
    return (v & 0xFFFFFF) / 16777216.0

def S(t): return t * t * (3 - 2 * t)
N = 256; C = 0.5; CURVE = 3.0
def tar_noise(layer):
    acc = np.zeros((N, N)); amp = 1.0; tot = 0.0
    for o in range(3):
        cells = 8 << o; seed = (31 if layer == 0 else 47) + o
        f = np.arange(N) * cells / N; i = np.floor(f).astype(int); t = S(f - i)
        iv, iu = np.meshgrid(i, i, indexing='ij'); tv, tu = np.meshgrid(t, t, indexing='ij')
        a = hash01(iu % cells, iv % cells, seed); b = hash01((iu + 1) % cells, iv % cells, seed)
        c = hash01(iu % cells, (iv + 1) % cells, seed); d = hash01((iu + 1) % cells, (iv + 1) % cells, seed)
        acc += amp * ((a * (1 - tu) + b * tu) * (1 - tv) + (c * (1 - tu) + d * tu) * tv)
        tot += amp; amp *= 0.5
    return acc / tot
CLOSED = math.floor(255 * C)
def tar_cut_alpha(layer):
    nz = tar_noise(layer).ravel(); s = np.sort(nz)
    r = np.searchsorted(s, nz) / (len(s) - 1)
    br = CLOSED + (255 - CLOSED) * (1 - r) ** (1 / CURVE)
    return (np.round(255 * np.minimum(1, C * 255 / np.maximum(br, CLOSED + 0.5))) / 255).reshape(N, N)
TEX = [tar_cut_alpha(0), tar_cut_alpha(1)]
TILE = [16.0, 23.0]
BYTES = np.arange(256)
SHARE = np.array([(TEX[0] * (b / 255) >= C).mean() for b in BYTES])
def byte_for_share(s):
    if s <= 0: return CLOSED
    best = CLOSED; bd = 9
    for b in range(CLOSED, 256):
        d = abs(SHARE[b] - s)
        if d < bd: bd, best = d, b
    return best
TAR_ALPHA = 0.92
def layer_share(op): return 0.0 if op <= 0 else 1 - math.sqrt(1 - min(1, op / TAR_ALPHA))
def opacity(d): return 0.92 * (1 - math.exp(-12 * d)) if d > 0.002 else 0.0

def sample(tex, layer, X, Z):
    fu = (X / TILE[layer]) % 1.0 * N - 0.5; fv = (Z / TILE[layer]) % 1.0 * N - 0.5
    iu = np.floor(fu).astype(int); iv = np.floor(fv).astype(int); tu = fu - iu; tv = fv - iv
    u0 = iu % N; u1 = (u0 + 1) % N; v0 = iv % N; v1 = (v0 + 1) % N
    return (tex[v0, u0] * (1 - tu) + tex[v0, u1] * tu) * (1 - tv) + (tex[v1, u0] * (1 - tu) + tex[v1, u1] * tu) * tv

def corner_field(op, W, H, share_fn, closed):
    """corner bytes (H+1, W+1) from the four cells' mean opacity."""
    cb = np.zeros((H + 1, W + 1))
    pad = np.zeros((H + 2, W + 2)); pad[1:-1, 1:-1] = np.minimum(op, TAR_ALPHA)
    for k in range(H + 1):
        for i in range(W + 1):
            m = pad[k:k + 2, i:i + 2].mean()
            cb[k, i] = share_fn(m)
    return cb

def interp(cb, X, Z):
    i = np.floor(X).astype(int); k = np.floor(Z).astype(int); fx = X - i; fz = Z - k
    i = np.clip(i, 0, cb.shape[1] - 2); k = np.clip(k, 0, cb.shape[0] - 2)
    v0 = cb[k, i]; v1 = cb[k + 1, i]; v2 = cb[k + 1, i + 1]; v3 = cb[k, i + 1]
    up = fz >= fx
    return np.where(up, v0 + fx * (v2 - v1) + fz * (v1 - v0), v0 + fx * (v3 - v0) + fz * (v2 - v3))

def render(op, passes, px=24, ground=(0.47, 0.33, 0.22), tar=0.05):
    """passes: list of (cutoff, n_passes, byte_fn(meanop)->byte)."""
    H, W = op.shape
    xs = (np.arange(W * px) + 0.5) / px; zs = (np.arange(H * px) + 0.5) / px
    X, Z = np.meshgrid(xs, zs)
    keep = np.ones_like(X)  # transmittance
    for layer in (0, 1):
        ta = sample(TEX[layer], layer, X, Z)
        for cutoff, n, bfn, closed in passes:
            cb = corner_field(op, W, H, bfn, closed)
            v = interp(cb, X, Z) / 255.0
            p = ta * v
            shown = p >= cutoff
            # quads with all four corners closed are not drawn
            k = np.floor(Z).astype(int); i = np.floor(X).astype(int)
            lit = (cb[k, i] > closed) | (cb[k + 1, i] > closed) | (cb[k + 1, i + 1] > closed) | (cb[k, i + 1] > closed)
            a = np.where(shown & lit, np.minimum(p, 1), 0)
            keep *= (1 - a) ** n
    g = np.array(ground)[None, None, :]
    img = g * keep[..., None] + tar * (1 - keep[..., None])
    return img[::-1], 1 - keep[::-1]

def plume(W=32, H=20, src=(5, 10)):
    op = np.zeros((H, W))
    for k in range(H):
        for i in range(W):
            dx = i - src[0]; dz = k - src[1]
            if dx < -1: continue
            spread = 1.0 + 0.25 * max(dx, 0)
            d = 0.22 * math.exp(-max(dx, 0) / 9.0) * math.exp(-(dz / spread) ** 2) * (1.0 / (1 + 0.08 * max(dx, 0)))
            op[k, i] = opacity(d)
    return op

CURRENT = [(C, 4, lambda m: byte_for_share(layer_share(m)), CLOSED)]
def rim_passes(k1, k2, c1, c2, shrink=1.0):
    def grow(s, k): return 0.0 if s <= 0 else min(1.0, (math.sqrt(s) + k) ** 2)
    def rimbyte(m, k, c):
        s = layer_share(m) * shrink
        if s <= 0: return math.floor(255 * c)
        b = byte_for_share(grow(s, k))
        return min(255, round(b * c / C))
    return [(c1, 1, lambda m: rimbyte(m, k1, c1), math.floor(255 * c1)),
            (c2, 1, lambda m: rimbyte(m, k2, c2), math.floor(255 * c2)),
            (C, 4, lambda m: byte_for_share(layer_share(m) * shrink), CLOSED)]

if __name__ == "__main__":
    out = sys.argv[1]
    op = plume()
    tiles = []
    for name, passes in [("current", CURRENT)] + [("rim k=%.2f/%.2f" % (k1, k2), rim_passes(k1, k2, 0.12, 0.25)) for k1, k2 in ((0.10, 0.05), (0.18, 0.09))]:
        img, cov = render(op, passes)
        print(name, "mean cover %.3f vs opacity mean %.3f" % (cov.mean(), op.mean()))
        tiles.append((np.clip(img, 0, 1) * 255).astype(np.uint8))
    Image.fromarray(np.concatenate(tiles, axis=0)).save(out)
