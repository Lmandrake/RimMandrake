"""contact.py <out.jpg> <px> <picture>...: pictures side by side, clear parts on sand"""
import sys, cv2, numpy as np
o, s, fs = sys.argv[1], int(sys.argv[2]), sys.argv[3:]; n = int(np.ceil(np.sqrt(len(fs)))); r = []
for f in fs:
    a = cv2.imread(f, -1).astype(np.float32)
    if a.shape[2] == 4 and a[..., 3].min() < 250: al = a[..., 3:]/255; a = a[..., :3]*al+np.array((110, 140, 160.))*(1-al)
    r.append(cv2.resize(a[..., :3], (s, s), interpolation=cv2.INTER_AREA))
r += [np.zeros((s, s, 3), np.float32)]*(-len(r) % n); cv2.imwrite(o, np.vstack([np.hstack(r[i:i+n]) for i in range(0, len(r), n)]).astype(np.uint8))
