"""Per creature: true-scale panel (current vs candidate, E S N), at 150 and 32 px/cell, and a 3x crop of each changed facing."""
import json, sys, re
from pathlib import Path
from PIL import Image
sys.path.insert(0, 'src/RimMandrake/Utils/art')
import facing_scale_lint as F
S = Path('/mnt/d/ClaudeWork/scratch/nsw')
import os
rows = {r['def'] + '|' + r['texPath']: r for r in json.load(open(S / os.environ.get('ROWS', 'rescale_rows.json')))}
fixed = json.load(open(S / os.environ.get('FIXES', 'fix_dry.json')))
skip = set(sys.argv[1:])
out = S / os.environ.get('PACKET', 'judge_packet')
out.mkdir(exist_ok=True)
by = {}
for x in fixed:
    by.setdefault((x['def'], x['texPath']), {})[x['facing']] = x
for (d, t), fx in by.items():
    if d in skip:
        continue
    r = rows[d + '|' + t]
    ds = r['drawSize']
    cur = {f: p for f, p in r['files'].items() if f in ('east', 'south', 'north')}
    cand = dict(cur)
    for f, x in fx.items():
        cand[f] = x['fixed']
    slug = d + '__' + Path(t).name
    for ppc in (max(150, round(300 / max(ds))), 32):
        F.sheet([(f"{slug} CURRENT", ds, cur), (f"{slug} CANDIDATE", ds, cand)], out / f"{slug}_{'play' if ppc == 32 else 'large'}_{ppc}ppc.png",
                px_per_cell=ppc, title=f"{d} {t} drawSize {ds} — true scale, {ppc} px per cell; red line = top of silhouette")
    for f, x in fx.items():
        if x['scale'] != 1.0:
            im = Image.open(x['fixed']).convert('RGBA')
            im.resize((im.width * 3, im.height * 3), Image.NEAREST).save(out / f"{slug}_{f}_candidate_3x.png")
    print(slug, d, {f: x['scale'] for f, x in fx.items()})
