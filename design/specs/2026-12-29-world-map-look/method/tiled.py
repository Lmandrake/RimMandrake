"""tiled.py <Look> <out.jpg>: every ground, hill and mountain master laid 3 by 3, small, in the order of their names"""
import sys, glob, cv2, numpy as np
r = []
for f in sorted(glob.glob(f'ship/{sys.argv[1]}/Ground/*.png'))+[f'ship/{sys.argv[1]}/{n}.png' for n in ('Hills', 'Mountains')]:
    a = cv2.imread(f)
    if a is not None: r.append(np.tile(cv2.resize(a, (140, 140), interpolation=cv2.INTER_AREA), (3, 3, 1))); print(len(r), f.split('/')[-1], end='; ')
r += [r[0]*0]*(-len(r) % 6); cv2.imwrite(sys.argv[2], np.vstack([np.hstack(r[i:i+6]) for i in range(0, len(r), 6)]))
