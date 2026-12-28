#!/usr/bin/env python3
"""The night repaint of the Wastes: which biome each Wastes tile past the terminator becomes.

Run: python3 make_plan.py          writes tiles.csv, extras.csv, before.png and after.png beside this file (about 40 s)
     python3 make_plan.py check    reads tiles.csv back and tests the promises of ../wastes_night_repaint_plan_2026-12-28.md

It reads the save in git (world/ASHKARR_DEV_START_2026-10-21_REPAINT.rws) and changes no world file. The plan page says why
each rule is as it is. Every number that a person might want to change is a named constant.
"""
import argparse, collections, csv, hashlib, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '../../..'))
SAVE = os.path.join(ROOT, 'world/ASHKARR_DEV_START_2026-10-21_REPAINT.rws')
sys.path.insert(0, os.path.join(ROOT, 'src/RimMandrake/Utils'))

TERMINATOR = 90.0            # degrees from the point under the sun: past it nothing dries
SMALLEST = 5                 # a patch of new ground under this many tiles joins what stands round it
SPECKS = 25                  # so few tiles, at most, may join a land that is not colder, because they lie inside it
GAPING_DOOM = 2403           # 32.12N 94.76E: Junker ground, never painted here
SEPT9 = 'd601c0a1311'        # the commit of Sept 9 2026 that turned cold desert into Wastes with no word of the user
WASTES, ABYSS, ROT, ICE, BLUE = 'RM_Wastes', 'RM_Abyss', 'RM_TheRot', 'RM_SleepingIce', 'RM_BlueDesert'
NAME = {WASTES: 'Wastes', ABYSS: 'Abyss', ROT: 'the Rot', ICE: 'Sleeping Ice', BLUE: 'Blue Desert'}
TARGETS = (ABYSS, ROT, ICE)
SEA = ('RM_TwilightSea', 'RM_GreySea', 'RM_TheScald', 'RM_TheChill')
NEVER = 1e6
BESIDE = 3                   # a patch of new ground lies at most this many steps from ground that is that biome today
FAR = 0.09                   # what one step away from today's ground of a biome costs: new ground grows out of the old
WILD = 0.35                  # how far slow waves push a border to and fro, so that it does not follow a line of equal heat
UNLIKE = 0.30                # what each neighbour of another kind costs: it makes patches out of single tiles
# How badly a biome fits a tile, by the heat of the ground in degrees C (0 = it belongs there) ...
HEAT = {ABYSS: [(-26, 1.2), (-14, .6), (-10, .1), (-2, 0), (2, .2), (6, .7), (14, 1.3)],
        ROT: [(-26, .9), (-10, .9), (-2, .8), (2, .35), (5, 0), (14, 0)],          # it drinks the moist air that comes over the edge of night
        ICE: [(-26, 0), (-12, 0), (-8, .25), (-4, .7), (-2, 1.5)]}                 # ice needs frost: never above -2
# ... and by the shape of the land (flat, small hills, large hills, mountains): crags stand on hills, ice and fungus lie in the low places
HILLS = {ABYSS: (.35, .1, -.2, -.4), ROT: (0, 0, .1, .3), ICE: (-.2, 0, .3, .6)}


def waves(vec):
    """Three slow, fixed noises over the globe, one for each target, each between about -1 and 1."""
    rng = np.random.default_rng(12); out = []
    for _ in TARGETS:
        d = rng.normal(size=(9, 3)); d *= (rng.uniform(9, 26, 9) / np.linalg.norm(d, axis=1))[:, None]
        out.append(np.sin(vec @ d.T + rng.uniform(0, 6.283, 9)).sum(1) / 4.0)
    return dict(zip(TARGETS, out))


def misfit(biome, heat, hill):
    if biome == ICE and heat > -2: return NEVER
    return float(np.interp(heat, [p[0] for p in HEAT[biome]], [p[1] for p in HEAT[biome]])) + HILLS[biome][min(max(int(hill), 1), 4) - 1]


class World(object):
    def __init__(self):
        import worldview
        v = worldview.PlanetView(SAVE)
        self.v, self.n, self.biome, self.heat = v, v.n, [str(b) for b in v.biome], np.asarray(v.temp, float)
        self.hill = np.asarray(v.hilly, int)
        g = v.geom
        self.vec, self.lat, self.lon = g.vec, g.lat, g.lon
        self.arc = np.degrees(np.arccos(np.clip(g.vec[:, 0], -1, 1)))              # the sun stands over 0N 0E
        self.nb = [g.neighbours(t) for t in range(v.n)]
        names = {f['index']: f['name'] for f in v.features}
        self.region = [names.get(int(i), '') for i in v.feature_idx]
        self.places = {s['tile']: s['name'] for s in v.settlements}
        self.places.update({m['tile']: m['name'] for m in v.landmarks if m['tile'] not in self.places})


def steps_from(w, biome):
    """{tile: how many steps to the nearest ground that is this biome today}."""
    steps = dict.fromkeys((t for t in range(w.n) if w.biome[t] == biome), 0); ring = list(steps)
    while ring: ring = [u for t in ring for u in w.nb[t] if u not in steps and not steps.update({u: steps[t] + 1})]
    return steps


def plan(w):
    """{tile: new biome} for every Wastes tile past the terminator."""
    dark = [t for t in range(w.n) if w.biome[t] == WASTES and w.arc[t] > TERMINATOR]
    wave = waves(w.vec); todo, own = set(dark), {t: dict.fromkeys(TARGETS, 0.0) for t in dark}
    away = {b: steps_from(w, b) for b in TARGETS}
    for b in TARGETS:
        steps = away[b]
        for t in dark: own[t][b] = misfit(b, w.heat[t], w.hill[t]) + FAR * steps[t] + WILD * float(wave[b][t])
    new = {t: min(TARGETS, key=own[t].get) for t in dark}
    kind = lambda t: new.get(t, w.biome[t])
    allowed = lambda t, b: own[t][b] < NEVER
    for _ in range(30):                                  # each tile weighs its own fit against its neighbours, until nothing moves
        moved = 0
        for t in dark:
            near = collections.Counter(kind(u) for u in w.nb[t] if u in todo or kind(u) in TARGETS)
            best = min(TARGETS, key=lambda b: (own[t][b] - UNLIKE * near[b], b != new[t]))
            if best != new[t]: new[t] = best; moved += 1
        if not moved: break
    for patch in patches(w, dark, kind):                 # ground of a biome that stands nowhere near goes to one that does
        mine = kind(next(iter(patch))); reach = {b: min(away[b][t] for t in patch) for b in TARGETS}
        if mine not in TARGETS or reach[mine] <= BESIDE: continue
        for t in patch & todo: new[t] = min((b for b in TARGETS if allowed(t, b)), key=lambda b: (reach[b] > BESIDE, reach[b] if reach[b] > BESIDE else own[t][b]))
    for _ in range(6):                                   # small patches join what stands round them
        moved = False
        for patch in patches(w, dark, kind):
            if len(patch) >= SMALLEST: continue
            mine = kind(next(iter(patch)))
            round_ = collections.Counter(kind(u) for t in patch for u in w.nb[t] if u not in patch)
            can = [b for b in TARGETS if b != mine and round_[b] and all(allowed(t, b) for t in patch if t in todo)] or \
                [b for b in round_ if b not in SEA + (WASTES,) + TARGETS]      # a speck inside another land joins that land
            if not can: continue
            to = max(can, key=lambda b: (round_[b], b))
            for t in patch & todo: new[t] = to
            moved = True
        if not moved: break
    return new


def patches(w, tiles, kind):
    """Every connected patch of one biome that holds one of these tiles, with the ground that was there before counted in."""
    seen, out = set(), []
    for t in tiles:
        if t in seen: continue
        b, patch, todo = kind(t), {t}, [t]
        while todo:
            for u in w.nb[todo.pop()]:
                if u not in patch and kind(u) == b: patch.add(u); todo.append(u)
        seen |= patch; out.append(patch)
    return out


def sept9():
    """The tiles that the commit of Sept 9 2026 turned into Wastes, read from git."""
    path = 'world/ASHKARR_WORLDMAP_tiles.csv'; get = lambda rev: {r['tile']: r['biome'] for r in csv.DictReader(
        subprocess.run(['git', '-C', ROOT, 'show', '%s:%s' % (rev, path)], check=True, capture_output=True, text=True).stdout.splitlines())}
    old, new = get(SEPT9 + '~1'), get(SEPT9)
    return {int(t) for t, b in new.items() if 'Wasteland' in b and 'Wasteland' not in old.get(t, '')}


def extras(w, new):
    """What the painter must decide by hand: tile, what it is now, what I propose, why."""
    out, dark = [], set(new)
    for t in range(w.n):
        if w.biome[t] in (WASTES, *TARGETS, BLUE) or w.arc[t] <= TERMINATOR or t in dark: continue
        c = collections.Counter(new[u] for u in w.nb[t] if u in dark and new[u] in TARGETS)
        if w.biome[t] == 'RM_LongShade' and sum(c.values()) >= 4:
            out.append((t, c.most_common(1)[0][0], 'a lone Long Shade tile; the repaint closes round it'))
    for t in range(w.n):
        if w.biome[t] == WASTES and w.arc[t] <= TERMINATOR:
            c = collections.Counter(new[u] for u in w.nb[t] if u in dark and new[u] in TARGETS)
            if c and int.from_bytes(hashlib.sha256(b'edge%d' % t).digest()[:2], 'big') % 2 == 0:
                out.append((t, c.most_common(1)[0][0], 'day-side Wastes on the cut line; painting it breaks the straight edge'))
    return out


# ---------------------------------------------------------------------------------------------------- pictures
LOUD = {WASTES: (226, 190, 40), ABYSS: (92, 82, 150), ROT: (70, 150, 96), ICE: (120, 196, 232), BLUE: (52, 104, 190)}
DAY, NIGHT, WATER = (232, 226, 214), (196, 194, 200), (170, 186, 196)
SIZE, REACH, TOP, SIDE = 1500, 132.0, 84, 430


def font(s, bold=False): return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf' % ('-Bold' if bold else ''), s)


def nearest(w):
    """The tile under each pixel of a disc centred on the point under the sun, north up; -1 outside the disc."""
    y, x = np.mgrid[0:SIZE, 0:SIZE]; x = (x + .5) / SIZE * 2 - 1; y = 1 - (y + .5) / SIZE * 2
    r = np.hypot(x, y); a = np.radians(r * REACH); s = np.where(r > 0, np.sin(a) / np.maximum(r, 1e-9), 0)
    q = np.stack([np.cos(a), y * s, x * s], -1).astype('f4').reshape(-1, 3); v = w.vec.astype('f4').T
    near = np.concatenate([(q[i:i + 8192] @ v).argmax(1) for i in range(0, len(q), 8192)]).reshape(SIZE, SIZE)
    near[r > 1] = -1
    return near


def picture(path, title, sub, w, near, kind, changed, legend):
    base = np.array([LOUD.get(kind(t)) or (WATER if kind(t) in SEA else NIGHT if w.arc[t] > TERMINATOR else DAY) for t in range(w.n)] + [(255, 255, 255)], 'u1')
    img = base[near]
    if changed:                                          # a dark line round all the ground that changes
        m = np.array([t in changed for t in range(w.n)] + [False])[near]; e = np.zeros_like(m)
        e[1:] |= m[1:] != m[:-1]; e[:, 1:] |= m[:, 1:] != m[:, :-1]; img[e & (near >= 0)] = (30, 20, 20)
    im = Image.new('RGB', (SIZE + SIDE, SIZE + TOP), (255, 255, 255)); im.paste(Image.fromarray(img), (0, TOP)); d = ImageDraw.Draw(im)
    c, k = SIZE / 2, SIZE / 2 / REACH
    n = 180
    for i in range(0, n, 2):
        a, b = 2 * np.pi * i / n, 2 * np.pi * (i + 1) / n
        d.line([(c + 90 * k * np.cos(a), TOP + c + 90 * k * np.sin(a)), (c + 90 * k * np.cos(b), TOP + c + 90 * k * np.sin(b))], fill=(170, 30, 30), width=3)
    d.ellipse([c - 7, TOP + c - 7, c + 7, TOP + c + 7], outline=(20, 20, 20), width=3)
    say = lambda txt, x, y, s=20, bold=False: d.text((x, y), txt, font=font(s, bold), fill=(15, 15, 15), anchor='mm', stroke_width=3, stroke_fill=(255, 255, 255))
    say('sun overhead', c, TOP + c + 26)
    for lab in ('Cinders', 'Blight', 'Salt', 'Glass Reach', 'Ashen Wastes', 'Scour', 'Knuckles', 'Sinkground', 'Gray Crags', 'Sunreach', 'Nightspill'):
        on = [t for t in range(w.n) if w.region[t] == lab]
        if not on: continue
        v = w.vec[on].mean(0); v = v / np.linalg.norm(v); a = np.degrees(np.arccos(np.clip(v[0], -1, 1))); h = np.hypot(v[1], v[2]) or 1
        if a < REACH - 4: say(lab, c + a * k * v[2] / h, TOP + c - a * k * v[1] / h, 17)
    v = w.vec[GAPING_DOOM]; a = w.arc[GAPING_DOOM]; h = np.hypot(v[1], v[2]); gx, gy = c + a * k * v[2] / h, TOP + c - a * k * v[1] / h
    d.ellipse([gx - 9, gy - 9, gx + 9, gy + 9], outline=(200, 0, 0), width=4); say('Gaping Doom', gx - 74, gy - 16, 17, True)
    d.text((20, 10), title, font=font(32, True), fill=(20, 20, 20)); d.text((20, 52), sub, font=font(20), fill=(60, 60, 60))
    x0, yy = SIZE + 10, TOP + 20
    for col, txt in legend:
        d.rectangle([x0, yy, x0 + 46, yy + 28], fill=col, outline=(90, 90, 90)); d.text((x0 + 58, yy + 14), txt, font=font(18), fill=(20, 20, 20), anchor='lm'); yy += 34 + 22 * txt.count('\n')
    yy += 12; [d.line([(x0 + i, yy), (x0 + i + 11, yy)], fill=(170, 30, 30), width=3) for i in (0, 17, 35)]; d.text((x0 + 58, yy), 'edge of night:\nday inside, night outside', font=font(18), fill=(20, 20, 20), anchor='lm')
    if changed: yy += 50; d.rectangle([x0, yy - 12, x0 + 46, yy + 14], outline=(30, 20, 20), width=2); d.text((x0 + 58, yy), 'ground of this plan', font=font(18), fill=(20, 20, 20), anchor='lm')
    yy += 44; d.ellipse([x0 + 14, yy - 9, x0 + 32, yy + 9], outline=(200, 0, 0), width=4); d.text((x0 + 58, yy), 'Gaping Doom: must stay\nin Junker ground', font=font(18), fill=(20, 20, 20), anchor='lm')
    d.text((x0, yy + 60), 'The disc ends 42 degrees past the edge\nof night; the plan touches nothing beyond it.\nNorth is up. Names are regions.', font=font(17), fill=(70, 70, 70))
    im.save(path)


def main():
    w = World(); new = plan(w); old = sept9(); ex = extras(w, new)
    with open(os.path.join(HERE, 'tiles.csv'), 'w', newline='') as f:
        o = csv.writer(f, lineterminator='\n'); o.writerow('tile,biome,was,lat,lon,degrees_from_sun,heat_c,region,painted_on_sept_9,place'.split(','))
        for t in sorted(new):
            o.writerow([t, new[t], w.biome[t], '%.2f' % w.lat[t], '%.2f' % w.lon[t], '%.2f' % w.arc[t], '%.1f' % w.heat[t], w.region[t], 'yes' if t in old else 'no', w.places.get(t, '')])
    with open(os.path.join(HERE, 'extras.csv'), 'w', newline='') as f:
        o = csv.writer(f, lineterminator='\n'); o.writerow('tile,biome,was,degrees_from_sun,heat_c,region,why'.split(','))
        for t, b, why in ex: o.writerow([t, b, w.biome[t], '%.2f' % w.arc[t], '%.1f' % w.heat[t], w.region[t], why])
    near = nearest(w); kind = lambda t: new.get(t, w.biome[t])
    words = [(LOUD[WASTES], 'Wastes'), (LOUD[ABYSS], 'Abyss: cold crags'), (LOUD[ROT], 'the Rot: fungus land'), (LOUD[ICE], 'Sleeping Ice'), (LOUD[BLUE], 'Blue Desert')] + \
        [(DAY, 'other land by day'), (NIGHT, 'other land by night'), (WATER, 'sea')]
    picture(os.path.join(HERE, 'before.png'), 'The Wastes today', '%d tiles; %d of them lie on the night side' % (w.biome.count(WASTES), len(new)), w, near, lambda t: w.biome[t], set(new), words)
    c = collections.Counter(new.values())
    picture(os.path.join(HERE, 'after.png'), 'The Wastes after the repaint', '%d tiles, all by day; the night tiles become ' % (w.biome.count(WASTES) - len(new)) + ', '.join('%s %d' % (NAME[b], c[b]) for b in TARGETS) + ', other land beside them %d' % sum(c[b] for b in c if b not in TARGETS), w, near, kind, set(new), words)
    report(w, new, ex)


def report(w, new, ex):
    c = collections.Counter(new.values()); print('repainted', len(new), dict(c))
    heat = {b: sorted(w.heat[t] for t in new if new[t] == b) for b in c}
    for b, h in heat.items(): print(NAME.get(b, b), 'heat %.0f to %.0f, middle %.0f' % (h[0], h[-1], h[len(h) // 2]))
    kind = lambda t: new.get(t, w.biome[t])
    p = sorted((len(x) for x in patches(w, list(new), kind))); print('patches', len(p), 'smallest', p[:8])
    print('regions', collections.Counter((w.region[t], NAME.get(new[t], new[t])) for t in new).most_common(60))
    print('places', [(t, w.places[t], NAME.get(new[t], new[t])) for t in new if t in w.places])
    print('extras', collections.Counter(e[2] for e in ex))
    print('cut line: day Wastes tiles that touch new ground', sum(1 for t in range(w.n) if kind(t) == WASTES and any(u in new for u in w.nb[t])))


def check():
    """RED when tiles.csv breaks a promise of the plan page, or no longer fits the save."""
    w = World()
    with open(os.path.join(HERE, 'tiles.csv'), newline='') as f:
        rows = list(csv.DictReader(f))
    new = {int(r['tile']): r['biome'] for r in rows}
    invalid = sorted(t for t in new if not 0 <= t < w.n)
    if invalid:
        print('RED: tile IDs outside the save:', ', '.join(map(str, invalid)))
        sys.exit(1)
    bad = []
    want = lambda ok, say: None if ok else bad.append(say)
    dark = {t for t in range(w.n) if w.biome[t] == WASTES and w.arc[t] > TERMINATOR}
    want(len(rows) == len(new), 'a tile stands twice in the list')
    want(set(new) == dark, 'the list and the night tiles of the Wastes in the save differ by %d' % len(set(new) ^ dark))
    want(sum(b not in TARGETS for b in new.values()) <= SPECKS, 'more than %d tiles join a land that is not colder' % SPECKS)
    want(not set(new.values()) & set(SEA + (WASTES,)), 'a tile becomes sea or stays Wastes')
    want(GAPING_DOOM not in new, 'the Gaping Doom would leave Junker ground')
    want(not any(b == ICE and w.heat[t] > -2 for t, b in new.items()), 'ice would lie on ground without frost')
    kind = lambda t: new.get(t, w.biome[t])
    small = [p for p in patches(w, list(new), kind) if len(p) < SMALLEST]
    want(not small, '%d patches are smaller than %d tiles' % (len(small), SMALLEST))
    away = {b: steps_from(w, b) for b in TARGETS}
    for p in patches(w, list(new), kind):
        b = kind(next(iter(p))); reach = {x: min(away[x][t] for t in p) for x in TARGETS}
        want(b not in TARGETS or reach[b] <= max(BESIDE, min(reach.values())), 'a patch of %d tiles becomes %s, which stands nowhere near' % (len(p), NAME.get(b, b)))
    for b in TARGETS: want(sum(v == b for v in new.values()) >= 100, '%s gets hardly any ground' % NAME[b])
    old = sept9(); left = [t for t in old if kind(t) == WASTES]
    want(not left, '%d tiles of Sept 9 stay Wastes' % len(left))
    for s in bad: print('RED:', s)
    print('RED' if bad else 'GREEN: tiles.csv keeps the promises of the plan page (%d tiles)' % len(new)); sys.exit(bool(bad))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('what', nargs='?', choices=('make', 'check'), default='make')
    check() if ap.parse_args().what == 'check' else main()
