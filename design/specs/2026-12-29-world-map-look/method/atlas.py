"""atlas.py <style> <Look>: lays the drawn landforms on the five final sheets -> $WLOOK/ship/<Look>/Landforms/*.png.
Sources, first match wins: tex/<Look>_Land_<sheet letter>.png (4 x 4 as drawn), then the older 3 x 3 sheets of the first trial."""
import sys, os, cv2, numpy as np
from forms import SHEETS
from cutout import alpha_of
st, look = sys.argv[1:3]; G, C = 4, 512
OLD = {}   # form -> (3 x 3 sheet, cell); a form not drawn yet borrows its nearest neighbour
def old(n, names):
    for i, f in enumerate(names.split()):
        for g in f.split(','): OLD[g] = (n, i)
old('RM_Sheet', 'lake reed_ponds sinkhole_lakes canyon dry_river dry_lake cave_a,cave_b pit_scar,quarry hollow,basin')
old('RM_Sheet2', 'crescent_lake three_ponds ruins_a,ruins_b,garrison,complex gorge,chasm,serpentine,crevasse dry_river_forked,relict_delta dry_lake_salt,salt_plain valley,valley_b cave_x crater,meteor_crater')
old('RM_Sheet3', 'pool_crooked pool_round pool_x pool_forked pool_ledge pool_chain pool_y pool_islands pool_hidden')
OLD['cave_b'] = ('RM_Sheet2', 7); OLD['dust_bowl'] = ('RM_Sheet', 5)
TONE = {'sulfur_lake': (.5, .9), 'dry_lake': (.9, .7), 'dry_lake_salt': (.9, .8), 'sinkhole_lakes': (.75, .75), 'toxic_lake': (.65, .95), 'salt_plain': (1, .85)}   # form -> share of its colour strength and of its cover that stays: forms that looked like stickers
def tone(cell, f):
    s, k = TONE.get(f, (1, 1)); c = cell.astype(np.float32); g = c[..., :3].mean(-1, keepdims=True); return np.dstack([g+(c[..., :3]-g)*s, c[..., 3]*k])
def cells(a, n):
    h = a.shape[0] / n
    return [a[round(r*h):round((r+1)*h), round(c*h):round((c+1)*h)] for r in range(n) for c in range(n)]
def forms_of(a, n):   # each drawn form whole: its pieces go to the cell in which they lie, so a form over the line is not cut and no crumb of a neighbour comes along
    h, w = a.shape[0]/n, a.shape[1]/n; k, lab, st, mid = cv2.connectedComponentsWithStats((a[..., 3] > 12).astype(np.uint8), connectivity=8); own = np.full(k, -1); out = []
    for i in range(1, k):
        if st[i, 2] < 1.45*w and st[i, 3] < 1.45*h: own[i] = int(mid[i][1]//h)*n+int(mid[i][0]//w)
    m = own[lab]
    for r in range(n):
        for c in range(n):
            y0, y1, x0, x1 = (max(0, round((r-.25)*h)), round((r+1.25)*h), max(0, round((c-.25)*w)), round((c+1.25)*w)); b = a[y0:y1, x0:x1].copy(); o = m[y0:y1, x0:x1]; g = np.zeros(o.shape, bool)
            g[round(r*h)-y0:round((r+1)*h)-y0, round(c*w)-x0:round((c+1)*w)-x0] = True; b[~((o == r*n+c) | ((o == -1) & g)), 3] = 0; out.append(b)
    return out
FILL = 320   # px of 512: the longest side of a form; a drawing leaves wide and uneven margins
def put(cell):   # centre the form in a 512 px cell, at one size for all, with a clear rim so that no neighbour bleeds in at a distance
    al = cell[..., 3]; ys, xs = np.where(al > 40); out = np.zeros((C, C, 4), np.float32)
    if len(ys) < 50: return out
    c = cell[ys.min():ys.max()+1, xs.min():xs.max()+1].astype(np.float32); m = max(c.shape[:2]); lim = min(FILL, m*1.6)
    if m: p = c.copy(); p[..., :3] *= p[..., 3:]/255; p = cv2.resize(p, None, fx=lim/m, fy=lim/m, interpolation=cv2.INTER_AREA if m > lim else cv2.INTER_CUBIC); p[..., :3] /= np.maximum(p[..., 3:]/255, 1e-3); c = np.clip(p, 0, 255)
    y, x = (C-c.shape[0])//2, (C-c.shape[1])//2; out[y:y+c.shape[0], x:x+c.shape[1]] = c; return out
def bleed(o):    # colour under clear pixels comes from the form, so that small mips show no dark rim
    f = (o[..., 3] > 30).astype(np.float32)[..., None]; rgb = o[..., :3]*f; acc = rgb.copy(); w = f.copy()
    for s in (3, 9, 27, 81):
        n = cv2.GaussianBlur(rgb, (0, 0), s); d = cv2.GaussianBlur(f, (0, 0), s).reshape(f.shape); k = w < .02; acc = np.where(k & (d > 1e-3), n/np.maximum(d, 1e-3), acc); w = np.where(k & (d > 1e-3), 1, w)
    return np.dstack([acc, o[..., 3]])
os.makedirs(f'ship/{look}/Landforms', exist_ok=True); src = {}; done = 0
for s, fs in SHEETS.items():
    p = f'tex/{look}_Land_{s[-1]}.png'; new = forms_of(alpha_of(p), 4) if os.path.exists(p) else None; out = np.zeros((G*C, G*C, 4), np.float32); miss = []
    for i, f in enumerate(fs):
        cell = None
        if new is not None and (new[i][..., 3] > 128).mean() > .01: cell = new[i]
        elif f in OLD:
            n, k = OLD[f]; q = f'ship/{st}/{n}.png'
            if n not in src and os.path.exists(q): src[n] = cells(cv2.imread(q, -1), 3)
            if n in src: cell = src[n][k]; miss.append(f + '*')
        if cell is None: miss.append(f); continue
        r, c = divmod(i, G); out[r*C:(r+1)*C, c*C:(c+1)*C] = put(tone(cell, f)); done += 1
    cv2.imwrite(f'ship/{look}/Landforms/{s}.png', np.clip(bleed(out), 0, 255).astype(np.uint8)); print(look, s, 'old or borrowed (*) and missing:', ' '.join(miss) or 'none')
print(look, 'cells filled', done, 'of', sum(map(len, SHEETS.values())))
