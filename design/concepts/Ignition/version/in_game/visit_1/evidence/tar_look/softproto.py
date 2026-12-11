import numpy as np, math, sys
from PIL import Image
import tarproto as T

NOISE = [T.tar_noise(0), T.tar_noise(1)]
SORTED = [np.sort(n.ravel()) for n in NOISE]
def q_of_share(layer, s):   # noise value above which a share s of texels lies
    s = min(max(s, 0.0), 1.0)
    if s <= 0: return 9.0
    return np.quantile(SORTED[layer], 1 - s)
def soft_mean(layer, q, sig):
    n = SORTED[layer]; t = np.clip((n - q) / sig + 0.5, 0, 1); return (t * t * (3 - 2 * t)).mean()

def render_soft(op, sig, px=24, ground=(0.47, 0.33, 0.22), tar=0.05, peak=0.95):
    H, W = op.shape
    xs = (np.arange(W * px) + 0.5) / px; zs = (np.arange(H * px) + 0.5) / px
    X, Z = np.meshgrid(xs, zs)
    keep = np.ones_like(X)
    # per corner: the layer share (same mean-of-opacities corner rule as today)
    cs = T.corner_field(op, W, H, lambda m: T.layer_share(m), 0)
    s = T.interp(cs, X, Z)
    for layer in (0, 1):
        n = T.sample(NOISE[layer], layer, X, Z)
        # threshold: quantile per share (interpolated share -> threshold value; table for speed)
        tab_s = np.linspace(0, 1, 257); tab_q = np.array([q_of_share(layer, v) if v > 0 else 2.0 for v in tab_s])
        q = np.interp(s, tab_s, tab_q)
        t = np.clip((n - q) / sig + 0.5, 0, 1); m = t * t * (3 - 2 * t)
        keep *= 1 - peak * m
    g = np.array(ground)[None, None, :]
    img = g * keep[..., None] + tar * (1 - keep[..., None])
    return img[::-1], 1 - keep[::-1]

if __name__ == "__main__":
    op = T.plume()
    tiles = []
    img, cov = T.render(op, T.CURRENT); tiles.append(img); print("current cover %.3f op %.3f" % (cov.mean(), op.mean()))
    for sig in (0.04, 0.08):
        img, cov = render_soft(op, sig); tiles.append(img); print("soft sig %.2f cover %.3f" % (sig, cov.mean()))
    Image.fromarray((np.clip(np.concatenate(tiles, 0), 0, 1) * 255).astype(np.uint8)).save(sys.argv[1])
    # noise gradient scale: mean |grad| in noise units per cell
    g = np.abs(np.diff(NOISE[0], axis=1)).mean() * T.N / T.TILE[0]; print("mean |dn/dx| per cell %.3f" % g)
