"""check.py <Look>...: reads the DDS files back as the game gets them. For each: size, mips, loss against the master, seam, and contrast of the large patches
(a visible repeat). Exit 1 on a wrong size, a missing mip, a picture that is not upside down in the file, or a seam. Exit 2 when a look has no file: nothing was measured."""
import sys, os, glob, struct, numpy as np
from PIL import Image
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../..')); OUT = REPO+'/src/RimMandrake/BiomesShell/Textures/World/Looks/'; W = os.environ['WLOOK']
def seam(a):   # step across the wrap edge, against the 99th percentile of the same step on lines inside the picture
    a = a[..., :3].astype(np.float32); out = []
    for ax in (0, 1):
        d = np.abs(np.diff(a, axis=ax)).mean((1-ax, 2)); e = np.abs(np.take(a, 0, ax)-np.take(a, -1, ax)).mean(); out.append(e/np.percentile(d, 99))
    return max(out)
def patch(a):  # spread of the brightness of 16 x 16 blocks, in levels: over about 9 the repeat shows as a chequer from far away
    g = a[..., :3].astype(np.float32).mean(-1); return g.reshape(16, 128, 16, 128).mean((1, 3)).std()
bad = 0
for look in sys.argv[1:]:
    files = sorted(glob.glob(OUT+look+'/**/*.dds', recursive=True))
    if not files: bad = max(bad, 2); print(f'{look:7}UNMEASURED: no DDS file under {OUT}{look} (a sparse clone hides them: git sparse-checkout add)')
    for p in files:
        rel = os.path.relpath(p, OUT+look)[:-4]
        with open(p, 'rb') as fh: h = fh.read(128)
        hh, ww = struct.unpack('<II', h[12:20]); mips = struct.unpack('<I', h[28:32])[0]
        if (ww, hh) != (2048, 2048):
            bad = bad or 1; print(f'{look:7}{rel:34}{ww}x{hh} mips {mips} <-- WRONG'); continue
        a = np.asarray(Image.open(p).convert('RGBA'))[::-1]; m = np.asarray(Image.open(f'{W}/ship/{look}/{rel}.png').convert('RGBA'))
        if a.shape != m.shape:
            bad = bad or 1; print(f'{look:7}{rel:34}{ww}x{hh} mips {mips} master {m.shape[1]}x{m.shape[0]} <-- WRONG'); continue
        w = (m[..., 3:].astype(np.float32)/255 if 'Landforms' in rel else 1.)
        err = lambda x: 10*np.log10(255**2/max(float(np.mean(((x[..., :3].astype(np.float32)-m[..., :3])*w)**2)), 1e-12)); q, f = err(a), err(a[::-1])
        s, c = (0, 0) if 'Landforms' in rel else (seam(a), patch(a)); r = (ww, hh, mips) != (2048, 2048, 12) or q < f or s > 1.6; bad = max(bad, int(r))
        print(f'{look:7}{rel:34}{ww}x{hh} mips {mips} match {q:4.1f} dB seam {s:4.2f} patches {c:4.1f}', '<-- WRONG' if r else '')
sys.exit(int(bad))
