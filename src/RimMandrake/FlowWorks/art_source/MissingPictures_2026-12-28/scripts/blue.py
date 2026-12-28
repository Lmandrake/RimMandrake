"""One Modern blue: the blue paint of every new Modern picture is brought to the approved pump's; and a breath of glass in the Modern sun still's lens."""
import os, glob, numpy as np
from PIL import Image, ImageDraw
W = os.path.dirname(os.path.abspath(__file__)) + '/final/Textures/RimMandrake/FlowWorks/'; T = os.path.expanduser('~/hansolo/runs/FlowWorks-20261218T055626Z/mod/FlowWorks/Textures/RimMandrake/FlowWorks/')
def arr(p): return np.asarray(Image.open(p).convert('RGBA')).astype(np.float32).copy()
def blue(a): r, g, b = a[..., 0], a[..., 1], a[..., 2]; return (a[..., 3] > 200) & (b - r > 38) & (b >= g) & (g > r)
def stat(a, m): return np.median(a[m][:, :3], 0)
if __name__ == '__main__':
    pump = arr(T + 'Pump/Modern/RM_LiquidPump.png')
    pump_blue = blue(pump)
    if not pump_blue.any():
        raise SystemExit('The Modern pump reference has no blue paint sample')
    want = stat(pump, pump_blue)
    print('pump blue', want)
    for f in sorted(glob.glob(W + 'Machines/Modern/*.png') + glob.glob(W + 'GasPipes/Modern/*.png')):
        if '_Fire' in f: continue
        a = arr(f); m = blue(a)
        if 'SunStill' in f:
            im = Image.open(f).convert('RGBA'); s = im.getchannel('A').point(lambda v: 255 if v > 150 else 0); q = s.getbbox(); seed = (int(q[0] + (q[2] - q[0]) * .385), int(q[1] + (q[3] - q[1]) * .19)); ImageDraw.floodfill(s, seed, 100)
            g = np.asarray(s) == 100
            H, N = g.shape; Y, X = np.mgrid[0:H, 0:N] / H
            def glass(g, floor):           # clear glass: never thinner than `floor`, and lighter toward its lower right edge, as the Industrial lens
                al = np.maximum(a[..., 3], floor) / 255; o = a[..., 3] / 255; c = np.array([206, 224, 230]); a[..., :3][g] = ((a[..., :3] * o[..., None] + c * (al - o)[..., None]) / al[..., None])[g]; a[..., 3][g] = (al * 255)[g]
            if g.mean() < .2:
                ys, xs = np.where(g); t = (X - xs.min() / H) / (np.ptp(xs) / H) * .5 + (Y - ys.min() / H) / (np.ptp(ys) / H) * .5; glass(g, 44 + 96 * np.clip(t, 0, 1) ** 1.6)
            jar = (X > .705) & (X < .975) & (Y > .57) & (Y < .88) & ((a[..., 3] > 0) | ((X > .74) & (X < .93) & (Y > .66) & (Y < .82))) & ~((a[..., 0] - a[..., 2] > 25) & (a[..., 3] > 150)); jar &= np.abs(X - .84) < .135; glass(jar, 104.)
            print('lens', round(float(g.mean()), 3))
        if m.any():
            have = stat(a, m)
            soft = np.clip((a[..., 2] - a[..., 0] - 14) / 34, 0, 1) * (a[..., 2] >= a[..., 1]) * (a[..., 1] >= a[..., 0] - 4)
            k = want / have
            new = np.clip(a[..., :3] * k, 0, 255)
            a[..., :3] = a[..., :3] * (1 - soft[..., None]) + new * soft[..., None]
            print(os.path.basename(f), have.round(), k.round(2))
        Image.fromarray(a.round().clip(0, 255).astype(np.uint8), 'RGBA').save(f)
