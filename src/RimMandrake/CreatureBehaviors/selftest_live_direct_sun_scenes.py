#!/usr/bin/env python3
"""Smoke selftest of src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py: each chain runs end to end against a toy
shade world (a fake bridge, this file's Fake), and each planted fault of the toy world turns some component FAIL.

What it proves: the scene code reaches every component without a harness error (a wrong name, a reply read in the wrong
shape), each chain's expectation can read PASS and FAIL, and an empty game (every call a bare success) reads no PASS.
What it does NOT prove: anything about the mod. The toy world is not Direct Sun: its numbers are made up, and no bar is
decided here. The bars are decided by the scenes in the live pass (design/concepts/DirectSun/version/live_plan.md).

    python3 src/RimMandrake/CreatureBehaviors/selftest_live_direct_sun_scenes.py
Exit 0: every chain PASS on the toy world, every planted fault caught, nothing PASS on an empty game. 1 otherwise.
"""
import collections
import contextlib
import io
import json
import math
import os
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path[:0] = [os.path.join(R, "src", "RimMandrake", "Utils"), os.path.join(R, "src", "RimMandrake", "Utils", "modcheck"), HERE]
import scene_empty_game as SE  # noqa: E402
import live_direct_sun_scenes as M  # noqa: E402
import live_direct_sun_angle as A  # noqa: E402
import live_tree_crowns as C  # noqa: E402
from suite import TestContext  # noqa: E402

BREAK = ""
pk = json.load(open(os.path.join(R, "design", "concepts", "DirectSun", "version", "small_list.json")))["packages"]
csvp = os.path.join(tempfile.mkdtemp(prefix="ds_tiles_"), "tiles.csv")
with open(csvp, "w") as f:
    # the columns jawa/world_tile_export writes (read live on Steve2, 2026-12-11: tile, lat, long, biome, ...)
    f.write("tile,lat,long,biome,temperature\n")
    for i in range(180):
        f.write("%d,%f,%f,Desert,%f\n" % (i, 0.0, i - 90, 15.0 * (i % 3) - 15.0))


def rects(ops):
    for op in (ops or '').split(';'):
        if ':' in op:
            d, r = op.split(':', 1); v = [int(x) for x in r.split(',')]
            if len(v) == 2: v += [1, 1]
            yield d, v
class Fake:
    def __init__(s):
        s.set = {}; s.pos = {}; s.n = 0; s.tile = None; s.biome = 'Desert'; s.weather = 'Clear'; s.conds = set()
        s.roof = set(); s.mroof_thick = set(); s.mroof_thin = set(); s.tents = set(); s.walls = set()
        s.rocks = set(); s.masts = set(); s.awnings = set(); s.trees = set(); s.lamps = set()
        s.sand = set(); s.paved = set(); s.worn = set(); s.goggles = set(); s.drafted = set()
        s.things = {}; s.panels = {}; s.harroks = set(); s.saves = {}; s.ticks = 0
        s.colonists = set(); s.idle = {}; s.big_trees = set(); s.kinds = {}; s.lamp_on = set(); s.tent_stuffs = []
        # the clock: test maps were generated at local night in visit 1 (hour 2.6); vanilla's sky glow follows it
        s.clock = 500000; s.hour = 2.6
    def day(s): return 6.0 <= s.hour <= 18.0
    CLOCK = (-5.0, -2.0)    # the base game's shadow vector by the clock in this toy world (a morning: west and south)
    def real_shade(s):     # RM_MapComponent_ShadeGrid.DrawsRealShade: the row, the grid, and a grid that casts along a sun
        return s.on('drawnShadeEnabled') and s.on('shadeGridEnabled') and s.on('directionalShadeEnabled')
    def on(s, f, d=True): v = s.set.get(f); return d if v is None else v.lower() == 'true'
    def elev(s): return 90.0 - abs((s.tile if s.tile is not None else 45) - 90.0)
    def weather_factor(s): return 0.5 if s.weather == 'Overcast' else 1.0
    def open_hot(s, pid): return s.elev() > 10 and s.biome != 'IceSheet'   # RM_ShadeHop.OpenSunIsHot of a herd animal
    def in_solid_lee(s, c):   # the cell lies down-sun of a wall or rock inside its lee (RM_SunHeatMath.CastInto)
        x, z = c; wl = s.lee_len(1.0)
        return s.on('directionalShadeEnabled') and any(z == b and 1 <= x - a <= wl for a, b in s.walls | s.rocks)
    def lee_len(s, h=1.0, at_least=0):
        # the real cast (RM_SunHeatMath.CastInto): the k-th cell down-sun is reached at t = k - 0.5 and is full shade
        # while t <= 0.75 x the shadow's length h x cot E, so a 1.0 wall at E 74.5 throws no lee (DirectSun visit 1:
        # lee exposure 1.00 at E high); lee-mode gear keeps at least one cell (BuildGearLayer)
        e = max(5.0, min(85.0, s.elev()))
        import math
        return max(at_least, int(0.75 * h / math.tan(math.radians(e)) + 0.5))
    def mband_len(s, x, z):
        # the row's gate is in_mountain_band's alone, so the mountain_row_dead mutant reaches the band (a second gate
        # here made it an equivalent mutant once the settings camp built its own massif, visit 1)
        # Count depth in mountain roof immediately up-sun (to the left, -x)
        depth = 0
        cx = x
        while (cx, z) in s.mroof_thick or (cx, z) in s.mroof_thin:
            depth += 1; cx -= 1
            if depth >= 16: break
        if depth <= 0: return 0
        e = max(5.0, min(85.0, s.elev()))
        import math
        h = 1.0 + min(11.0, 2.0 * (depth - 1))
        return max(1, int(round(h / math.tan(math.radians(e)))))
    def in_mountain_band(s, c):
        if not s.on('mountainShadeEnabled'): return False
        x, z = c
        if c in s.mroof_thick or c in s.mroof_thin: return False
        # Fixed default massif at x=95..98 for scene_settings_each_off (when no staged mroof exists)
        if not s.mroof_thick and not s.mroof_thin:
            return x == 100
        for d in range(1, 55):
            ux = x - d
            if (ux, z) in s.mroof_thick or (ux, z) in s.mroof_thin:
                bl = s.mband_len(ux, z)
                return d <= bl
        return False
    def cell(s, c):
        x, z = c; sh, cause, can, ex = 0.0, None, 0.0, 1.0
        grid = s.on('shadeGridEnabled')
        if not grid: return dict(x=x, z=z, shade=0, cause=None, canopy=0, exposure=1.0)
        if c in s.roof or c in s.mroof_thick or c in s.mroof_thin: sh, cause = 1.0, 'roof'
        elif any(abs(x - a) <= 1 and abs(z - b) <= 1 for a, b in s.tents | s.awnings): sh, cause = 0.85, 'shade tent'
        elif s.on('directionalShadeEnabled'):
            wl = s.lee_len(1.0); ml = s.lee_len(2.5, at_least=1)
            if any(z == b and 1 <= x - a <= wl for a, b in s.walls | s.rocks): sh, cause = 1.0, 'lee'
            elif s.on('sunShieldEnabled') and any(z == b and 1 <= x - a <= ml + 1 for a, b in s.masts): sh, cause = 1.0, 'lee'
        elif not s.on('directionalShadeEnabled') and any(abs(x - a) <= 2 and abs(z - b) <= 2 for a, b in s.walls): sh, cause = 1.0, 'lee'
        if s.on('treeCanopyShadeEnabled') and any(((a, b) in s.big_trees and abs(x - a - 1) <= 1 and abs(z - b) <= 1) or (
                (a, b) not in s.big_trees and z == b and 0 <= x - a <= 1) for a, b in s.trees):
            can = 1.0; sh = max(sh, 1.0); cause = cause or 'tree canopy'
        if s.in_mountain_band(c):
            # RM_MapComponent_ShadeGrid.ShadeCauseAt names the mountain when its band is as dark as the cast shade (a
            # rock's lee under the band reads 'mountain shade')
            sh = max(sh, 1.0); cause = 'mountain shade' if cause in (None, 'lee') else cause
        if s.on('movingShadeEnabled') and any(s.pos.get(h) and z == s.pos[h][1] and 1 <= x - s.pos[h][0] <= 2 for h in s.harroks):
            sh = max(sh, 0.9); cause = cause or 'moving shade'
        ex = 1.0 - sh
        if c in s.sand and c not in s.paved and s.on('sandGlareEnabled'): ex = max(ex, 0.3)
        return dict(x=x, z=z, shade=sh, cause=cause, canopy=can, exposure=ex)
    def hediffs(s, i):
        c = s.pos.get(i, (0, 0))
        hs = []
        if s.ticks >= 5000 and s.biome == 'Desert' and s.pawn_offset(i) > 25.0:
            hs.append({'def': 'Heatstroke', 'severity': 0.25})
        if s.on('sandGlareEnabled') and s.on('glareBlindEnabled') and c in s.sand and c not in s.paved and i not in s.goggles and s.cell(c)['exposure'] > 0.6:
            hs.append({'def': 'RM_GlareBlind', 'severity': 0.2})
        return hs

    def pawn_offset(s, pid):
        if not (s.on('sunHeatEnabled') and s.on('shadeGridEnabled')): return 0.0
        import math
        ex = s.cell(s.pos[pid])['exposure']
        if pid in s.worn and s.on('parasolShadeEnabled'): ex *= 0.1
        return 55.0 * math.sin(math.radians(s.elev())) * ex * s.weather_factor()
    def call(s, tool, **kw):
        if tool == BREAK: return {'success': True}
        # the fixed cast of every spawned colonist (scene_cast.fix, c7e479e279): a toy colonist can do every work
        if tool == 'jawa/set_pawn_backstory': return {'success': True, 'disabledWorkTypes': []}
        if tool == 'jawa/pawn_traits': return {'success': True, 'traits': []}
        if tool == 'jawa/running_mods': return {'success': True, 'packageIds': pk}
        if tool == 'jawa/static_call':
            m = kw['method']
            if m.startswith('get_'): return {'success': True, 'result': 'True'}
            if m == 'OpenSunIsHot':
                return {'success': True, 'result': 'True' if s.open_hot(kw['args'].split('|')[0]) else 'False'}
            if m == 'SunOffsetFor':
                pid = kw['args'].split('|')[0]
                return {'success': True, 'result': '%.4f' % s.pawn_offset(pid)}
            if m == 'DrawnShadowCells':
                spec = kw['args'].split('|', 1)[1] if '|' in kw['args'] else ''
                parts = []
                for pair in spec.split(';'):
                    if ',' not in pair: continue
                    x, z = (int(v) for v in pair.split(','))
                    a = 1.0 if (s.on('renderedCrownShadows') and s.on('shadeGridEnabled') and s.in_mountain_band((x, z))) else 0.0
                    if s.real_shade():   # RM_ShadeOverlayDrawers stamps the solids' lee and the gear at the grid's value
                        # by the solids' own lee (grid.SolidLee), not by the cell's named cause: a rock's lee inside the
                        # mountain's band reads 'mountain shade' but is stamped all the same (ArchSmall 2026-12-15: three
                        # drawn cells with renderedCrownShadows off, the real shade's lee under the band's first cells)
                        c = s.cell((x, z))
                        lee = c['cause'] in ('lee', 'shade tent') or s.in_solid_lee((x, z))
                        if lee and (x, z) not in s.roof:
                            a = max(a, c['shade'])
                        # the mast is three cells wide (RM_LongShadeMast size 3 x 1): the drawing stamps the caster's own
                        # square and the grid shades only the cells down-sun of it (DirectSun rehearsals 15 and 16,
                        # ArchSmall 2026-12-15: the cell one up-sun of the mast's centre drawn 0.9 while lit)
                        if any(z == b and abs(x - a0) <= 1 for a0, b in s.masts):
                            a = max(a, 0.9)
                    parts.append('%d,%d=%.3f' % (x, z, a))
                return {'success': True, 'result': ';'.join(parts)}
            if m == 'CrownShadowReport':
                bd = 50 if (s.on('renderedCrownShadows') and s.on('mountainShadeEnabled') and (s.mroof_thick or s.mroof_thin)) else 0
                pd = len(s.worn) if (s.real_shade() and s.on('parasolShadeEnabled')) else 0
                return {'success': True, 'result': 'enabled=%s built=0 drawn=0 meshes=%d rebuildMs=0.5 drawUsMean=10 frameMsMean=16 frames=5 bandBuilt=%d bandDrawn=%d realShade=%s parasolsDrawn=%d' % (
                    s.on('renderedCrownShadows'), 1 if bd else 0, bd, bd, s.real_shade(), pd)}
            if m == 'ShadowVectorReport':
                # the game's shadow vector: the grid's (east here) times cot E clamped where the real shade is drawn,
                # else the base game's clock vector (a fixed morning one in this toy world)
                real = s.real_shade()
                lph = 1.0 / max(1e-3, math.tan(math.radians(max(0.5, s.elev()))))
                cast = (min(15.0, max(0.25, lph)), 0.0) if real else s.CLOCK
                return {'success': True, 'result': 'castVect=%.4f,%.4f,1 clockVect=%.3f,%.3f gridDir=1,0 lph=%.4f offDeg=0 realShade=%s pinsShadow=%s current=True' % (
                    cast[0], cast[1], s.CLOCK[0], s.CLOCK[1], lph, real, real)}
            return {'success': True, 'result': '1.0'}
        if tool == 'jawa/read_paths':
            reads = json.loads(kw.get('reads') or '[]')
            out = []
            for r in reads:
                of, path = str(r.get('of') or ''), str(r.get('path') or '')
                if 'stellar' in path: out.append({'state': 'ok', 'v': 0})
                elif path == 'tickManager.ticksGameInt': out.append({'state': 'ok', 'v': s.clock})
                elif path == 'maps.Count':
                    out.append({'state': 'ok', 'v': 1 if (s.tile is None or getattr(s, 'home_dropped', False)) else 2})
                elif path.startswith('maps[') and path.endswith('tile.tileId'):
                    i = 0 if getattr(s, 'home_dropped', False) else 1
                    out.append({'state': 'ok', 'v': s.tile if (path.startswith('maps[%d]' % i) and s.tile is not None) else 0})
                elif path == 'ambientTemp' and of.startswith('thing:'):
                    pid = of.split(':', 1)[1]
                    base = (-15.0 if s.biome == 'IceSheet' else 32.0) - (20.0 if 'ColdSnap' in s.conds else 0.0)
                    air = 15.0 if (s.biome == 'RM_TheForge' and s.on('airHeatEnabled')) else 0.0   # the Forge's air heat
                    out.append({'state': 'ok', 'v': base + air + s.pawn_offset(pid)})
                elif path in ('def.graphicData.drawSize.x', 'def.plant.visualSizeRange.max'):
                    big = of.startswith('thing:TREE_') and tuple(int(v) for v in of.split('_')[1:3]) in s.big_trees
                    tree = of.startswith('thing:TREE_') or of.startswith('thing:T')
                    v = (3.8 if big else 1.0) if path.endswith('drawSize.x') else (1.0 if big else (2.0 if tree else 1.0))
                    out.append({'state': 'ok', 'v': v})
                elif 'GroundGlowAt' in path:
                    out.append({'state': 'ok', 'v': 1.0})
                else:
                    out.append({'state': 'ok', 'v': 18 * 3600000 + 5})
            return {'success': True, 'values': out}
        if tool == 'jawa/world_tile_export': return {'success': True, 'path': csvp}
        if tool == 'jawa/glow_at':   # the real tool: cells 'x,z;...' -> cells[{x, z, groundGlow}]
            out = []
            for tok in str(kw.get('cells') or '').split(';'):
                x, z = (int(v) for v in tok.split(','))
                out.append({'x': x, 'z': z, 'groundGlow': 1.0 if s.day() else 0.0})   # cast shade leaves vanilla's glow grid alone
            return {'success': True, 'cells': out, 'hour': s.hour, 'skyGlow': 1.0 if s.day() else 0.0}
        if tool == 'jawa/time_clock': return {'success': True, 'ticksGame': s.clock}
        if tool == 'jawa/time_set_ticks':
            if not kw.get('timeException') and s.colonists: return {'success': False, 'message': 'REFUSED: populated'}
            s.hour = (s.hour + (kw['ticks'] - s.clock) / 2500.0) % 24.0; s.clock = kw['ticks']
            return {'success': True, 'ticksGameAfter': s.clock}
        if tool == 'jawa/map_drop':
            had = 2 if s.tile is not None else 1
            if had == 2 and kw.get('mapIndex') == 0:   # the home map (tile 0) goes; the scene's map stays, now index 0
                s.home_dropped = True
                return {'success': True, 'mapCountBefore': 2, 'mapCountAfter': 1}
            s.tile = None
            return {'success': True, 'mapCountBefore': had, 'mapCountAfter': had - 1}
        if tool == 'jawa/world_tile_map_generate':
            s.home_dropped = False
            s.tile = kw['tile']; s.biome = kw.get('biome', 'Desert'); s.weather = 'Clear'; s.conds = set()
            s.roof.clear(); s.mroof_thick.clear(); s.mroof_thin.clear(); s.tents.clear(); s.walls.clear()
            s.rocks.clear(); s.masts.clear(); s.awnings.clear(); s.trees.clear(); s.lamps.clear()
            s.sand.clear(); s.paved.clear(); s.things.clear(); s.panels.clear(); s.harroks.clear(); s.ticks = 0
            s.big_trees = set(); s.idle = {}
            if s.biome in ('TropicalRainforest', 'RM_Greentide'):
                # a vanilla tree is drawn under 2 cells: its crown covers its trunk and the cell down-sun; a Greentide
                # tree is drawn near 4 cells (RM_Veluthar), its crown a 3 x 3 disc
                s.trees = {(10 + 2 * i, 10 + 2 * j) for i in range(8) for j in range(8)}
                if s.biome == 'RM_Greentide': s.big_trees = set(s.trees)
            return {'success': True, 'mapId': 7}
        if tool == 'jawa/map_info': return {'success': True, 'tile': s.tile, 'sizeX': 120, 'sizeZ': 120, 'mapId': 7}
        if tool == 'jawa/shadegrid_read':
            cells = [tuple(int(v) for v in c.split(',')) for c in (kw.get('cells') or '').split(';') if c]
            return {'success': True, 'present': True, 'sunHeatActive': True,
                    'shadeGrid': {'sunElevationDegrees': s.elev(), 'isDirectional': True, 'shadowDirX': 1.0, 'shadowDirZ': 0.0},
                    'cells': [s.cell(c) for c in cells]}
        if tool == 'jawa/weather_get':
            return {'success': True, 'weather': {'current': s.weather}, 'conditions': [{'def': c} for c in sorted(s.conds)]}
        if tool == 'jawa/game_condition':
            (s.conds.add if kw.get('action') == 'start' else s.conds.discard)(kw.get('condition')); return {'success': True}
        if tool == 'jawa/weather_set': s.weather = kw.get('weather', 'Clear'); return {'success': True}
        if tool == 'jawa/time_clock': return {'success': True, 'ticksGame': s.clock}
        if tool == 'jawa/safe_advance' and kw.get('record'):
            # a recorded run (live_direct_sun_scenes.recorded_run): the game writes each probe on the ticks it changed to
            # its record folder; this toy world reads the census of the recorded pawns each 30 ticks and writes a row
            # whenever a value changed, in the game's trace form (kind scene, run, seq)
            probes, t0, n, last = json.loads(kw['record']), s.clock, 0, {}
            ids = sorted({p['pawn'] for p in probes.values()})
            run, lines = 'fake_r%d' % s.clock, []
            def row(rec, tick, **more):
                lines.append(json.dumps(dict(kind='scene', run=run, seq=len(lines), rec=rec, tick=tick, **more), separators=(',', ':')))
            row('open', t0)
            for k in range(0, kw['ticks'] // 30 + 1):
                if k: s.call('jawa/safe_advance', ticks=30)
                got = {p['id']: p for p in s.call('jawa/pawn_census', ids=','.join(ids)).get('pawns') or []}
                for name, p in sorted(probes.items()):
                    c = got.get(p['pawn'])
                    v = None if c is None else c[p['f']] if p['f'] in ('x', 'z') else (
                        c.get('job') if p['f'] == 'def' else 1 + sorted({'Wander', 'Wait', 'RM_ShadeDash', c.get('job')}).index(c.get('job')))
                    if last.get(name, ()) != v:
                        last[name] = v; row('track', s.clock, name=name, st='ok' if c is not None else 'gone', v=v)
            left = t0 + kw['ticks'] - s.clock
            if left: s.call('jawa/safe_advance', ticks=left)
            row('close', s.clock, rows=len(lines), dropped=0)
            folder = tempfile.mkdtemp(prefix='ds_trace_')
            with open(os.path.join(folder, 'tps_0_fakesess_1.jsonl'), 'w') as f:
                f.write(''.join(l + '\n' for l in lines))
            return {'success': True, 'state': 'hit', 'executed': kw['ticks'], 'tickFrom': t0, 'tickTo': s.clock,
                    'scene': {'run': run, 'recordDir': folder, 'session': 'fakesess', 'stage': 'closed'}}
        if tool == 'jawa/safe_advance':
            s.ticks += kw.get('ticks', 0); s.clock += kw.get('ticks', 0); s.hour = (s.hour + kw.get('ticks', 0) / 2500.0) % 24.0
            return {'success': True, 'executed': kw.get('ticks', 0), 'state': 'done'}
        if tool == 'jawa/build_batch':
            for d, (x, z, w, h) in rects(kw['ops']):
                if d == 'RM_ShadeTent': s.tents.add((x, z)); s.tent_stuffs.append(kw.get('stuff'))
                elif d == 'Sandstone': s.rocks.add((x, z))
                elif d == 'RM_LongShadeMast': s.masts.add((x, z))
                elif d == 'RM_LureAwning': s.awnings.add((x, z)); s.tent_stuffs.append(kw.get('stuff'))
                elif d == 'SunLamp': s.lamps.add((x, z))
                elif d == 'SolarGenerator': s.n += 1; s.panels['G%d' % s.n] = (x, z)
                else: s.walls.add((x, z))
            return {'success': True}
        if tool == 'jawa/destroy_batch':
            # the real tool's parameters: rects ('x,z,w,h;...') and categories; it never names a def
            if 'rects' not in kw or 'rect' in kw or 'defName' in kw:
                return {'success': False, 'message': 'rects is required'}
            for r in kw['rects'].split(';'):
                rx, rz, rw, rh = (int(v) for v in r.split(','))
                for x in range(rx, rx + rw):
                    for z in range(rz, rz + rh): s.rocks.discard((x, z))
            return {'success': True}
        if tool == 'rimworld/set_time_speed': return {'success': True}
        if tool == 'jawa/set_roof_batch':
            for d, (x, z, w, h) in rects(kw['ops']):
                pts = {(x + i, z + j) for i in range(w) for j in range(h)}
                if d == 'None' or kw.get('roofDef') == 'None':
                    s.roof -= pts; s.mroof_thick -= pts; s.mroof_thin -= pts
                elif d == 'RoofRockThick': s.mroof_thick |= pts
                elif d == 'RoofRockThin': s.mroof_thin |= pts
                else: s.roof |= pts
            return {'success': True}
        if tool == 'jawa/set_terrain_batch':
            for d, (x, z, w, h) in rects(kw['ops']):
                pts = {(x + i, z + j) for i in range(w) for j in range(h)}
                if d == 'Sand': s.sand |= pts
                elif d == 'PavedTile': s.paved |= pts
                elif d == 'Soil': s.sand -= pts; s.paved -= pts
            return {'success': True}
        if tool == 'jawa/set_plants':
            for d, (x, z, w, h) in rects(kw['ops']):
                pts = {(x + i, z + j) for i in range(w) for j in range(h)}
                if kw.get('clearFirst', True) and d != 'CLEAR':   # the real tool clears the whole rect first
                    s.trees.difference_update(pts)
                    for k in [k for k, v in s.things.items() if k.startswith('C') and v[:2] in pts]:
                        del s.things[k]
                if d.startswith('Plant_') and not d.startswith('Plant_Tree') and any(
                        k.startswith('C') and v[:2] in pts for k, v in s.things.items()):
                    continue   # clearFirst=false sows additively: a cell that holds a plant refuses another
                if d == 'CLEAR':
                    pts = {(x + i, z + j) for i in range(w) for j in range(h)}
                    s.trees -= pts
                elif d.startswith('Plant_Tree'):
                    # a staged pine is grown and drawn 3 cells (the scenes' hc 0.5 x 3.0): a full 3 x 3 crown
                    s.trees.add((x, z)); s.big_trees.add((x, z)); s.n += 1; s.things['T%d' % s.n] = (x, z, d)
                elif d.startswith('Plant_') and any(abs(x - a) <= 1 and abs(z - b) <= 1 for a, b in s.tents):
                    pass   # the game sows no plant under a building (a 3 x 3 shade tent's footprint)
                elif d.startswith('Plant_'): s.n += 1; s.things['C%d' % s.n] = (x, z, d)
            return {'success': True, 'planted': 1}
        if tool == 'jawa/spawn_pawn':
            out = []
            for i in range(kw.get('count', 1)):
                s.n += 1; pid = 'P%d' % s.n; s.pos[pid] = (kw['x'], kw['z']); out.append({'id': pid}); s.kinds[pid] = kw.get('kindDef')
                if kw.get('kindDef') == 'RM_Harrok': s.harroks.add(pid)
                if kw.get('kindDef') == 'Colonist': s.colonists.add(pid)
            return {'success': True, 'pawns': out}
        if tool == 'jawa/pawn_gear':
            if kw.get('action') == 'wear':
                if 'Goggles' in str(kw.get('def') or ''): s.goggles.add(kw['pawn'])
                else: s.worn.add(kw['pawn'])
            return {'success': True}
        if tool == 'jawa/set_draft':
            if kw['pawnId'] in s.harroks:   # the real tool: an animal has no Pawn_DraftController
                return {'success': False, 'message': "'%s' has no Pawn_DraftController (not draftable)." % kw['pawnId']}
            (s.drafted.add if kw['drafted'] else s.drafted.discard)(kw['pawnId']); return {'success': True}
        if tool == 'jawa/pawn_get':
            i = kw['pawn']
            return {'success': True, 'pawns': [{'thingId': i, 'hediffs': s.hediffs(i)}]}
        if tool == 'jawa/pawn_census':
            ids = (kw.get('ids') or '').split(',')
            hot = s.elev() > 10 and s.biome != 'IceSheet'
            pawns = []
            for i in ids:
                if not i: continue
                c = s.pos.get(i, (0, 0))
                pawns.append({'id': i, 'x': c[0], 'z': c[1],
                              'job': 'RM_ShadeDash' if hot and s.on('shadeHopEnabled') else 'Wander'})
            return {'success': True, 'pawns': pawns}
        if tool == 'jawa/order_pawn':
            pid = kw['pawnId']; (x0, z0), (x1, z1) = s.pos[pid], (kw['x'], kw['z'])
            path = [(x, z0) for x in range(x0, x1 + 1)] if x1 >= x0 else [(x, z0) for x in range(x0, x1 - 1, -1)]
            if not kw.get('draft') and s.on('sunPathingEnabled') and z1 == z0:
                path = [(x0, z0), (x0, z0 + 1)] + [(x, z0 + 2) for x in range(x0, x1 + 1)] + [(x1, z0 + 1), (x1, z0)]
            if z1 != z0: path.append((x1, z1))
            s.walk = {pid: path}; s.pos[pid] = path[0]; return {'success': True}
        if tool == 'jawa/mod_settings_field':
            if kw.get('action') == 'set': s.set[kw['field']] = kw['value']; return {'success': True}
            return {'success': True, 'value': s.set.get(kw['field'], 'True')}
        if tool == 'jawa/mod_settings_fields' and str(kw.get('typeName')).endswith('RM_TheForgeSettings'):
            # the Forge's air heat (scene_air_heat_not_cooled): its rows, set by setField/setValue
            if kw.get('setField'): s.set[kw['setField']] = kw['setValue']; return {'success': True}
            return {'success': True, 'values': {'airHeatEnabled': s.set.get('airHeatEnabled', 'True'), 'airHeatC': '15'}}
        if tool == 'jawa/cell_temperature':
            heat = 15.0 if (s.biome == 'RM_TheForge' and s.on('airHeatEnabled')) else 0.0
            return {'success': True, 'outdoorTemp': 30.0 + heat, 'temperature': 30.0 + heat}
        if tool == 'jawa/get_defs':
            # the crowns scene expects the cause '<label> canopy'; this toy names every crown 'tree canopy'
            return {'success': True, 'defs': [{'defName': kw['defs'].split('/', 1)[1], 'found': True, 'label': 'tree'}]}
        if tool == 'jawa/mod_settings_fields':
            return {'success': True, 'values': {f: s.set.get(f, 'False' if f in ('decoyShadeEnabled', 'smokeHazeEffectsEnabled') else 'True') for f in kw['fields'].split(',')}}
        if tool == 'rimbridge/list_logs': return {'success': True, 'logs': [{'Sequence': 1}]}
        if tool == 'jawa/list_things':
            dn = kw.get('defName')
            if dn == 'SolarGenerator': return {'success': True, 'things': [{'id': k, 'x': v[0], 'z': v[1]} for k, v in s.panels.items()]}
            if dn == 'SunLamp': return {'success': True, 'things': [{'id': 'L_%d_%d' % c, 'x': c[0], 'z': c[1]} for c in sorted(s.lamps)]}
            if dn == 'RM_ShadeTent': return {'success': True, 'things': [{'id': 'TENT_%d_%d' % c, 'x': c[0], 'z': c[1]} for c in sorted(s.tents)]}
            if dn: return {'success': True, 'things': [{'id': k, 'x': v[0], 'z': v[1]} for k, v in s.things.items() if v[2] == dn]}
            if kw.get('rect'): return {'success': True, 'things': []}
            return {'success': True, 'things': [{'id': 'TREE_%d_%d' % (x, z), 'def': 'RM_Veluthar' if (x, z) in s.big_trees else 'Plant_TreeOak',
                                                 'x': x, 'z': z} for x, z in sorted(s.trees)] or
                    [{'id': 'T%d' % i, 'def': 'Plant_TreeOak', 'x': 10 + 3 * (i % 5), 'z': 10 + 3 * (i // 5)} for i in range(25)]}
        if tool == 'jawa/inspect_string':
            tid = kw.get('thingIds')
            if tid in s.panels:
                c = s.panels[tid]
                if s.on('shadeTakesLightEnabled') and s.on('shadeGridEnabled'):
                    # Check 3 cells around c for partial vs full shade
                    cs = [(c[0] + i, c[1] + j) for i in range(-1, 3) for j in range(-1, 3)]   # a 4x4 footprint
                    shs = [s.cell(p)['shade'] for p in cs]
                    mean_share = sum(1.0 - 0.6 * sh for sh in shs) / len(shs)
                    cause = next((s.cell(p)['cause'] for p in cs if s.cell(p)['shade'] > 0), None)
                else:
                    mean_share, cause = 1.0, None
                lines = ['Power output: %.0f W' % (1700.0 * mean_share if s.day() else 0.0)]
                if mean_share < 0.999 and cause:
                    lines.append('Shaded (%s): gets %.0f%% of the sun\'s light' % (cause, 100 * mean_share))
                return {'success': True, 'things': [{'inspect': lines}]}
            v = s.things.get(tid)
            if v:
                c = (v[0], v[1]); cell = s.cell(c)
                own_tree = v[2].startswith('Plant_Tree')
                # a sun lamp lights only when powered: no generator stands in a scene (DirectSun rehearsal on Steve1
                # 2026-12-12: the lamp row grew at 16 %, the lee's rate, against the open's 40 %)
                lamp_near = any(abs(c[0] - lx) <= 2 and abs(c[1] - lz) <= 2 for lx, lz in s.lamps & s.lamp_on)
                sh = 0.0 if own_tree else cell['shade']
                share = 1.0 if (lamp_near or not (s.on('shadeTakesLightEnabled') and s.on('shadeGridEnabled'))) else (1.0 - 0.6 * sh)
                if not s.day() and not lamp_near: share = 0.0     # resting: vanilla's sky glow is 0 at local night
                lines = ['Growth: 30%', 'Growth rate: %.0f%% (temperature growth multiplier 95%%)' % (100.0 * share)]
                if share < 0.999 and cell['cause'] and not own_tree:
                    lines.append('Shaded (%s): gets %.0f%% of the sun\'s light' % (cell['cause'], 100 * share))
                return {'success': True, 'things': [{'inspect': lines}]}
            return {'success': True, 'things': [{'inspect': ['Growth: 30%', 'Growth rate: 100%']}]}
        if tool == 'jawa/power_net':
            c = tuple(int(v) for v in kw['thing'].split('_')[1:3])
            if kw.get('forcePowerOn') is not None and c in s.lamps:
                (s.lamp_on.add if kw['forcePowerOn'] else s.lamp_on.discard)(c)
            return {'success': True, 'isPowerTrader': True, 'powerOnAfter': c in s.lamp_on, 'powerOnBefore': c in s.lamp_on}
        if tool == 'jawa/architect_designator_visible': return {'success': True, 'rows': [{'drawn': s.on('decoyShadeEnabled', False)}]}
        if tool == 'jawa/get_roof_batch':
            if s.mroof_thick or s.mroof_thin:
                ops = []
                if s.mroof_thick: ops.append('RoofRockThick:10,10,16,16')
                if s.mroof_thin: ops.append('RoofRockThin:10,50,3,12')
                return {'success': True, 'ops': ';'.join(ops)}
            z0 = int(kw['rects'].split(',')[1])
            return {'success': True, 'ops': ';'.join('RoofRockThick:95,%d,4,1' % z for z in range(z0, z0 + 40) if 30 <= z <= 90)}
        if tool == 'rimworld/jump_camera_to_cell': s.cam = (kw['x'], kw['z']); return {'success': True}
        # the real reply (read live on ArchBig 2026-12-12): the cell under the camera is mapPosition {x, z}, no top-level x
        if tool == 'rimworld/get_camera_state':
            x, z = getattr(s, 'cam', (50, 50))
            return {'success': True, 'mapIndex': 1, 'rootSize': 24.0, 'mapPosition': {'x': x, 'z': z}}
        if tool == 'rimworld/save_game':
            s.saves[kw['saveName']] = (set(s.mroof_thick), set(s.mroof_thin), set(s.tents), set(s.walls))
            return {'success': True}
        if tool == 'rimworld/load_game_ready':
            if kw['saveName'] in s.saves:
                s.mroof_thick, s.mroof_thin, s.tents, s.walls = (set(x) for x in s.saves[kw['saveName']])
                return {'success': True}
            return {'success': False}
        if tool == 'jawa/map_comp_timing':
            return {'success': True, 'components': [{'type': 'RimMandrake.CreatureBehaviors.RM_MapComponent_ShadeGrid', 'maxMs': 4.2}]}
        return {'success': True}
    def stepwalk(s):
        for pid, path in list(getattr(s, 'walk', {}).items()):
            i = path.index(s.pos[pid]) if s.pos[pid] in path else 0
            if i + 1 < len(path): s.pos[pid] = path[i + 1]
F = Fake
orig = F.call
def wander(s, ticks):
    """An undrafted colonist with no order seeks shade on a hot map after a long idle (the mod's own shade seeking), and
    a harrok wanders: DirectSun visit 1, Steve2 2026-12-11, the settings camp's and the path scene's colonists left their
    cells, and the readout scene's harrok left its spawn cell."""
    walking = set(getattr(s, 'walk', {}))
    for pid in list(s.colonists):
        if pid in s.drafted or pid in walking or pid not in s.pos:
            continue
        s.idle[pid] = s.idle.get(pid, 0) + ticks
        here = s.pos[pid]
        if s.idle[pid] < 120 or s.cell(here)['exposure'] <= 0.5:
            continue
        near = sorted((max(abs(x - here[0]), abs(z - here[1])), (x, z)) for x in range(here[0] - 12, here[0] + 13)
                      for z in range(here[1] - 12, here[1] + 13) if s.cell((x, z))['shade'] > 0)
        if near:
            s.pos[pid] = near[0][1]
    if ticks >= 1000:
        for h in s.harroks:
            if h in s.pos and h not in walking:
                s.pos[h] = (s.pos[h][0], s.pos[h][1] + 3)
def call(s, tool, **kw):
    if tool == 'jawa/safe_advance':
        s.stepwalk()
        wander(s, kw.get('ticks', 0))
    return orig(s, tool, **kw)
F.call = call


def run(fake_cls):
    out = []
    for n, fn in M.suite.chains:
        g = fake_cls()
        if n == "scene_forest_floor":
            g.trees = {(10 + 2 * i, 10 + 2 * j) for i in range(8) for j in range(8)}
        t = TestContext(g)
        with SE._VirtualClock():
            fn(t)
        if not t.components:
            out.append((n, "chain_coverage", "UNMEASURED", "no components recorded"))
        out += [(n, c.name, c.verdict, str(c.detail)[:170]) for c in t.components]
    return out


def silent_chain_is_reported():
    with patch.object(M.suite, "chains", [("silent_scene", lambda t: None)]):
        rows = run(Fake)
    assert rows == [("silent_scene", "chain_coverage", "UNMEASURED", "no components recorded")], rows


def cover_without_walk_out():
    chain = dict(M.suite.chains)["scene_cover_at_two_heights"]
    t = TestContext(Fake())
    with SE._VirtualClock(), patch.object(M, "walk_trace", return_value=[]), patch.object(
        M, "set_rows", wraps=M.set_rows
    ) as writes:
        chain(t)
    rows = {c.name: c for c in t.components}
    high = rows["cover_high_sun"]
    foil = rows["foil_parasol_row_off"]
    assert high.verdict == "UNMEASURED" and "did not reach" in high.detail, high.detail
    assert foil.verdict == "UNMEASURED", foil.detail
    assert not writes.called, "the parasol foil attempted to change a setting without a high-sun fixture"


MUT = {
 'roof_leaks': ("if c in s.roof or c in s.mroof_thick or c in s.mroof_thin: sh, cause = 1.0, 'roof'", "if c in s.roof: sh, cause = 0.0, None"),
 'parasol_ignored': ("if pid in s.worn and s.on('parasolShadeEnabled'): ex *= 0.1", "pass"),
 'parasol_row_dead': ("if pid in s.worn and s.on('parasolShadeEnabled'): ex *= 0.1", "if pid in s.worn: ex *= 0.1"),
 'decoy_visible': ("'rows': [{'drawn': s.on('decoyShadeEnabled', False)}]", "'rows': [{'drawn': True}]"),
 'mountain_row_dead': ("if not s.on('mountainShadeEnabled'): return False", "if False: return False"),
 'mountain_takes_lee': ("if any(z == b and 1 <= x - a <= wl for a, b in s.walls | s.rocks): sh, cause = 1.0, 'lee'",
                        "if s.on('mountainShadeEnabled') and any(z == b and 1 <= x - a <= wl for a, b in s.walls | s.rocks): sh, cause = 1.0, 'lee'"),
 'light_row_dead': ("if s.on('shadeTakesLightEnabled') and s.on('shadeGridEnabled'):", "if s.on('shadeGridEnabled'):"),
 'canopy_row_dead': ("if s.on('treeCanopyShadeEnabled') and any(", "if any("),
 'dash_row_dead': ("if hot and s.on('shadeHopEnabled')", "if hot"),
 'dash_gentle': ("hot = s.elev() > 10 and s.biome != 'IceSheet'", "hot = True"),
 'drafted_detours': ("if not kw.get('draft') and s.on('sunPathingEnabled') and z1 == z0", "if s.on('sunPathingEnabled') and z1 == z0"),
 'no_detour': ("if not kw.get('draft') and s.on('sunPathingEnabled') and z1 == z0", "if False"),
 'overcast_ignored': ("def weather_factor(s): return 0.5 if s.weather == 'Overcast' else 1.0", "def weather_factor(s): return 1.0"),
 'mast_row_dead': ("elif s.on('sunShieldEnabled') and any(z == b and 1 <= x - a <= ml + 1 for a, b in s.masts):", "elif any(z == b and 1 <= x - a <= ml + 1 for a, b in s.masts):"),
 'moving_row_dead': ("if s.on('movingShadeEnabled') and any(s.pos.get(h)", "if any(s.pos.get(h)"),
 'drawn_row_dead': ("a = 1.0 if (s.on('renderedCrownShadows') and s.on('shadeGridEnabled') and s.in_mountain_band((x, z))) else 0.0",
                    "a = 1.0 if s.in_mountain_band((x, z)) else 0.0"),
 'glare_hits_paved': ("if s.on('sandGlareEnabled') and s.on('glareBlindEnabled') and c in s.sand and c not in s.paved",
                      "if s.on('sandGlareEnabled') and s.on('glareBlindEnabled') and c in s.sand"),
 'tick_cost_spike': ("'maxMs': 4.2", "'maxMs': 78.5"),
 # the three chains that ran as scripts before the quiet range (scene_sun_stands_still, scene_air_heat_not_cooled,
 # scene_crown_disc_and_felling): the sun drifts with the clock; the Forge's air heat moves the sun's exposure; a
 # felled crown stays
 'sun_drifts': ("'sunElevationDegrees': s.elev(), 'isDirectional'",
                "'sunElevationDegrees': s.elev() + (s.clock - 500000) / 30000.0, 'isDirectional'"),
 'air_heat_moves_exposure': ("        ex = 1.0 - sh\n",
                             "        ex = 1.0 - sh - (0.2 if s.biome == 'RM_TheForge' and s.on('airHeatEnabled') else 0.0)\n"),
 'shade_takes_air_heat': ("                    air = 15.0 if (s.biome == 'RM_TheForge' and s.on('airHeatEnabled')) else 0.0",
                          "                    air = 0.0  # planted: the air heat never reaches a colonist's felt temperature"),
 'felled_crown_stays': ("                    s.trees -= pts\n", "                    s.trees -= pts - s.big_trees\n"),
 # scene_drawn_shade (his card 2026-12-15): the game's shadows keep the clock; a lee or tent is not drawn; the row is inert
 'drawn_vector_by_clock': ("cast = (min(15.0, max(0.25, lph)), 0.0) if real else s.CLOCK", "cast = s.CLOCK"),
 'drawn_lee_missing': ("if lee and (x, z) not in s.roof:", "if c['cause'] == 'shade tent':"),
 'drawn_row_inert': ("return s.on('drawnShadeEnabled') and s.on('shadeGridEnabled') and s.on('directionalShadeEnabled')",
                     "return s.on('shadeGridEnabled') and s.on('directionalShadeEnabled')"),
}


def shared_wrong_sun_offset_fails():
    reading = {
        "E": 32.02, "zenithC": 55.0, "offsetC": 29.16, "leeCells": 2, "shadowLengthPerHeight": 1.6,
        "exposure": {"open": 1.0, "roof": 0.0, "tent": 0.15},
        "pawnOffsetC": {"open": 29.16, "roof": 0.0, "tent": 4.37, "parasol": 7.29},
    }
    biomes = {name: dict(reading) for name in ("RM_LongShade", "RM_Pyrelands", "RM_TheForge")}
    row = A.same_numbers_row(biomes, 1.0)
    assert row["verdict"] == "PASS", row
    for reading in biomes.values():
        reading["offsetC"] = 30.16
    row = A.same_numbers_row(biomes, 1.0)
    assert row["verdict"] == "FAIL", "all three biomes agreed on the wrong offset: %s" % row


def wrong_canopy_species_fails():
    class Grove:
        def __init__(self, cause, leafless=False):
            self.cause = cause
            self.planted = False
            self.leafless = leafless

        def call(self, tool, **kw):
            if tool == "jawa/get_defs":
                assert kw["defs"] == "ThingDef/Plant_TreeSnagroot", kw
                return {"success": True, "defs": [
                    {"defName": "Plant_TreeSnagroot", "found": True, "label": "snagroot tree"}
                ]}
            if tool == "jawa/set_plants":
                self.planted = not kw["ops"].startswith("CLEAR:")
                return {"success": True, "planted": int(self.planted)}
            if tool == "jawa/safe_advance":
                return {"executed": kw["ticks"]}
            if tool == "jawa/thing_read":
                return {"success": True, "rows": [{"values": {"LeaflessNow": str(self.leafless)}}] if self.planted else []}
            if tool == "jawa/shadegrid_read":
                cells = []
                for coord in filter(None, kw["cells"].split(";")):
                    x, z = map(int, coord.split(","))
                    shaded = self.planted and (x, z) == (60, 60)
                    cells.append({"x": x, "z": z, "shade": int(shaded), "canopy": int(shaded),
                                  "cause": self.cause if shaded else None})
                return {"present": True, "shadeGrid": {"isDirectional": False, "shadowDirX": 0}, "cells": cells}
            raise AssertionError(tool)

    # a tree the game made leafless gives the claim no crown in leaf: COULD NOT LOOK (2), never a FAIL of the mod (the
    # 2026-12-14 ArchBig FAIL read canopy 0.3, the leafless factor, in every disc cell)
    for cause, leafless, expected in (("snagroot tree canopy", False, 0), ("oak canopy", False, 1),
                                      ("snagroot tree canopy", True, 2)):
        output = io.StringIO()
        with patch("northstar_driver.session.FastSession", return_value=contextlib.nullcontext(Grove(cause, leafless))), patch.object(
            sys, "argv", ["live_tree_crowns.py", "--cell", "60,60"]
        ), contextlib.redirect_stdout(output):
            rc = C.main()
        assert rc == expected, output.getvalue()


class Forge:
    """A Forge whose air heat follows its setting only at the sync tick (RM_MapComponent_AirHeat: TicksGame % 2500 ==
    41) and whose outdoor air follows 120 ticks later, on a clock that stops `over` ticks past each advance's aim (the
    quiet range's scene.py run stops on "tick >= start + n")."""
    def __init__(self, over, shade_cools_air=False, room_lag=0):
        self.over, self.t, self.on, self.cond, self.since = over, 2500 * 40 + 7, True, True, -10 ** 6
        self.room_lag = room_lag    # a tent that makes a room: the cell's own temperature follows the outdoor air this late
        self.shade_cools_air = shade_cools_air      # the planted fault: shade takes the air's heat too

    def heat(self, lag=0):
        return self.cond if self.t - self.since >= 120 + lag else (not self.cond)

    def call(self, tool, **kw):
        if tool == "jawa/mod_settings_fields":
            if kw.get("setField"): self.on = kw["setValue"] == "true"; return {"success": True}
            return {"success": True, "values": {"airHeatEnabled": "True", "airHeatC": "15"}}
        if tool == "jawa/static_call": return {"success": True, "result": "1.0"}
        if tool == "jawa/read_paths":
            if "ambientTemp" in kw.get("reads", ""):    # the colonist under the tent: air only, no sun; undrafted, it
                sun = 0.0 if getattr(self, "drafted", False) or self.on else 27.0   # walks out before the second read
                return {"values": [{"state": "ok", "v": 30.0 + sun + (15.0 if self.heat(self.room_lag) and not self.shade_cools_air else 0.0)}]}
            return {"values": [{"state": "ok", "v": self.t}]}
        if tool in ("jawa/build_batch", "jawa/pawn_gear"): return {"success": True}
        if tool == "jawa/set_draft": self.drafted = kw.get("drafted"); return {"success": True}
        if tool == "jawa/map_info": return {"mapId": 7}
        if tool == "jawa/safe_advance":
            n = kw["ticks"] + self.over
            for _ in range(n):
                self.t += 1
                if self.t % 2500 == 41 and self.cond != self.on: self.cond, self.since = self.on, self.t
            return {"success": True, "executed": n, "state": "done"}
        if tool == "jawa/cell_temperature":
            room = 30.0 + (15.0 if self.heat(self.room_lag) else 0.0)
            return {"outdoorTemp": 30.0 + (15.0 if self.heat() else 0.0), "temperature": room if kw.get("cell") == "10,10" else 30.0 + (15.0 if self.heat() else 0.0)}
        if tool == "jawa/shadegrid_read":
            return {"cells": [{"x": 5, "z": 5, "exposure": 1.0}, {"x": 10, "z": 10, "exposure": 0.2, "cause": "tent"}]}
        raise AssertionError(tool)


def outcrop_stands_out_of_the_band():
    """At a low sun the massif's band ran over the fixed outcrop cell, so the outcrop's lee and the wall's both read 20
    cells of 'mountain' (DirectSun rehearsal on ArchBig 2026-12-12): the outcrop and its wall stand where they and their
    lees read open sun once the band is cast."""
    class BandOverOutcrop(Fake):
        def in_mountain_band(s, c):
            if Fake.in_mountain_band(s, c):
                return True
            low = s.elev() < 25.0
            return low and s.on('mountainShadeEnabled') and bool(s.mroof_thick) and c[1] == 59 and c[0] >= 50
    chain = dict(M.suite.chains)["scene_mountain_bulk_and_height"]
    t = TestContext(BandOverOutcrop())
    with SE._VirtualClock():
        chain(t)
    rows = {c.name: c for c in t.components}
    low = rows.get("mountain_bands_low")
    assert low is not None and low.verdict == "PASS", "low: %s" % str(low and (low.verdict, low.detail))


class SunAlongZ(Fake):
    """The toy world under a sun that runs along z (shadows fall to +z; read live on ArchSmall 2026-12-12: shadowDir
    (-0.0107, 0.9999) at E 14.0 on tile 98015). The mountain band has the mod's own length past a mass's edge
    (RM_MountainShadeMath: a 16-cell massif's core stands the peak, 14, five cells in; a 3-cell ridge's core 1.7, one
    cell in), and a wall or a rock throws its lee to +z."""
    DIR = (-0.010733788, 0.99994236)

    def in_mountain_band(s, c):
        import math
        if not s.on('mountainShadeEnabled') or c in s.mroof_thick or c in s.mroof_thin: return False
        cot = 1.0 / math.tan(math.radians(max(5.0, min(85.0, s.elev()))))
        x, z = c
        for d in range(1, 100):
            u = (x, z - d)
            if u in s.mroof_thick and d <= int(14.0 * cot - 5.0): return True
            if u in s.mroof_thin and d <= max(1, int(1.7 * cot - 1.0)): return True
        return False

    def cell(s, c):
        x, z = c
        if c in s.mroof_thick or c in s.mroof_thin or c in s.roof:
            return dict(x=x, z=z, shade=1.0, cause='roof', canopy=0, exposure=0.0)
        if s.in_mountain_band(c):
            return dict(x=x, z=z, shade=1.0, cause='mountain shade', canopy=0, exposure=0.0)
        if any(x == a and 1 <= z - b <= s.lee_len(1.0) for a, b in s.walls | s.rocks):
            return dict(x=x, z=z, shade=1.0, cause='lee', canopy=0, exposure=0.0)
        return dict(x=x, z=z, shade=0.0, cause=None, canopy=0, exposure=1.0)

    def call(s, tool, **kw):
        r = Fake.call(s, tool, **kw)
        if tool == 'jawa/shadegrid_read':
            r['shadeGrid']['shadowDirX'], r['shadeGrid']['shadowDirZ'] = s.DIR
        return r


def ridge_stands_beside_the_massif_under_a_sun_along_z():
    """Under a sun that runs along z the ridge stood 22 cells down-sun of the massif in the massif's own column, and a low
    sun's band (51 cells at E 14) ran over it: the massif's band read 22 cells and then the ridge's 'roof', the colonist
    'past the band' stood on the ridge's rock and felt 0.0, and the row read UNMEASURED 'low: band colonist offsets
    unreadable (0.0, 0.0)' (DirectSun rehearsal on ArchSmall 2026-12-12, tile 98015). The ridge stands across the sun
    from the massif, whatever the sun's axis."""
    chain = dict(M.suite.chains)["scene_mountain_bulk_and_height"]
    t = TestContext(SunAlongZ())
    with SE._VirtualClock():
        chain(t)
    rows = {c.name: c for c in t.components}
    for name in ("mountain_bands_mid", "mountain_bands_low", "lower_sun_longer_bands", "foil_mountain_row_off"):
        c = rows.get(name)
        assert c is not None and c.verdict == "PASS", "%s: %s" % (name, str(c and (c.verdict, c.detail))[:300])


def massif_and_ridge_stand_clear_under_every_sun():
    """Every sun direction, one degree apart: neither mass stands in the other's strip (so neither band runs over the
    other mass, however long), and the cell one step down-sun of each mass's edge cell lies outside both masses (an
    oblique ray left a 3-wide ridge laid along the sun through its side, and the step from that edge cell stayed inside:
    'the ground past the massif or ridge is not open: [((30, 46), 'roof')]', DirectSun diagnostic rehearsal on ArchSmall
    2026-12-12)."""
    import math
    inside = lambda c, r: r[0] <= c[0] < r[0] + r[2] and r[1] <= c[1] < r[1] + r[3]
    cells = lambda r: [(r[0] + i, r[1] + j) for i in range(r[2]) for j in range(r[3])]
    bad = []
    for deg in range(360):
        u = (math.cos(math.radians(deg)), math.sin(math.radians(deg)))
        p = (-u[1], u[0])
        massif, ridge = M.massif_ridge_rects(25, 25, u)
        for nm, rect in (("massif", massif), ("ridge", ridge)):
            if not (25 <= rect[0] and rect[0] + rect[2] <= 95 and 25 <= rect[1] and rect[1] + rect[3] <= 95):
                bad.append((deg, nm, "off the arena", rect))
            edge, _ = M.rect_exit(rect, u)
            past = M.ray_cells(edge, u, 1)[0]
            if inside(past, massif) or inside(past, ridge):
                bad.append((deg, nm, "the cell past its edge is rock", edge, past))
        for a, b, nm in ((massif, ridge, "ridge in the massif's strip"), (ridge, massif, "massif in the ridge's strip")):
            across = [c[0] * p[0] + c[1] * p[1] for c in cells(a)]
            front = min(c[0] * u[0] + c[1] * u[1] for c in cells(a))        # a's up-sun face
            if any(min(across) - 0.5 <= c[0] * p[0] + c[1] * p[1] <= max(across) + 0.5 and c[0] * u[0] + c[1] * u[1] >= front
                   for c in cells(b)):
                bad.append((deg, nm, a, b))
    assert not bad, "%d of 360 directions: %s" % (len({b[0] for b in bad}), bad[:4])


def a_band_cut_by_another_roof_is_a_site_fault():
    """A band that ends at a roof, a lee or the map's edge is not a band's length: the cell past it is not open sun, so
    the row is UNMEASURED and names what cut the band (before: it compared a cut band's length, or read the colonist
    standing in the other shade as 'offsets unreadable')."""
    class RoofInTheBand(SunAlongZ):
        def call(s, tool, **kw):
            r = SunAlongZ.call(s, tool, **kw)
            if tool == 'jawa/set_roof_batch' and 'RoofRockThick' in str(kw.get('ops')):
                thick = sorted(s.mroof_thick)
                x0, x1, z1 = thick[0][0], thick[-1][0], max(z for _, z in thick)
                s.roof |= {(x, z1 + 4) for x in range(x0, x1 + 1)}      # a built roof strip 4 cells down-sun of the massif
            return r
    chain = dict(M.suite.chains)["scene_mountain_bulk_and_height"]
    t = TestContext(RoofInTheBand())
    with SE._VirtualClock():
        chain(t)
    rows = {c.name: c for c in t.components}
    mid = rows.get("mountain_bands_mid")
    assert mid is not None and mid.verdict == "UNMEASURED" and "roof" in str(mid.detail) and "cut" in str(mid.detail), \
        "mid: %s" % str(mid and (mid.verdict, mid.detail))[:300]


def camp_herd_is_a_kind_the_sun_heats():
    """A Dromedary under a mid sun, and every herd under a low sun, find the open sun not hot, so by the mod's design
    they never dash (DirectSun rehearsals 2026-12-12, ArchBig 'low_hot: no hot-tile herd dash observed', Steve1 'no
    kind finds the open sun hot'): the camp's hot tiles are the mid and high ones, each with a kind the sun heats."""
    class HardyDromedary(Fake):
        def open_hot(s, pid):
            return (Fake.open_hot(s, pid) and s.elev() >= 25.0
                    and not (s.kinds.get(pid) == 'Dromedary' and s.elev() < 50.0))
        def call(s, tool, **kw):
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/pawn_census':
                for p in r.get('pawns') or []:
                    if not s.open_hot(p['id']): p['job'] = 'Wander'
            return r
    chain = dict(M.suite.chains)["scene_whole_mountain_camp"]
    t = TestContext(HardyDromedary())
    with SE._VirtualClock():
        chain(t)
    bad = [(c.name, c.verdict, c.detail) for c in t.components if c.verdict != "PASS"]
    assert not bad and len(t.components) >= 6, "camp: %s" % str(bad or [c.name for c in t.components])


def the_dash_herd_is_a_kind_the_sun_heats():
    """On a high-sun tile whose air is mild the open sun is not hot for a Dromedary, the most heat-hardy herd, so by the
    mod's design it never dashes: 'no dash in 5000 ticks under a hot sun' (DirectSun rehearsal on ArchSmall 2026-12-13,
    tile 100491, E 74.5, air 27.5 C: RM_ShadeHop.OpenSunIsHot False for a Dromedary, felt 64.0 C; True for Deer, Alpaca
    and Muffalo; no dash at local hour 1 nor at 12). Which high tile a run takes follows the clock, so the hot part and
    its foil take a kind the sun heats on their own map, and the gentle sun is read with the kind that dashed."""
    class MildHighTile(Fake):
        def open_hot(s, pid):
            return Fake.open_hot(s, pid) and s.kinds.get(pid) != 'Dromedary'
        def call(s, tool, **kw):
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/pawn_census':
                for p in r.get('pawns') or []:
                    if not s.open_hot(p['id']): p['job'] = 'Wander'
            return r
    chain = dict(M.suite.chains)["scene_animals_dash"]
    t = TestContext(MildHighTile())
    with SE._VirtualClock():
        chain(t)
    bad = [(c.name, c.verdict, c.detail) for c in t.components if c.verdict != "PASS"]
    assert not bad and len(t.components) >= 5, "dash on a mild high tile: %s" % str(bad or [c.name for c in t.components])

    class ColdAdaptedMuffalo(MildHighTile):
        def open_hot(s, pid):                # DirectSun rehearsal 9, ArchBig 2026-12-14: the forest herd was a Muffalo, a
            return Fake.open_hot(s, pid) and s.kinds.get(pid) != 'Muffalo'    # kind the high sun of that forest tile did not heat
    t = TestContext(ColdAdaptedMuffalo())
    with SE._VirtualClock():
        chain(t)
    got = {c.name: c.verdict for c in t.components}
    assert got.get("forest_herd_dashes") == "PASS", "a forest whose sun does not heat a Muffalo read %s: %s" % (
        got.get("forest_herd_dashes"), [(c.name, str(c.detail)[:160]) for c in t.components if c.name == "forest_herd_dashes"])

    class ForestCentreUnderCanopy(MildHighTile):
        """A forest map whose centre stands in the trees: an animal in crown shade has no sun to leave (DirectSun
        rehearsal 10, ArchBig 2026-12-14: 'no dash in the forest under a high sun')."""
        def call(s, tool, **kw):
            r = MildHighTile.call(s, tool, **kw)
            if tool == 'jawa/world_tile_map_generate' and s.biome == 'TemperateForest':
                s.trees |= {(x, z) for x in range(50, 71) for z in range(50, 71)}
            if tool == 'jawa/pawn_census' and s.biome == 'TemperateForest':
                for p in r.get('pawns') or []:
                    if (s.cell((p['x'], p['z'])).get('shade') or 0) > 0: p['job'] = 'Wander'
            return r
    t = TestContext(ForestCentreUnderCanopy())
    with SE._VirtualClock():
        chain(t)
    got = {c.name: c.verdict for c in t.components}
    assert got.get("forest_herd_dashes") == "PASS", "a forest herd that starts in the crowns read %s: %s" % (got.get("forest_herd_dashes"), [str(c.detail)[:300] for c in t.components if c.name == "forest_herd_dashes"])

    class NoKindIsHot(MildHighTile):
        def open_hot(s, pid):
            return False
    t = TestContext(NoKindIsHot())
    with SE._VirtualClock():
        chain(t)
    got = {c.name: c.verdict for c in t.components}
    assert got.get("hot_sun_herd_dashes") == "UNMEASURED", "a map where no herd finds the sun hot read %s, not UNMEASURED" % (
        got.get("hot_sun_herd_dashes"),)


def a_hot_camp_takes_the_bands_hottest_tile():
    """On this world a tile's air does not change with the season, and of the mid-sun tiles with a yearly air of 8 C or
    more about a third are hot for any herd (world tile export of ArchSmall, 2026-12-13: 5,724 of 16,950). The tile
    nearest the band's middle was a mild one (tile 14437, E 35.0, air 8.8 C in every quarter: felt open sun Deer 37.6,
    Alpaca 40.3, none hot), and which tile a camp takes followed the clock: 'mid_hot: no kind of [Dromedary, Deer,
    Alpaca, Muffalo] finds the open sun hot' by a direct run, PASS in the rehearsal before it. A hot camp takes the
    tile of its band with the hottest open sun (the yearly air plus 55 x sin E), the same tile at every hour."""
    import math
    mild_csv = os.path.join(tempfile.mkdtemp(prefix="ds_mild_tiles_"), "tiles.csv")
    temp = {i: 9.0 for i in range(180)}
    temp[40], temp[142] = 30.0, 28.0          # E 40 and E 38: inside the mid band and the upper one
    with open(mild_csv, "w") as f:
        f.write("tile,lat,long,biome,temperature\n")
        for i in range(180):
            f.write("%d,%f,%f,Desert,%f\n" % (i, 0.0, i - 90, temp[i]))
    class MildMidTiles(Fake):
        def open_hot(s, pid):
            felt = temp.get(s.tile, 9.0) + 55.0 * math.sin(math.radians(s.elev()))
            return Fake.open_hot(s, pid) and felt > 50.0
        def call(s, tool, **kw):
            if tool == 'jawa/world_tile_export': return {'success': True, 'path': mild_csv}
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/pawn_census':
                for p in r.get('pawns') or []:
                    if not s.open_hot(p['id']): p['job'] = 'Wander'
            return r
    chain = dict(M.suite.chains)["scene_whole_mountain_camp"]
    t = TestContext(MildMidTiles())
    with SE._VirtualClock():
        chain(t)
    bad = [(c.name, c.verdict, str(c.detail)[:200]) for c in t.components if c.verdict != "PASS"]
    assert not bad and len(t.components) >= 6, "camp where the band's middle is mild: %s" % str(bad or [c.name for c in t.components])
    f = MildMidTiles()
    with SE._VirtualClock():
        got = M.tile_in_band(f, M.E_MID, hottest=True)[0], M.tile_in_band(f, M.E_UPPER, avoid=(40,), hottest=True)[0]
    assert got == (40, 142), "the hottest tiles of the mid and upper bands are 40 and 142, not %s" % (got,)


def a_world_with_no_warm_tile_under_a_low_sun_gives_its_warmest():
    """'no land tile with the sun between (8.0, 20.0) degrees and a yearly air of 8.0 to None C' (DirectSun rehearsal 9,
    ArchBig 2026-12-14): each game's world is its own, and on ArchBig's and Steve1's the warmest land tile under a low sun
    reads 1.8 C and 0.2 C (tile export, 0 of 4376 tiles at 8 C or more), so the crop and camp scenes read UNMEASURED
    before any reading. A tile that grows crops is preferred; with none, the band's warmest land tile is taken, and the
    scene's own crop reading says whether a crop grows on it."""
    cold_csv = os.path.join(tempfile.mkdtemp(prefix="ds_cold_tiles_"), "tiles.csv")
    temp = {i: -10.0 for i in range(180)}
    temp[15] = 1.8                                  # E 15: inside the low band, the warmest of a cold world
    with open(cold_csv, "w") as f:
        f.write("tile,lat,long,biome,temperature\n")
        for i in range(180):
            f.write("%d,%f,%f,Desert,%f\n" % (i, 0.0, i - 90, temp[i]))
    class ColdWorld(Fake):
        def call(s, tool, **kw):
            if tool == 'jawa/world_tile_export': return {'success': True, 'path': cold_csv}
            return Fake.call(s, tool, **kw)
    f = ColdWorld()
    with SE._VirtualClock():
        got = M.tile_in_band(f, M.E_LOW, min_air=M.GROW_AIR)[0]
    assert got == 15, "no tile reaches 8 C under the low sun: the band's warmest (15) is taken, not %s" % (got,)
    temp[13] = 9.0                                  # E 13: a tile that grows crops stands in the band too
    with open(cold_csv, "w") as g:
        g.write("tile,lat,long,biome,temperature\n")
        for i in range(180):
            g.write("%d,%f,%f,Desert,%f\n" % (i, 0.0, i - 90, temp[i]))
    with SE._VirtualClock():
        got = M.tile_in_band(ColdWorld(), M.E_LOW, min_air=M.GROW_AIR)[0]
    assert got == 13, "a tile at 9 C under the low sun is taken before the 1.8 C one, not %s" % (got,)


def a_forest_square_is_found_with_the_trees_around_it_cleared():
    """'no open, unshaded square found on the map' (DirectSun rehearsal 9, ArchBig 2026-12-14, the forest map of the sand
    glare scene): find_site cleared the plants of the probed square only, and a forest's trees just outside it shade its
    edge. The trees within a crown's reach of the square go with it."""
    import live_direct_sun_angle as A
    f = Fake()
    f.biome = 'TemperateForest'
    for cx in (40, 65):
        for cz in (40, 65):
            for z in range(cz - A.HALF, cz + A.HALF + 1):
                f.trees.add((cx - A.HALF - 1, z))      # a belt of trees one cell outside the square: its trunk's down-sun cell lies in it
    with SE._VirtualClock():
        got = A.find_site(f, (120, 120))
    assert got in {(40, 40), (40, 65), (65, 40), (65, 65)}, "a forest square read %s" % (got,)


def a_camp_tent_is_made_of_cloth_not_steel():
    """The camp's shade tent was built with the wall's stuff, Steel, though a tent is made of fabric or leather
    (RM_ShadeTent stuffCategories): a steel tent is no tent of the game's, and on the hottest tile of ArchBig's high band
    it stood after its build and was rubble within 1,400 ticks (DirectSun diagnostic rehearsals 2026-12-14, upper_hot)."""
    f = Fake()
    t = TestContext(f)
    with SE._VirtualClock():
        dict(M.suite.chains)["scene_whole_mountain_camp"](t)
    assert f.tent_stuffs and all(x in ("Cloth", "Hyperweave", "Leather_Plain") for x in f.tent_stuffs), \
        "the camp's tents were built of %s" % (sorted(set(map(str, f.tent_stuffs))),)


def the_lee_scenes_awning_is_made_of_cloth_not_steel():
    """The lee scene built its 3 x 3 awning with the walls' stuff, Steel, and read it unshaded on one tile of ArchBig
    (tile 99572, E 35.0: all nine cells 'shade 0.0' after 'placed 4', DirectSun rehearsals 2026-12-14, 3 of 4 full
    runs). RM_LureAwning is made of fabric or leather like the tent."""
    f = Fake()
    t = TestContext(f)
    with SE._VirtualClock():
        dict(M.suite.chains)["scene_lee_of_solids"](t)
    assert f.tent_stuffs and all(x in ("Cloth", "Hyperweave", "Leather_Plain") for x in f.tent_stuffs), \
        "the lee scene's awnings were built of %s" % (sorted(set(map(str, f.tent_stuffs))),)


def a_camp_whose_tent_is_lost_is_staged_again_on_another_tile():
    """The hottest tile of the upper band lost its shade tent within 1,400 ticks of the build, in three of five rehearsals
    (tile 65193, HP 80, 45, then rubble; 'no RM_ShadeTent stands on (44, 56)', DirectSun rehearsals on ArchBig
    2026-12-14; the cause was not found: the same tent stood 3,200 ticks at 40 C on another map). A camp whose tent is
    gone is staged again on the band's next tile; when every try loses it, it reads UNMEASURED, the site's."""
    class LosesTentOnItsThirdTile(Fake):
        def call(s, tool, **kw):
            if tool == 'jawa/build_batch' and 'RM_ShadeTent' in str(kw.get('ops')):
                if s.tile not in s.tent_tiles: s.tent_tiles.append(s.tile)
            if tool == 'jawa/list_things' and kw.get('defName') == 'RM_ShadeTent' and s.tile in s.tent_tiles[2:3]:
                return {'success': True, 'things': []}
            return Fake.call(s, tool, **kw)
    LosesTentOnItsThirdTile.tent_tiles = []
    f = LosesTentOnItsThirdTile(); f.tent_tiles = []
    t = TestContext(f)
    with SE._VirtualClock():
        dict(M.suite.chains)["scene_whole_mountain_camp"](t)
    got = {c.name: c.verdict for c in t.components}
    assert got.get("camp_upper_hot") == "PASS", "a camp that lost its tent on the first tile read %s: %s" % (
        got.get("camp_upper_hot"), [str(c.detail)[:200] for c in t.components if c.name == "camp_upper_hot"])

    class LosesEveryTent(Fake):
        def call(s, tool, **kw):
            if tool == 'jawa/list_things' and kw.get('defName') == 'RM_ShadeTent' and s.tile is not None and s.biome == 'Desert' \
                    and s.elev() > 30:
                return {'success': True, 'things': []}
            return Fake.call(s, tool, **kw)
    t = TestContext(LosesEveryTent())
    with SE._VirtualClock():
        dict(M.suite.chains)["scene_whole_mountain_camp"](t)
    got = {c.name: c.verdict for c in t.components}
    assert got.get("camp_upper_hot") == "UNMEASURED", "a camp that lost every tent read %s" % (got.get("camp_upper_hot"),)


def a_camp_with_no_tent_or_a_strayed_colonist_is_a_site_fault():
    """'cold: shade cover failed (open 31.5 band 0.0 tent 31.5)': the colonist of the tent's cell felt the whole open sun
    (DirectSun rehearsal on ArchSmall 2026-12-13; once in six runs of the camp, not again on the same tile). The scene
    did not read whether the tent stood nor where its colonists stood, so a tent that was never built and a colonist
    spawned off its cell read as the mod's failure. Both are the site's: UNMEASURED, each named."""
    chain = dict(M.suite.chains)["scene_whole_mountain_camp"]
    class NoTentOnIce(Fake):
        def call(s, tool, **kw):
            if tool == 'jawa/build_batch' and s.biome == 'IceSheet' and 'RM_ShadeTent' in str(kw.get('ops')):
                kw = dict(kw, ops=";".join(op for op in kw['ops'].split(';') if not op.startswith('RM_ShadeTent')))
            return Fake.call(s, tool, **kw)
    t = TestContext(NoTentOnIce())
    with SE._VirtualClock():
        chain(t)
    got = {c.name: (c.verdict, str(c.detail)) for c in t.components}
    v, d = got.get("camp_cold_tile", (None, ""))
    assert v == "UNMEASURED" and "RM_ShadeTent" in d, "a camp whose tent was never built read %s: %s" % (v, d[:200])

    class StrayedTentColonist(Fake):
        def call(s, tool, **kw):
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/spawn_pawn' and s.biome == 'IceSheet' and kw.get('kindDef') == 'Colonist' and (kw['x'], kw['z']) in s.tents:
                for p in r.get('pawns') or []:
                    s.pos[p['id']] = (kw['x'] + 4, kw['z'] + 4)        # the spawn landed off the tent's cell, in open sun
            return r
    t = TestContext(StrayedTentColonist())
    with SE._VirtualClock():
        chain(t)
    got = {c.name: (c.verdict, str(c.detail)) for c in t.components}
    v, d = got.get("camp_cold_tile", (None, ""))
    assert v == "UNMEASURED" and "does not stand on its cell" in d, "a camp whose tent colonist strayed read %s: %s" % (v, d[:200])


def camp_shade_stands_within_the_herds_reach():
    """A herd in the band dashes only to shade it can reach: RM_JobGiver_ShadeHop finds a hop within the dash cap
    (RM_SunHeatExtension.maxDashCells, 24 cells) or rests. Under a sun along z the camp's tent, tree and wall stood at
    fixed arena offsets 27 cells and more from the band's rim, and five deer rested for 3000 ticks: 'mid_hot: no hot-tile
    herd dash observed' (DirectSun rehearsals on ArchSmall 2026-12-12; on a tile whose sun put the tent 17 cells from
    the rim, three of five dashed). The camp's shade stands across the sun from the band, within the herd's reach."""
    import math
    class DashNeedsShadeInReach(Fake):
        def call(s, tool, **kw):
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/pawn_census':
                for p in r.get('pawns') or []:
                    at = s.pos.get(p.get('id'))
                    if p.get('job') == 'RM_ShadeDash' and at and not any(
                            math.hypot(at[0] - a, at[1] - b) <= 24.0 for a, b in s.tents | s.trees):
                        p['job'] = 'Wait'
            return r
    chain = dict(M.suite.chains)["scene_whole_mountain_camp"]
    t = TestContext(DashNeedsShadeInReach())
    with SE._VirtualClock():
        chain(t)
    bad = [(c.name, c.verdict, str(c.detail)[:200]) for c in t.components if c.verdict != "PASS"]
    assert not bad and len(t.components) >= 6, "camp: %s" % str(bad or [c.name for c in t.components])


def band_foil_reads_the_map_that_stands():
    """Each fixture makes its own map and drops the one before: the drawing foil reads the low fixture's band cells, so
    the low fixture is the last one staged. Staged before the pinned one, its cells were read on the pinned map: 'grid
    cells 0 (want > 0)' (DirectSun rehearsal on Steve1 2026-12-12)."""
    bands = []
    real = M.stage_massif_and_ridge

    def spy(s, band, *a, **kw):
        bands.append(band)
        return real(s, band, *a, **kw)
    chain = dict(M.suite.chains)["scene_mountain_band_drawn"]
    t = TestContext(Fake())
    with SE._VirtualClock(), patch.object(M, "stage_massif_and_ridge", spy):
        chain(t)
    assert bands and bands[-1] == M.E_LOW, "the last fixture staged before the foil: %s" % (bands,)


def band_foil_lets_the_open_half_carry_its_own_shade():
    """With the mountain row off the in-band half loses nothing to the band; the open half's panel may keep a shaded cell
    of its own (one cell in a lee: 1636 W against 1700, the same with the row on and off; DirectSun rehearsals 2026-12-12
    on ArchBig and Steve1). The foil reads the band's direction: the in-band half is no darker than the open half."""
    class OpenPanelLee(Fake):
        def call(s, tool, **kw):
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/inspect_string' and kw.get('thingIds') in s.panels and len(s.panels) > 1 \
                    and kw['thingIds'] == max(s.panels, key=lambda k: int(k[1:])):
                lines = r['things'][0]['inspect']
                w = float(lines[0].split(':')[1].split()[0]) * (1700.0 - 64.0) / 1700.0
                r['things'][0]['inspect'] = ['Power output: %.0f W' % w] + lines[1:]
            return r
    chain = dict(M.suite.chains)["scene_band_takes_heat_and_light"]
    t = TestContext(OpenPanelLee())
    with SE._VirtualClock():
        chain(t)
    bad = [(c.name, c.verdict, c.detail) for c in t.components if c.verdict != "PASS"]
    assert not bad, "band_takes: %s" % (bad,)


def settings_camp_colonist_outlives_the_scene():
    """The settings camp's open colonist stands in a hot sun for every row's two recomputes: unstripped, its Heatstroke
    killed it, and the quiet rows read 'No thing with ThingID ... on any map' (DirectSun rehearsal on Steve1 2026-12-12).
    The scene reads its sun offset, not its health, so each read strips the Heatstroke first."""
    class Lethal(Fake):
        def call(s, tool, **kw):
            hot = getattr(s, 'hot', None)
            if hot is None:
                hot = s.hot = {}
            if tool == 'jawa/safe_advance':
                for pid in list(s.colonists):
                    if pid in s.pos and s.pawn_offset(pid) > 25.0:
                        hot[pid] = hot.get(pid, 0) + kw.get('ticks', 0)
            if tool == 'jawa/pawn_health' and kw.get('action') == 'remove' and kw.get('hediff') == 'Heatstroke':
                hot[kw['pawn']] = 0
                return {'success': True}
            if tool == 'jawa/static_call' and kw.get('method') == 'SunOffsetFor':
                pid = kw['args'].split('|')[0]
                if hot.get(pid, 0) >= 20000:
                    return {'success': False, 'message': "No thing with ThingID or thingIDNumber '%s' on any map" % pid}
            return Fake.call(s, tool, **kw)
    chain = dict(M.suite.chains)["scene_settings_each_off"]
    t = TestContext(Lethal())
    with SE._VirtualClock():
        chain(t)
    bad = [(c.name, c.verdict, str(c.detail)[:160]) for c in t.components if c.verdict != "PASS"]
    assert not bad, "settings: %s" % (bad,)


def lamp_row_matches_a_lamp_lit_twin():
    """Under a low sun the open sky lights a crop less than a lit sun lamp does (DirectSun rehearsal on Steve1
    2026-12-12: the lamp row in shade 100 %, the open row 40 %): the shaded lamp row is compared with a lamp-lit twin
    in open sun, so the reading is whether the shade takes the lamp's light."""
    import re as _re
    class LowGlow(Fake):
        def call(s, tool, **kw):
            r = Fake.call(s, tool, **kw)
            tid = kw.get('thingIds')
            if tool == 'jawa/inspect_string' and tid in s.things and s.elev() < 25.0:
                c = s.things[tid][:2]
                lit = any(abs(c[0] - lx) <= 2 and abs(c[1] - lz) <= 2 for lx, lz in s.lamps & s.lamp_on)
                if not lit and not s.things[tid][2].startswith('Plant_Tree'):
                    lines = r['things'][0]['inspect']
                    r['things'][0]['inspect'] = [_re.sub(r'Growth rate: (\d+)%', lambda m: 'Growth rate: %d%%' % round(
                        0.4 * int(m.group(1))), ln) for ln in lines]
            return r
    chain = dict(M.suite.chains)["scene_crops_in_shade"]
    t = TestContext(LowGlow())
    with SE._VirtualClock():
        chain(t)
    bad = [(c.name, c.verdict, str(c.detail)[:160]) for c in t.components if c.verdict != "PASS"]
    assert not bad, "crops: %s" % (bad,)


def glow_is_compared_where_no_lamp_shines():
    """A lit sun lamp lights the ground around it (glow radius 14) above a low sun's sky glow, and the lamp row's lamp
    stands 10 cells from the first wall's lee cell: the glow grid read 0.500 in the lee and 0.303 in the open, 'low: glow
    grid differs in wall lee' (DirectSun rehearsals on ArchSmall 2026-12-12, twice). Cast shade leaves the glow grid
    alone (R_glow_untouched) is read before any lamp stands."""
    import math
    class LampLight(Fake):
        def call(s, tool, **kw):
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/glow_at':
                sky = 0.303 if s.elev() < 25.0 else 1.0
                for row in r['cells']:
                    lamp = any(math.hypot(row['x'] - lx, row['z'] - lz) <= 12.0 for lx, lz in s.lamps & s.lamp_on)
                    row['groundGlow'] = max(sky, 0.5 if lamp else 0.0)
            return r
    chain = dict(M.suite.chains)["scene_crops_in_shade"]
    t = TestContext(LampLight())
    with SE._VirtualClock():
        chain(t)
    bad = [(c.name, c.verdict, str(c.detail)[:160]) for c in t.components if c.verdict != "PASS"]
    assert not bad, "crops: %s" % (bad,)


def reading_at_noon_keeps_the_season():
    """Each jump to local noon after the day's window moved the calendar a day on; the settings scene reads its parts
    31 times, the season turned, and the camp's tile froze: the rice stopped growing, so 'light' read gone under four
    quiet rows, and a month on no rice stood (DirectSun on ArchSmall 2026-12-12: ticksGame 1,952,001, Fall, -7.5 C; in
    the rehearsal the open colonist's heat part went under the tree row). A jump past noon lands on the same day of the
    next year, so only the ticks the scene plays move the calendar."""
    import re as _re
    class SeasonTurns(Fake):
        def drift_days(s):
            if not hasattr(s, 'doy0'): s.doy0 = (s.clock // 60000) % 60
            d = abs((s.clock // 60000) % 60 - s.doy0)
            return min(d, 60 - d)
        def call(s, tool, **kw):
            s.drift_days()
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/inspect_string' and s.drift_days() >= 8:       # the season has turned: too cold to grow
                for th in r.get('things') or []:
                    th['inspect'] = [_re.sub(r'Growth rate: \d+%', 'Growth rate: 0%', ln) for ln in th.get('inspect') or []]
            return r
    chain = dict(M.suite.chains)["scene_settings_each_off"]
    g = SeasonTurns()
    t = TestContext(g)
    with SE._VirtualClock():
        chain(t)
    bad = [(c.name, c.verdict, str(c.detail)[:160]) for c in t.components if c.verdict != "PASS"]
    assert not bad, "settings: %s" % (bad[:3],)
    assert g.drift_days() < 8, "the scene moved the calendar %d days" % g.drift_days()


def a_colonist_the_day_took_is_a_site_that_did_not_hold():
    """The census still lists a pawn that died (dead true, no longer spawned), so a scene that asked only whether the census
    held a row read a corpse as present and met 'No pawn matching' at the next set_draft, ten minutes of sim later, as
    'could not be undrafted' (DirectSun rehearsals 15 to 17, ArchSmall 2026-12-15, the settings scene's day with every row
    off). The step that reads the colonist says it was gone, with its census row and hediffs, and reads UNMEASURED."""
    class TakenByTheDay(Fake):
        def __init__(s): Fake.__init__(s); s.t0 = None
        def dead(s): return s.t0 is not None and s.clock - s.t0 >= 25000
        def call(s, tool, **kw):
            if tool == 'jawa/safe_advance' and s.t0 is None and kw.get('ticks', 0) >= 10000: s.t0 = s.clock
            if tool == 'jawa/set_draft' and s.dead():
                return {'success': False, 'message': "No pawn matching '%s'." % kw['pawnId']}
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/pawn_census' and s.dead():
                for p in r['pawns']: p.update(dead=True, spawned=False)
            return r
    chain = dict(M.suite.chains)["scene_settings_each_off"]
    t = TestContext(TakenByTheDay())
    with SE._VirtualClock():
        chain(t)
    row = {c.name: c for c in t.components}.get("every_row_off_a_day")
    assert row is not None and row.verdict == "UNMEASURED" and "was gone" in str(row.detail), \
        "every_row_off_a_day: %s" % str(row and (row.verdict, row.detail))[:400]


def a_part_that_cannot_be_read_is_not_a_part_gone():
    """With the open crop at rest (cold, or night) the lee crop cannot be seen to grow slower: 'light' is unread, and a
    row is not said to have taken it (UNMEASURED, the site), where it read FAIL 'changed the shade grid's parts'."""
    import re as _re
    class OpenCropRests(Fake):
        def call(s, tool, **kw):
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/inspect_string' and s.set.get('glareBlindEnabled') == 'false':   # rests while one quiet row is off
                for th in r.get('things') or []:
                    th['inspect'] = [_re.sub(r'Growth rate: \d+%', 'Growth rate: 0%', ln) for ln in th.get('inspect') or []]
            return r
    chain = dict(M.suite.chains)["scene_settings_each_off"]
    t = TestContext(OpenCropRests())
    with SE._VirtualClock():
        chain(t)
    rows = {c.name: c for c in t.components}
    q = rows.get("quiet_rows_change_no_part")
    assert q is not None and q.verdict == "UNMEASURED" and "light" in str(q.detail), "quiet rows: %s" % str(q and (q.verdict, q.detail))[:300]


def a_wait_for_the_shade_grid_covers_a_whole_rebuild():
    """The shade grid begins a rebuild at each tick that is a multiple of its interval and spreads it over its slices, one
    a tick, swapping the live arrays on the last; a scene that waited the interval and one tick read the grid before the
    swap whenever it built 1 to 61 ticks after a multiple ('the strip beside it is not all shade', built at tick 20012 and
    read at 22013, DirectSun on ArchSmall 2026-12-12). The wait is the interval and the slices, read from the mod's source."""
    import re as _re
    src = os.path.join(os.path.dirname(os.path.abspath(M.__file__)), "Source")
    grid = open(os.path.join(src, "RM_MapComponent_ShadeGrid.cs"), encoding="utf-8").read()
    kern = open(os.path.join(src, "RM_MountainShadeMath.cs"), encoding="utf-8").read()
    interval = _re.search(r"const int RecomputeIntervalTicks = (\d+);", grid)
    slices = _re.search(r"const int DefaultSlices = (\d+);", kern)
    assert interval and slices, "the mod's rebuild interval or slice count is not where this test reads it"
    whole = int(interval.group(1)) + int(slices.group(1))
    assert M.RECOMPUTE >= whole, "the scenes wait %d ticks for a rebuild that takes up to %d" % (M.RECOMPUTE, whole)
    assert M.RECOMPUTE <= whole + 60, "the wait %d is far past a whole rebuild (%d): a second rebuild would start in it" % (M.RECOMPUTE, whole)
    import live_tree_crowns as C
    # a tree planted within 63 ticks after a rebuild's start is shown by the next one, which swaps 2064 ticks on
    assert C.RECOMPUTE_WAIT >= whole, "the crown scene waits %d ticks after planting for a rebuild that takes up to %d" % (
        C.RECOMPUTE_WAIT, whole)


def a_dark_season_tile_is_read_in_its_lit_season():
    """A low-sun tile lies far from the substellar point, at a high latitude, and vanilla's sky glow follows latitude and
    the day of the year: in its dark season the sky is dark at local noon, the open rice rests ('needs light level 51%'),
    and the crop rows could not be compared ('low Plant_Rice: the crop in open sun does not grow (rate 0.0 %)', sky glow
    0.0 at hour 12.0, DirectSun rehearsal on ArchSmall 2026-12-12). at_local_day moves to the tile's lit season."""
    import re as _re
    class DarkSeason(Fake):
        def lit(s): return s.elev() >= 25.0 or 15 <= (s.clock // 60000) % 60 < 45      # a low tile has a dark half-year
        def call(s, tool, **kw):
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/glow_at' and not s.lit():
                r['skyGlow'] = 0.0
                for row in r['cells']: row['groundGlow'] = 0.0
            if tool == 'jawa/inspect_string' and not s.lit():
                for th in r.get('things') or []:
                    lines = th.get('inspect') or []
                    if not any('Tree' in str(ln) for ln in lines):
                        th['inspect'] = [_re.sub(r'Growth rate: \d+%', 'Growth rate: 0%', ln) for ln in lines]
            return r
    for name in ("scene_crops_in_shade", "scene_whole_mountain_camp"):
        t = TestContext(DarkSeason())
        with SE._VirtualClock():
            dict(M.suite.chains)[name](t)
        bad = [(c.name, c.verdict, str(c.detail)[:160]) for c in t.components if c.verdict != "PASS"]
        assert not bad, "%s: %s" % (name, bad[:2])


def a_cold_season_tile_is_read_in_its_warm_season():
    """A tile's yearly air is its mean: tile 82109 reads 8.1 C in the world tile export and -0.13 C on its map in its cold
    quarter ('Growth rate: 0% (out of temperature growth range)', DirectSun rehearsal 10, ArchBig 2026-12-14), so the
    open crop rested and the settings scene's light part could not be read. at_local_day moves to the quarter in which a
    crop grows, as it moves to the lit one."""
    import re as _re
    class ColdSeason(Fake):
        def warm(s): return 15 <= (s.clock // 60000) % 60 < 45
        def call(s, tool, **kw):
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/cell_temperature':
                r = dict(r, outdoorTemp=20.0 if s.warm() else -0.13)
            if tool == 'jawa/inspect_string' and not s.warm():
                for th in r.get('things') or []:
                    th['inspect'] = [_re.sub(r'Growth rate: \d+%', 'Growth rate: 0% (out of temperature growth range)', ln)
                                     for ln in th.get('inspect') or []]
            return r
    for name in ("scene_crops_in_shade", "scene_whole_mountain_camp"):
        t = TestContext(ColdSeason())
        with SE._VirtualClock():
            dict(M.suite.chains)[name](t)
        bad = [(c.name, c.verdict, str(c.detail)[:160]) for c in t.components if c.verdict != "PASS"]
        assert not bad, "%s in a cold season: %s" % (name, bad[:2])


def a_crown_is_read_in_the_season_it_has_leaves():
    """A deciduous crown casts a fraction of its shade while the tree is leafless (RM_SunHeatMath.CrownOpacity,
    Plant.LeaflessNow: the air below the species' threshold): 'canopy 0.3' on both disc cells of a grown pine, planted
    in a cold quarter (DirectSun rehearsal 11, ArchBig 2026-12-14). The crown scene reads in the quarter whose air
    leaves a tree its leaves."""
    class LeaflessWinter(Fake):
        def warm(s): return 15 <= (s.clock // 60000) % 60 < 45
        def call(s, tool, **kw):
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/cell_temperature':
                r = dict(r, outdoorTemp=20.0 if s.warm() else 2.0)       # cold enough to drop the leaves, warm enough to grow
            if tool == 'jawa/shadegrid_read' and not s.warm():
                for row in r.get('cells') or []:
                    if row.get('canopy'): row['canopy'] = 0.3
            return r
    t = TestContext(LeaflessWinter())
    with SE._VirtualClock():
        dict(M.suite.chains)["scene_crown_disc_and_felling"](t)
    bad = [(c.name, c.verdict, str(c.detail)[:200]) for c in t.components if c.verdict != "PASS"]
    assert not bad and t.components, "crown disc in a leafless season: %s" % (bad[:2],)


def crop_scenes_take_a_tile_where_crops_grow():
    """On this world the air follows the sun: of 3231 land tiles under a low sun the median stands at -22 C and 96 reach
    8 C (world tile export of ArchSmall, 2026-12-12). The tile nearest the band's middle was a frozen one (tile 98015,
    latitude 76, 2.4 C: 'temperature growth multiplier 40%', then 'the crop in open sun does not grow'), so the crop
    rows could not be compared. A scene that reads crops takes a tile whose yearly air lets a crop grow."""
    import re as _re
    cold_csv = os.path.join(tempfile.mkdtemp(prefix="ds_cold_tiles_"), "tiles.csv")
    temp = {i: (9.0 if i == 17 else -22.0) if 90.0 - abs(i - 90.0) < 25.0 else 15.0 for i in range(180)}
    with open(cold_csv, "w") as f:
        f.write("tile,lat,long,biome,temperature\n")
        for i in range(180):
            f.write("%d,%f,%f,Desert,%f\n" % (i, 0.0, i - 90, temp[i]))
    class ColdLowTiles(Fake):
        def call(s, tool, **kw):
            if tool == 'jawa/world_tile_export': return {'success': True, 'path': cold_csv}
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/inspect_string' and s.tile is not None and temp.get(s.tile, 15.0) < 6.0:
                for th in r.get('things') or []:
                    lines = th.get('inspect') or []
                    if not any('Tree' in str(ln) for ln in lines):
                        th['inspect'] = [_re.sub(r'Growth rate: \d+%', 'Growth rate: 0%', ln) for ln in lines]
            return r
    for name in ("scene_crops_in_shade", "scene_whole_mountain_camp"):
        t = TestContext(ColdLowTiles())
        with SE._VirtualClock():
            dict(M.suite.chains)[name](t)
        bad = [(c.name, c.verdict, str(c.detail)[:160]) for c in t.components if c.verdict != "PASS"]
        assert not bad, "%s: %s" % (name, bad[:2])


def a_standing_lightning_front_is_ended_before_a_scene_reads():
    """Every low-sun tile lies inside the Weather Suite's terminator band, where each map carries a lightning storm that
    never ends (RM_WS_TerminatorFront, class GameCondition_Flashstorm, permanent, so the sky lock left it): a low scene
    map took a strike about every 300 ticks inside a 52-cell disc, with fires and Ignition's smoky sky (226 ash cells in
    8,280 ticks on tile 67540, DirectSun on ArchSmall 2026-12-13). The sky lock ends each condition of that class before
    its first advance, reads the class from the live def, and leaves a permanent condition of another class."""
    class Front(Fake):
        CLASSES = {'Mod_StandingFront': 'RimWorld.GameCondition_Flashstorm', 'Mod_Lock': 'Some.Mod.GameCondition_Lock'}
        unread = False
        def call(s, tool, **kw):
            if tool == 'jawa/weather_get':
                return {'success': True, 'weather': {'current': s.weather},
                        'conditions': [{'def': c, 'permanent': True} for c in sorted(s.conds)]}
            if tool == 'jawa/read_paths':
                reads = json.loads(kw.get('reads') or '[]')
                if reads and all(str(r.get('of') or '').startswith('def:GameConditionDef/') for r in reads):
                    if s.unread:
                        return {'success': False, 'refused': 'BAD_PATH'}
                    return {'success': True, 'values': [{'state': 'ok', 'v': s.CLASSES[r['of'].split('/', 1)[1]]} for r in reads]}
            if tool == 'jawa/safe_advance' and 'Mod_StandingFront' in s.conds:
                s.struck = True
            return Fake.call(s, tool, **kw)
    f = Front()
    f.conds = {'Mod_StandingFront', 'Mod_Lock'}
    with SE._VirtualClock():
        left = A.hold_sky_clear(f, 'toy')
    assert 'Mod_StandingFront' not in f.conds, "the standing lightning front still stands after the sky lock"
    assert not getattr(f, 'struck', False), "the clock ran under the lightning front before it was ended"
    assert 'Mod_Lock' in f.conds and left == ['Mod_Lock'], "a permanent condition of another class was ended: %s" % (left,)
    f = Front()
    f.conds = {'Mod_StandingFront'}
    f.unread = True
    try:
        with SE._VirtualClock():
            A.hold_sky_clear(f, 'toy')
        raise AssertionError("a condition whose class could not be read was taken as harmless")
    except A.CouldNotLook:
        pass


def the_sky_settle_waits_only_for_a_lerp_under_way():
    """The sky lock ran a flat 4,200-tick settle on every map of every scene (about 30 maps a pass; 70 s each at Normal
    speed), also on a fresh map whose weather was Clear before and after. It waits only for the rest of a lerp into
    Clear, and the whole settle when the reply cannot say (an older companion) or a condition was ended."""
    assert A.settle_ticks({'weather': {'current': 'Clear', 'last': 'Clear', 'curWeatherAge': 10}}) == 0
    assert A.settle_ticks({'weather': {'current': 'Clear', 'last': 'Rain', 'curWeatherAge': 1000}}) == A.WEATHER_SETTLE - 1000
    assert A.settle_ticks({'weather': {'current': 'Clear', 'last': 'Rain', 'curWeatherAge': 9000}}) == 0
    assert A.settle_ticks({'weather': {'current': 'Clear'}}) == A.WEATHER_SETTLE, "an unknown lerp was skipped"
    assert A.settle_ticks({'weather': {'current': 'Rain', 'last': 'Rain', 'curWeatherAge': 50}}) == A.WEATHER_SETTLE
    class Settled(Fake):
        def call(s, tool, **kw):
            if tool == 'jawa/weather_get':
                return {'success': True, 'weather': {'current': s.weather, 'last': 'Clear', 'curWeatherAge': 5},
                        'conditions': [{'def': c, 'permanent': True} for c in sorted(s.conds)]}
            return Fake.call(s, tool, **kw)
    f = Settled()
    f.conds = set()
    t0 = f.clock
    with SE._VirtualClock():
        A.hold_sky_clear(f, 'toy')
    assert f.clock == t0, "a settled clear sky still ran %d ticks" % (f.clock - t0)
    class Ended(Settled):
        def call(s, tool, **kw):
            if tool == 'jawa/weather_get':
                return {'success': True, 'weather': {'current': s.weather, 'last': 'Clear', 'curWeatherAge': 5},
                        'conditions': [{'def': c, 'permanent': False} for c in sorted(s.conds)]}
            return Fake.call(s, tool, **kw)
    f = Ended()
    f.conds = {'GrayPall'}
    t0 = f.clock
    with SE._VirtualClock():
        A.hold_sky_clear(f, 'toy')
    assert f.clock - t0 == A.WEATHER_SETTLE, "an ended condition did not get the whole settle: %d" % (f.clock - t0)


def a_look_frames_the_cells_the_scene_read():
    """DIRECTSUN_LOOK: the picture a judge compares with the test's numbers frames the cells the scene read (2 cells of
    margin), at most LOOK max_side cells a side about their middle, inside the map; a scene that read nothing has no
    frame (COULD NOT LOOK, never a picture of somewhere else)."""
    r = M.look_rect([(10, 10), (20, 15)], (120, 120))
    assert r[0] <= 10 and r[1] <= 10 and r[0] + r[2] > 20 and r[1] + r[3] > 15, "a read cell is out of frame: %s" % r
    big = M.look_rect([(0, 0), (100, 100)], (120, 120))
    assert big[2] <= M.LOOK["max_side"] and big[3] <= M.LOOK["max_side"], big
    edge = M.look_rect([(118, 118)], (120, 120))
    assert edge[0] + edge[2] <= 120 and edge[1] + edge[3] <= 120, "the frame leaves the map: %s" % edge
    assert M.look_rect([], (120, 120)) is None
    M.LOOK["cells"] = {}
    read = M.look_cells(lambda s, cells: ({}, {tuple(c): {'shade': 1.0} for c in cells}))
    read(None, [(3, 4), (5, 6)])
    assert set(M.LOOK["cells"]) == {(3, 4), (5, 6)}, "the shade read did not keep its cells for the look"
    got = set(M.look_placed({'x': 3, 'z': 4, 'ops': 'Wall:10,11;SolarGenerator:20,21', 'rect': '5,5,3,3'}))
    assert got == {(3, 4), (10, 11), (20, 21), (5, 5), (7, 7)}, "the cast a call places is not framed: %s" % got
    assert not M.look_placed({'rect': '0,0,250,250', 'cells': '1.5,2', 'ops': 'CLEAR:1,1,15,15'}), \
        "a whole-map rect, a cleared field or a fraction became a cell"
    assert set(M.look_placed({'ops': 'TreeOak:35,35,1,1'})) == {(35, 35)}


def a_scene_run_by_its_entry_point_loads_its_standing_map():
    """His order of 2026-12-14 (11:14 PM PST): tightly controlled saved maps for every test. A fresh random map each run
    made a verdict partly the map's luck (sun_by_height FAIL 1 in 9, the crown scene FAIL by afternoon map). Run by its
    entry point, the scene's first run makes the standing map (generated, sky settled, nothing of the scene on it) and
    saves it; a later run loads that save and generates nothing; a changed ask is a new map; inside the range (KEEP_TILES)
    the range's world stands and nothing is saved or loaded."""
    class Saves(Fake):
        def __init__(s):
            Fake.__init__(s)
            s.saves, s.gen, s.loads, s.calm = {}, 0, [], []
        def call(s, tool, **kw):
            if tool == 'rimworld/list_saves':
                s.lists = getattr(s, 'lists', 0) + 1
                return {'success': True, 'saves': [{'name': n} for n in sorted(s.saves)], 'page': {}}
            if tool == 'rimworld/save_game':
                s.saves[kw['saveName']] = (s.tile, s.biome, s.weather); return {'success': True}
            if tool == 'rimworld/load_game_ready':
                s.tile, s.biome, s.weather = s.saves[kw['saveName']]; s.loads.append(kw['saveName'])
                s.walls.clear(); s.roof.clear(); return {'success': True}
            if tool == 'jawa/quiet_site':
                s.calm = s.calm + [(kw.get('action'), kw.get('clear'), kw.get('except'))]
                return {'success': True, 'controls': [{'name': 'storyteller', 'status': 'HELD'},
                                                      {'name': 'incident_gate', 'status': 'CALM'}]}
            if tool == 'jawa/site_census':
                return {'success': True, 'maps': [{'id': 7, 'hostiles': list(getattr(s, 'hostiles', []))
                                                   + list(getattr(s, 'sealed', []))}]}
            if tool == 'jawa/kill_hostiles':        # hiddenOnly vanishes only what map generation sealed away
                s.kills = getattr(s, 'kills', []) + [kw]
                if kw.get('hiddenOnly') is True and not kw.get('dryRun'):
                    gone, s.sealed = list(getattr(s, 'sealed', [])), []
                    return {'success': True, 'killed': len(gone), 'killedPawns': gone, 'hostilesLeft': 0}
                return {'success': True, 'killed': 0, 'killedPawns': [], 'hostilesLeft': 0}
            if tool == 'rimworld/get_game_info':     # the loaded game plays only after a MapInitializing read
                s.reads = getattr(s, 'reads', 0) + 1
                return {'success': True, 'state': {'programState': 'Playing' if s.reads % 2 == 0 else 'MapInitializing'}}
            if tool == 'jawa/world_tile_map_generate':
                s.gen += 1
            return Fake.call(s, tool, **kw)
    f = Saves()
    def scene_toy(band=M.E_MID, biome='Desert'):
        return M.map_at(f, band, biome)
    was = dict(M.STANDING)
    try:
        M.STANDING.update(on=True, scene=None, n=0)
        M.SAVES_SEEN['names'] = None
        with SE._VirtualClock():
            mi = scene_toy()
        assert f.gen == 1 and len(f.saves) == 1 and not f.loads, "the first run did not make one standing map: %s" % f.saves
        name = list(f.saves)[0]
        assert name.startswith('DS_MAP_toy_1_') and name.endswith('_t%s' % mi.get('tile')), name
        assert ('calm', True, M.CALM_EXCEPT) in f.calm, "the standing map was saved without its quiet: %s" % f.calm
        assert not getattr(f, 'home_dropped', False), \
            "the home map was dropped before the standing save: no colonist is left and the loaded game ends (Game Over)"
        M.STANDING.update(scene=None, n=0)
        M.SAVES_SEEN['names'] = None        # a new run by the entry point lists the saves again
        with SE._VirtualClock():
            mi2 = scene_toy()
        assert f.gen == 1 and f.loads == [name] and mi2.get('tile') == mi.get('tile'), \
            "a second run generated a map instead of loading %s (generated %d, loads %s)" % (name, f.gen, f.loads)
        assert f.calm[-1][0] == 'reassert', "a loaded standing map was not held calm again: %s" % f.calm
        # a map that keeps a hostile after its quiet is never saved (the panels' Infestation, Steve2 2026-12-15)
        M.STANDING.update(scene=None, n=0)
        f.hostiles = [{'id': 'Megaspider1', 'def': 'Megaspider'}]
        saved = len(f.saves)
        try:
            with SE._VirtualClock():
                scene_toy(biome='RM_Pyrelands')
            raise AssertionError("a map with a hostile left was saved as a standing map")
        except Exception as e:  # noqa: BLE001  the judge's ExpectationFailed
            assert 'not quiet' in str(e), e
        assert len(f.saves) == saved, "a map with a hostile left was saved: %s" % sorted(f.saves)
        f.hostiles = []
        # ancient soldiers asleep in the quicktest home map's caskets (dormant, held, fogged) are not a threat that the
        # calm clears; they vanish by kill_hostiles hiddenOnly and the map is saved (ArchSmall 2026-12-15: six
        # AncientSoldier of AncientsHostile held every scene_drawn_shade run UNMEASURED 'not quiet before its save')
        f.sealed = [{'id': 'Human3227', 'def': 'Human', 'kind': 'AncientSoldier', 'dormant': True, 'held': True,
                     'fogged': True}]
        M.STANDING.update(scene=None, n=0)
        with SE._VirtualClock():
            scene_toy(biome='AridShrubland')
        assert not f.sealed and len(f.saves) == saved + 1, \
            "sealed sleepers kept the standing map from its save: sealed %s, saves %s" % (f.sealed, sorted(f.saves))
        assert all(k.get('hiddenOnly') is True for k in f.kills), "the quiet killed more than the sealed: %s" % f.kills
        saved += 1
        f.gen -= 1
        f.gen -= 1
        M.STANDING.update(scene=None, n=0)
        with SE._VirtualClock():
            scene_toy(biome='TemperateForest')
        assert f.gen == 2 and len(f.saves) == 3, "a changed ask loaded the old map: %s" % sorted(f.saves)
        assert f.lists == 2, "the saves were listed %d times for two runs: one listing serves every map of a run" % f.lists
        M.STANDING.update(scene=None, n=0)
        M.KEEP_TILES = {999}
        with SE._VirtualClock():
            scene_toy()
        assert f.gen == 3 and len(f.saves) == 3 and len(f.loads) == 1, "inside the range a save was made or loaded"
    finally:
        M.KEEP_TILES = set()
        M.STANDING.clear(); M.STANDING.update(was)
        M.SAVES_SEEN['names'] = None


def a_fresh_range_map_keeps_no_hostile():
    """Inside the range (KEEP_TILES) each run generates a fresh map, and no calm of the scene's own runs there: a
    Mountainous map's hidden hive woke with the map (a Megaspider, a Megascarab and a Spelopede awake at (89..90, 60..61)
    from the first census of the band camp's map), the staging cleared the hive with the rock, and in the 2000 ticks of
    sc_band_takes_heat_and_light's foil the insects took the open panel 30 cells away (SolarGenerator88855 gone, its twin
    at full 300 HP: DirectSun rehearsals on ArchSmall 2026-12-16, twice). A fresh map, and each whole-map clear of rock,
    vanishes every hostile pawn on it (jawa/kill_hostiles hiddenOnly false), so a scene's site holds only its cast."""
    class Hive(Fake):
        def call(s, tool, **kw):
            if tool == 'jawa/world_tile_map_generate':
                s.hostiles = [{'id': 'Megaspider1', 'def': 'Megaspider'}, {'id': 'Spelopede1', 'def': 'Spelopede'}]
            if tool == 'jawa/kill_hostiles':
                s.kills = getattr(s, 'kills', []) + [kw]
                gone = [] if kw.get('hiddenOnly') else list(getattr(s, 'hostiles', []))
                if not kw.get('hiddenOnly'):
                    s.hostiles = []
                return {'success': True, 'killed': len(gone), 'killedPawns': gone, 'hostilesLeft': 0}
            return Fake.call(s, tool, **kw)
    f = Hive()
    try:
        M.KEEP_TILES = {999}
        with SE._VirtualClock():
            M.map_at(f, M.E_MID, 'Desert', hilliness='Mountainous')
        assert not getattr(f, 'hostiles', None), "a fresh range map kept its hostiles: %s" % f.hostiles
        assert any(k.get('hiddenOnly') is False for k in getattr(f, 'kills', [])), \
            "no awake hostile was vanished on the fresh map: %s" % getattr(f, 'kills', None)
        # the hive's next insect, after the map came: the whole-map clear of rock vanishes it too
        f.hostiles = [{'id': 'Megascarab1', 'def': 'Megascarab'}]
        with SE._VirtualClock():
            M.clear_map_rock(f, (120, 120))
        assert not f.hostiles, "the whole-map clear of rock kept a hostile: %s" % f.hostiles
    finally:
        M.KEEP_TILES = set()


def a_held_colonist_stays_held_through_a_long_scene():
    """The game undrafts a drafted colonist that has only waited for 10,000 ticks (AutoUndrafter), and a clock jump passes
    that at once: the settings camp's open colonist took an idle job and left its cell, and where it stood in shade the
    heat part read gone under whatever row was being read ('treeCanopyShadeEnabled: other rows' part(s) ['heat'] gone',
    offset 31.5 -> 0.0, the colonist at another cell with job Meditate from JobGiver_IdleJoy: DirectSun rehearsal on
    ArchSmall 2026-12-12). Each read drafts the colonist anew and walks it back to its cell."""
    class AutoUndraft(Fake):
        def call(s, tool, **kw):
            if not hasattr(s, 'since'): s.since = {}
            was = set(s.drafted)
            r = Fake.call(s, tool, **kw)
            for pid in s.drafted - was: s.since[pid] = s.clock              # drafted anew: the idle clock starts
            if tool == 'jawa/order_pawn': s.since[kw.get('pawnId')] = s.clock
            if tool in ('jawa/safe_advance', 'jawa/time_set_ticks'):
                for pid in [p for p in s.drafted if p in s.colonists and s.clock - s.since.get(p, s.clock) >= 10000]:
                    s.drafted.discard(pid)                                  # freed: it idles off under a roof
                    x, z = s.pos[pid]
                    s.pos[pid] = (x + 3, z + 3); s.roof.add(s.pos[pid])
            return r
    chain = dict(M.suite.chains)["scene_settings_each_off"]
    t = TestContext(AutoUndraft())
    with SE._VirtualClock():
        chain(t)
    bad = [(c.name, c.verdict, str(c.detail)[:200]) for c in t.components if c.verdict != "PASS"]
    assert not bad, "settings: %s" % (bad[:2],)


def crops_take_no_band_where_the_high_sun_throws_none():
    """The mod's mountain rises from an edge of height about one (RM_MountainShade.HeightAt), so under a sun near E 74 its
    band past the edge is empty, as a wall's lee is: the high tile's crops read their shaded rows in the mast's lee, and
    the band row stands on the low tile ('high: no mountain band cell', DirectSun rehearsal on Steve1 2026-12-12)."""
    class NoHighBand(Fake):
        def mband_len(s, x, z):
            return 0 if s.elev() >= 60.0 else Fake.mband_len(s, x, z)
        def in_mountain_band(s, c):
            return Fake.in_mountain_band(s, c) and s.mband_len(0, 0) != 0 if s.elev() >= 60.0 else Fake.in_mountain_band(s, c)
    chain = dict(M.suite.chains)["scene_crops_in_shade"]
    t = TestContext(NoHighBand())
    with SE._VirtualClock():
        chain(t)
    bad = [(c.name, c.verdict, str(c.detail)[:160]) for c in t.components if c.verdict != "PASS"]
    assert not bad, "crops: %s" % (bad,)


def camp_open_colonist_stands_in_open_sun():
    """Two cells past the massif's band the ray can cross another caster's lee (the ridge's or the outcrop's): the camp's
    open colonist felt 0.0 there while the tent colonist felt 2.0 ('low: colonist offsets unreadable (open 0.0 band 0.0
    tent 1.99)', DirectSun rehearsal on Steve1 2026-12-12). The open cell is one that reads open sun."""
    class LeePastBand(Fake):
        def cell(s, c):
            r = Fake.cell(s, c)
            x, z = c
            if r['shade'] == 0 and s.elev() < 25.0 and not s.in_mountain_band(c) and any(
                    s.in_mountain_band((x - k, z)) for k in (1, 2, 3)):
                r = dict(r, shade=1.0, cause='lee', exposure=0.0)
            return r
    chain = dict(M.suite.chains)["scene_whole_mountain_camp"]
    t = TestContext(LeePastBand())
    with SE._VirtualClock():
        chain(t)
    bad = [(c.name, c.verdict, str(c.detail)[:160]) for c in t.components if c.verdict != "PASS"]
    assert not bad, "camp: %s" % (bad,)


def camp_open_cell_stays_on_the_arena_soil():
    """The stage paints soil on its 70 x 70 arena alone, and a desert map's ground outside it takes no rice: an open cell
    searched far along the ray left the arena ('low: camp rice missing', DirectSun rehearsal on Steve1 2026-12-12)."""
    class FarLeeNoSoil(Fake):
        soil = None
        def cell(s, c):
            r = Fake.cell(s, c)
            x, z = c
            if r['shade'] == 0 and s.elev() < 25.0 and not s.in_mountain_band(c) and any(
                    s.in_mountain_band((x - k, z)) for k in (1, 2, 3)):
                r = dict(r, shade=1.0, cause='lee', exposure=0.0)
            return r
        def call(s, tool, **kw):
            if tool == 'jawa/set_terrain_batch':
                for op in filter(None, kw['ops'].split(';')):
                    d, rect = op.split(':', 1)
                    if d == 'Soil':
                        x, z, w, h = (list(map(int, rect.split(','))) + [1, 1])[:4]
                        s.soil = {(x + i, z + j) for i in range(w) for j in range(h)}
            if tool == 'jawa/set_plants' and s.soil is not None:
                keep = []
                for op in filter(None, kw['ops'].split(';')):
                    d, rect = op.split(':', 1)
                    x, z = map(int, rect.split(',')[:2])
                    if d.startswith('Plant_Tree') or d == 'CLEAR' or (x, z) in s.soil:
                        keep.append(op)
                kw = dict(kw, ops=';'.join(keep))
                if not keep:
                    return {'success': True, 'planted': 0}
            return Fake.call(s, tool, **kw)
    chain = dict(M.suite.chains)["scene_whole_mountain_camp"]
    t = TestContext(FarLeeNoSoil())
    with SE._VirtualClock():
        chain(t)
    bad = [(c.name, c.verdict, str(c.detail)[:160]) for c in t.components if c.verdict != "PASS"]
    assert not bad, "camp: %s" % (bad,)


def crops_are_read_at_local_noon():
    """Vanilla's sky glow rises through the morning and is lower at a high latitude: at local hour 10 the camp's open rice
    read 'Growth rate: 0% (needs light level 51%)' (DirectSun rehearsal on Steve1 2026-12-12), so the light scenes read at
    local noon."""
    import re as _re
    class Morning(Fake):
        def call(s, tool, **kw):
            r = Fake.call(s, tool, **kw)
            tid = kw.get('thingIds')
            if tool == 'jawa/inspect_string' and tid in s.things and not s.things[tid][2].startswith('Plant_Tree'):
                c = s.things[tid][:2]
                lit = any(abs(c[0] - lx) <= 2 and abs(c[1] - lz) <= 2 for lx, lz in s.lamps & s.lamp_on)
                if not lit and abs(s.hour - 12.0) > 1.5:
                    r['things'][0]['inspect'] = [_re.sub(r'Growth rate: \d+%.*', 'Growth rate: 0% (needs light level 51%)', ln)
                                                 for ln in r['things'][0]['inspect']]
            return r
    for name in ("scene_whole_mountain_camp", "scene_crops_in_shade"):
        chain = dict(M.suite.chains)[name]
        t = TestContext(Morning())
        with SE._VirtualClock():
            chain(t)
        bad = [(c.name, c.verdict, str(c.detail)[:160]) for c in t.components if c.verdict != "PASS"]
        assert not bad, "%s: %s" % (name, bad)


def a_resting_open_crop_is_no_comparison():
    """The crop in open sun at rate 0 (night, or a tile too hot for it) is no chance to compare: UNMEASURED, not FAIL."""
    M.need_open_grows(12.0, "open")
    try:
        M.need_open_grows(0.0, "open")
    except Exception as e:  # noqa: BLE001
        assert M._is_expectation(e) and "UNMEASURED" in str(e), e
    else:
        raise AssertionError("an open crop at rate 0 passed as a comparison")


def air_heat_waits_from_the_tick_it_reads():
    was = A.adult_colonist
    A.adult_colonist = lambda s, c: "P1"
    try:
        for over in (0, 5):
            row = A.air_heat_row(Forge(over), (5, 5))
            assert row["verdict"] == "PASS", "a clock that stops %d tick(s) late: %s" % (over, row)
        # a shade tent makes a room: its cell's temperature follows the outdoor air hundreds of ticks late, and the
        # colonist under it felt the air fall -0.04 C 122 ticks after the air heat went off (DirectSun visit 2 and
        # rehearsal 15, ArchSmall 2026-12-15: cell temperature 36.2 C beside an outdoor 21.2 C); the row waits for the
        # cell to follow the air before it reads the colonist
        row = A.air_heat_row(Forge(0, room_lag=700), (5, 5))
        assert row["verdict"] == "PASS", "a tent room that follows the air 700 ticks late: %s" % row
        # the claim's other half: shade takes the sun's part only, so the colonist in shade still feels the hot air
        row = A.air_heat_row(Forge(0, shade_cools_air=True), (5, 5))
        assert row["verdict"] == "FAIL" and "colonist in shade" in " ".join(row.get("fails") or []), \
            "shade that took the air's heat passed: %s" % row
    finally:
        A.adult_colonist = was


def the_moving_shade_is_read_in_the_tick_of_its_refresh():
    """The mod writes a creature's moving shade once in 60 ticks, from the cell the creature stands on in the tick that
    ends on TicksGame % 60 == 30 (RM_MapComponent_ShadeGrid.MapComponentTick, MovingShadeRefreshTicks), and a harrok
    wanders. A scene that reads the harrok's cell at any other tick reads a cell the harrok stepped onto after the last
    refresh, and the lee still lies by the cell before it: "readout mismatches: moving->''" on the real build (DirectSun
    rehearsal 8 on ArchSmall, 2026-12-13; the visit after it read 3 of 3). The world below keeps the mod's order: every
    tick the harrok may step, then the refresh; the scenes that read a harrok's lee must read PASS at every start tick."""
    class Stepping(Fake):
        every = 29                          # ticks between two steps of the wandering harrok (about a cell in 27 ticks)
        def __init__(s, phase, off):
            Fake.__init__(s); s.clock += phase; s.off = off; s.lee_at = {}; s.side = {}
        def call(s, tool, **kw):
            c0 = s.clock
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/spawn_pawn':
                for h in s.harroks: s.lee_at.setdefault(h, s.pos[h])     # a spawned caster is written at once
            if tool == 'jawa/safe_advance':
                # an ordered walk holds the harrok until it arrives; from there it wanders again
                walking = {pid for pid, path in getattr(s, 'walk', {}).items() if s.pos.get(pid) != path[-1]}
                s.walk = {pid: path for pid, path in getattr(s, 'walk', {}).items() if pid in walking}
                for c in range(c0 + 1, s.clock + 1):
                    if (c + s.off) % s.every == 0:
                        for h in s.harroks:
                            if h in s.pos and h not in walking:
                                d = 1 if not s.side.get(h) else -1    # a step across the sun, there and back
                                s.side[h] = not s.side.get(h); s.pos[h] = (s.pos[h][0], s.pos[h][1] + d)
                    if c % 60 == 30:
                        s.lee_at = {h: s.pos[h] for h in s.harroks if h in s.pos}
            return r
        def cell(s, c):
            real = s.pos; s.pos = dict(real, **s.lee_at)
            try:
                return Fake.cell(s, c)
            finally:
                s.pos = real
    # the toy can show the fault: a harrok that stepped since the refresh has no lee by its cell
    g = Stepping(0, 0)
    g.call('jawa/spawn_pawn', kindDef='RM_Harrok', x=20, z=20, count=1)
    g.call('jawa/safe_advance', ticks=(30 - g.clock) % 60 + 29)
    (h,) = g.harroks
    here = g.pos[h]
    assert here != g.lee_at[h] and not g.cell((here[0] + 1, here[1]))['cause'], "the toy harrok did not outrun its lee: %s %s" % (here, g.lee_at)
    g.call('jawa/safe_advance', ticks=(30 - g.clock) % 60)
    here = g.pos[h]
    assert g.cell((here[0] + 1, here[1]))['cause'] == 'moving shade', "the toy lee is not by the harrok in the refresh tick"
    bad = []
    for name in ("scene_readouts_name_cause", "scene_creature_lee_moves"):
        chain = dict(M.suite.chains)[name]
        for phase in range(0, 60, 7):
            for off in range(Stepping.every):
                t = TestContext(Stepping(phase, off))
                with SE._VirtualClock(), contextlib.redirect_stdout(io.StringIO()):
                    chain(t)
                bad += ["%s/%s start tick +%d step offset %d: %s %s" % (name, c.name, phase, off, c.verdict, str(c.detail)[:90])
                        for c in t.components if c.verdict != "PASS"]
    assert not bad, "%d reading(s) of a stepping harrok are not PASS, first: %s" % (len(bad), bad[:2])


def the_harrok_stands_clear_of_other_shade_when_its_lee_is_read():
    """The mod names the strongest cause at a cell and puts 'moving shade' last on a tie (RM_SunHeatMath.ShadeCauseWord),
    and a harrok wanders: one that has strayed beside the tent has its down-sun cell in the tent's shade, and the readout
    there is the tent's on the real build too ("readout mismatches: moving->'shade tent'", read on ArchBig 2026-12-13
    with the harrok beside the tent). The scene reads which cells round the harrok's place no other cause shades before
    any harrok stands, sends a strayed harrok back, and reads UNMEASURED when it will not stay clear."""
    class Straying(Fake):
        """After its first wait the harrok stands two cells up-sun of the tent; an order brings it back."""
        strayed = False
        def call(s, tool, **kw):
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/safe_advance' and s.harroks and s.tents and not s.strayed and kw.get('ticks', 0) >= 60:
                (tx, tz) = sorted(s.tents)[0]
                for h in s.harroks: s.pos[h] = (tx - 2, tz)
                s.strayed = True
            return r
    chain = dict(M.suite.chains)["scene_readouts_name_cause"]
    g = Straying()
    t = TestContext(g)
    with SE._VirtualClock(), contextlib.redirect_stdout(io.StringIO()):
        chain(t)
    bad = [(c.name, c.verdict, str(c.detail)[:120]) for c in t.components if c.verdict != "PASS"]
    assert g.strayed and not bad and len(t.components) == 3, "a harrok that strayed beside the tent: %s" % (bad or [c.name for c in t.components])

    class Stubborn(Straying):
        """It goes back beside the tent whatever it is ordered."""
        def call(s, tool, **kw):
            if tool == 'jawa/order_pawn' and kw['pawnId'] in s.harroks:
                return {'success': True}
            return Straying.call(s, tool, **kw)
    t = TestContext(Stubborn())
    with SE._VirtualClock(), contextlib.redirect_stdout(io.StringIO()):
        chain(t)
    got = {c.name: (c.verdict, str(c.detail)[:140]) for c in t.components}
    assert got.get("start_all_causes", ("", ""))[0] == "UNMEASURED" and "FAIL" not in [v for v, _ in got.values()], (
        "a harrok that will not leave the tent's shade is the site's, not a FAIL: %s" % got)

    class ShadedPlace(Fake):
        """A wall stands on the harrok's place before any harrok does: its lee lies on the place's down-sun cell."""
        def call(s, tool, **kw):
            if tool == 'jawa/spawn_pawn' and kw.get('kindDef') == 'RM_Harrok':
                assert (kw['x'], kw['z']) not in s.walls, "the harrok was spawned on a place read shaded"
            r = Fake.call(s, tool, **kw)
            if tool == 'jawa/set_plants' and not getattr(s, 'walled', False):
                s.walled = True
                s.walls.add(s.harrok_place_wall)
            return r
    g = ShadedPlace()
    orig_spawn = {}
    class Find(Fake):
        def call(s, tool, **kw):
            if tool == 'jawa/spawn_pawn' and kw.get('kindDef') == 'RM_Harrok': orig_spawn['at'] = (kw['x'], kw['z'])
            return Fake.call(s, tool, **kw)
    with SE._VirtualClock(), contextlib.redirect_stdout(io.StringIO()):
        chain(TestContext(Find()))
    g.harrok_place_wall = orig_spawn['at']
    t = TestContext(g)
    with SE._VirtualClock(), contextlib.redirect_stdout(io.StringIO()):
        chain(t)
    got = {c.name: (c.verdict, str(c.detail)[:140]) for c in t.components}
    assert got.get("start_all_causes", ("", ""))[0] == "UNMEASURED" and "before any harrok" in got["start_all_causes"][1], (
        "a harrok's place that another cause shades is the site's: %s" % got)


def advance_goes_on_after_a_part():
    """A part of an advance that ran ticks goes on, whatever its state reads; a part that runs none stops the scene
    (scene_mountain_band_drawn, visit 1, Steve2 2026-12-11: 420 of 4200 ticks, the state a dict of the game's state)."""
    class Parts:
        def __init__(self, runs):
            self.runs, self.asked = list(runs), []

        def call(self, tool, **kw):
            if tool == 'jawa/map_info': return {'success': True, 'mapId': 8}
            if tool == 'jawa/safe_advance':
                self.asked.append(kw['ticks'])
                ran = self.runs.pop(0) if self.runs else kw['ticks']
                return {'success': True, 'executed': ran, 'state': {'programState': 'Playing', 'paused': True}}
            return {'success': True}
    s = Parts([420])
    A.advance(s, 4200)
    assert s.asked == [4200, 3780], "a partial part did not go on: %s" % s.asked
    stuck = Parts([420, 0])
    try:
        A.advance(stuck, 4200)
        raise AssertionError("a part that ran 0 ticks did not stop the advance")
    except A.CouldNotLook as e:
        assert "420 of 4200" in str(e), str(e)


def the_herd_watch_is_one_recorded_run():
    """On the quiet range a herd watch plays its WATCH_TICKS in one recorded run (RangeBridge.advance_recorded) and never
    stops the clock to read a census: it was 167 runs of 30 ticks a herd, each about 18 calls with the game paused
    (DirectSun herd rehearse, Steve1 2026-12-14: 501 s, paused 81% of it). A dash seen in the run's tracks is a dash, and
    a herd with no dash reads none."""
    class Range(Fake):
        def __init__(s):
            Fake.__init__(s); s.sent = []; s.recorded = []
        def call(s, tool, **kw):
            s.sent.append(tool); return Fake.call(s, tool, **kw)
        def advance_recorded(s, ticks, probes):
            s.recorded.append((ticks, sorted(probes)))
            t0 = s.clock; s.clock += ticks
            first = sorted({p['pawn'] for p in probes.values()})[0]
            rows = []
            for pid in sorted({p['pawn'] for p in probes.values()}):
                rows += [{'name': pid + '/x', 'tick': t0, 'st': 'ok', 'v': 50.0}, {'name': pid + '/z', 'tick': t0, 'st': 'ok', 'v': 60.0},
                         {'name': pid + '/job', 'tick': t0, 'st': 'ok', 'v': 'Wander'}, {'name': pid + '/jobid', 'tick': t0, 'st': 'ok', 'v': 7.0}]
                if pid == first and s.dash:
                    rows += [{'name': pid + '/job', 'tick': t0 + 900, 'st': 'ok', 'v': 'RM_ShadeDash'},
                             {'name': pid + '/jobid', 'tick': t0 + 900, 'st': 'ok', 'v': 8.0},
                             {'name': pid + '/x', 'tick': t0 + 950, 'st': 'ok', 'v': 54.0}]
            return {'success': True, 'executed': ticks, 'track': rows}
    for dash in (True, False):
        f = Range(); f.dash = dash
        got = M.watch_herd(f, 'Alpaca', (50, 60))
        assert len(f.recorded) == 1 and f.recorded[0][0] == M.WATCH_TICKS, "one run of %d ticks: %s" % (M.WATCH_TICKS, f.recorded)
        assert len(f.recorded[0][1]) == 4 * M.HERD, "each animal's x, z, job and job id: %s" % (f.recorded[0][1],)
        assert 'jawa/pawn_census' not in f.sent and 'jawa/safe_advance' not in f.sent, "the clock stopped to read: %s" % f.sent
        first = sorted(got['jobs'])[0]
        assert got['dashed'] == ([first] if dash else []), got['dashed']
        if dash:
            assert got['seen'][first] == {'jobs': ['Wander', 'RM_ShadeDash'], 'thinks': 2, 'from': [(50, 60)], 'to': [(54, 60)]}, got['seen'][first]


def advance_keeps_map():
    """A.advance puts the current map back when an advance moves the view (visit 1, Steve2 2026-12-11: a 4200-tick
    weather settle on a fresh E 14 map handed the view to the earlier E 35 map, and the scene read the wrong sun)."""
    class Moving:
        def __init__(self):
            self.cur = 8
            self.sets = []
            self.advances = []

        def call(self, tool, **kw):
            if tool == 'jawa/map_info': return {'success': True, 'mapId': self.cur}
            if tool == 'jawa/safe_advance':
                self.advances.append((self.cur, kw['ticks']))
                if len(self.advances) == 1:
                    self.cur = 7
                    return {'success': True, 'executed': 60, 'state': 'stopped'}
                return {'success': True, 'executed': kw['ticks'], 'state': 'done'}
            if tool == 'jawa/set_current_map': self.sets.append(kw.get('mapId')); self.cur = kw['mapId']; return {'success': True}
            return {'success': True}
    s = Moving()
    with contextlib.redirect_stdout(io.StringIO()):
        A.advance(s, 4200)
    assert s.advances == [(8, 4200), (8, 4140)], "advances ran on these maps: %s" % s.advances
    assert s.cur == 8 and s.sets == [8], "the advance left the view on map %s (set_current_map calls %s)" % (s.cur, s.sets)


def a_stepped_walk_reads_its_map_once_per_step():
    """walk_trace advances the clock in many short parts (a walk of up to 3,000 ticks in steps of 6), and A.advance read
    the current map before each part although the part before had just read it back. A walk reads the home map once,
    then once after each part (the check that the part left the view home)."""
    class Walk:
        def __init__(self):
            self.tools = []

        def call(self, tool, **kw):
            self.tools.append(tool)
            if tool == 'jawa/map_info': return {'success': True, 'mapId': 8}
            if tool == 'jawa/safe_advance': return {'success': True, 'executed': kw['ticks'], 'state': 'done'}
            return {'success': True, 'pawns': [{'id': 'p', 'x': 1, 'z': 1}]}
    s = Walk()
    M.walk_trace(s, 'p', (50, 50), drafted=None, ticks=60, step=6)
    parts, reads = s.tools.count('jawa/safe_advance'), s.tools.count('jawa/map_info')
    assert parts == 10, "the walk ran %d parts, not 10: %s" % (parts, s.tools)
    assert reads == parts + 1, "the walk read the map %d times for %d parts" % (reads, parts)


# A component that a realistic toy world shows wrong and that waits on a named item: printed, never counted green.
KNOWN_OPEN = {}


def main():
    bad = []
    for check in (silent_chain_is_reported, advance_keeps_map, a_stepped_walk_reads_its_map_once_per_step, the_herd_watch_is_one_recorded_run, advance_goes_on_after_a_part, the_moving_shade_is_read_in_the_tick_of_its_refresh,
                  the_harrok_stands_clear_of_other_shade_when_its_lee_is_read,
                  shared_wrong_sun_offset_fails, wrong_canopy_species_fails,
                  air_heat_waits_from_the_tick_it_reads, a_resting_open_crop_is_no_comparison,
                  outcrop_stands_out_of_the_band, ridge_stands_beside_the_massif_under_a_sun_along_z,
                  a_band_cut_by_another_roof_is_a_site_fault,
                  massif_and_ridge_stand_clear_under_every_sun,
                  camp_shade_stands_within_the_herds_reach,
                  the_dash_herd_is_a_kind_the_sun_heats,
                  a_hot_camp_takes_the_bands_hottest_tile,
                  a_world_with_no_warm_tile_under_a_low_sun_gives_its_warmest,
                  a_forest_square_is_found_with_the_trees_around_it_cleared,
                  a_camp_tent_is_made_of_cloth_not_steel,
                  the_lee_scenes_awning_is_made_of_cloth_not_steel,
                  a_camp_whose_tent_is_lost_is_staged_again_on_another_tile,
                  a_camp_with_no_tent_or_a_strayed_colonist_is_a_site_fault,
                  glow_is_compared_where_no_lamp_shines,
                  reading_at_noon_keeps_the_season, a_colonist_the_day_took_is_a_site_that_did_not_hold, a_part_that_cannot_be_read_is_not_a_part_gone,
                  a_wait_for_the_shade_grid_covers_a_whole_rebuild,
                  a_dark_season_tile_is_read_in_its_lit_season,
                  crop_scenes_take_a_tile_where_crops_grow,
                  a_held_colonist_stays_held_through_a_long_scene,
                  a_standing_lightning_front_is_ended_before_a_scene_reads,
                  the_sky_settle_waits_only_for_a_lerp_under_way,
                  a_scene_run_by_its_entry_point_loads_its_standing_map, a_fresh_range_map_keeps_no_hostile,
                  a_look_frames_the_cells_the_scene_read,
                  camp_herd_is_a_kind_the_sun_heats, band_foil_reads_the_map_that_stands,
                  band_foil_lets_the_open_half_carry_its_own_shade, settings_camp_colonist_outlives_the_scene,
                  lamp_row_matches_a_lamp_lit_twin, crops_take_no_band_where_the_high_sun_throws_none,
                  camp_open_colonist_stands_in_open_sun, camp_open_cell_stays_on_the_arena_soil,
                  a_cold_season_tile_is_read_in_its_warm_season,
                  a_crown_is_read_in_the_season_it_has_leaves,
                  crops_are_read_at_local_noon):
        try:
            check()
        except AssertionError as e:
            bad.append("%s: %s" % (check.__name__, e))
    base = run(Fake)
    required = {
        "scene_cover_at_two_heights": {
            "start_small_list_and_fixed_sun", "cover_high_sun", "foil_parasol_row_off", "cover_low_sun",
        },
        "check_tick_cost": {"tick_cost_all_on", "tick_cost_all_off"},
    }
    for chain, components in required.items():
        missing = components - {c for n, c, _, _ in base if n == chain}
        if missing:
            bad.append("toy world: %s skipped %s" % (chain, ", ".join(sorted(missing))))
    for n, c, v, d in base:
        if v != "PASS" and (n, c) in KNOWN_OPEN:
            print("KNOWN OPEN toy world: %s/%s reads %s (%s)" % (n, c, v, KNOWN_OPEN[(n, c)]))
        elif v != "PASS":
            bad.append("toy world: %s/%s reads %s: %s" % (n, c, v, d))
    print("toy world: %d components, %d PASS" % (len(base), sum(1 for r in base if r[2] == "PASS")))
    me = open(os.path.abspath(__file__), encoding="utf-8").read()
    w0, w1 = me.index("def rects(ops):"), me.index("\ndef run(fake_cls):")
    world = me[w0:w1]
    for name, (a, b) in MUT.items():
        if world.count(a) != 1:
            bad.append("mutant %s: its anchor is not in the toy world once" % name)
            continue
        ns = dict(globals())
        exec(compile(world.replace(a, b), "mutant_" + name, "exec"), ns)
        rows = run(ns["Fake"])
        fails = [r for r in rows if r[2] == "FAIL"]
        print("%-20s %s" % (name, ("CAUGHT %s/%s" % fails[0][:2]) if fails else "NOT CAUGHT"))
        if not fails:
            bad.append("mutant %s not caught" % name)
    with contextlib.redirect_stdout(io.StringIO()):
        vac = SE.suite_vacuous(M.suite)
    print("empty game: %d components read PASS" % len(vac))
    if vac:
        bad.append("PASS on an empty game: %s" % vac[:4])
    try:
        cover_without_walk_out()
    except AssertionError as e:
        bad.append("interrupted cover scene: %s" % e)
    for b in bad:
        print("FAIL " + b)
    print("ALL PASS" if not bad else "FAILED %d" % len(bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
