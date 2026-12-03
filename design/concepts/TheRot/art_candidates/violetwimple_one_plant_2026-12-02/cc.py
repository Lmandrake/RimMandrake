"""Connected components (4-neighbour, alpha>8) of a PNG, by BFS; numpy only."""
import numpy as np
from PIL import Image
from collections import deque
def components(path, thr=8):
    a = np.array(Image.open(path).convert('RGBA'))[:, :, 3] > thr
    h, w = a.shape; lab = np.zeros((h, w), int); n = 0; out = []
    for y in range(h):
        for x in range(w):
            if a[y, x] and not lab[y, x]:
                n += 1; q = deque([(y, x)]); lab[y, x] = n; pts = []
                while q:
                    cy, cx = q.popleft(); pts.append((cy, cx))
                    for dy, dx in ((1,0),(-1,0),(0,1),(0,-1)):
                        ny, nx = cy+dy, cx+dx
                        if 0 <= ny < h and 0 <= nx < w and a[ny, nx] and not lab[ny, nx]:
                            lab[ny, nx] = n; q.append((ny, nx))
                ys = [p[0] for p in pts]; xs = [p[1] for p in pts]
                out.append(dict(id=n, size=len(pts), cx=sum(xs)/len(xs), x0=min(xs), x1=max(xs), y0=min(ys), y1=max(ys)))
    return lab, sorted(out, key=lambda c: -c['size'])
if __name__ == '__main__':
    import sys
    for p in sys.argv[1:]:
        lab, cs = components(p); print(p, len(cs), [(c['size'], round(c['cx']), c['x0'], c['x1']) for c in cs[:6]])
