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
        s.colonists = set(); s.idle = {}; s.big_trees = set()
        # the clock: test maps were generated at local night in visit 1 (hour 2.6); vanilla's sky glow follows it
        s.clock = 500000; s.hour = 2.6
    def day(s): return 6.0 <= s.hour <= 18.0
    def on(s, f, d=True): v = s.set.get(f); return d if v is None else v.lower() == 'true'
    def elev(s): return 90.0 - abs((s.tile if s.tile is not None else 45) - 90.0)
    def weather_factor(s): return 0.5 if s.weather == 'Overcast' else 1.0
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
        if tool == 'jawa/running_mods': return {'success': True, 'packageIds': pk}
        if tool == 'jawa/static_call':
            m = kw['method']
            if m.startswith('get_'): return {'success': True, 'result': 'True'}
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
                    parts.append('%d,%d=%.3f' % (x, z, a))
                return {'success': True, 'result': ';'.join(parts)}
            if m == 'CrownShadowReport':
                bd = 50 if (s.on('renderedCrownShadows') and s.on('mountainShadeEnabled') and (s.mroof_thick or s.mroof_thin)) else 0
                return {'success': True, 'result': 'enabled=%s built=0 drawn=0 meshes=%d rebuildMs=0.5 drawUsMean=10 frameMsMean=16 frames=5 bandBuilt=%d bandDrawn=%d' % (
                    s.on('renderedCrownShadows'), 1 if bd else 0, bd, bd)}
            return {'success': True, 'result': '1.0'}
        if tool == 'jawa/read_paths':
            reads = json.loads(kw.get('reads') or '[]')
            out = []
            for r in reads:
                of, path = str(r.get('of') or ''), str(r.get('path') or '')
                if 'stellar' in path: out.append({'state': 'ok', 'v': 0})
                elif path == 'tickManager.ticksGameInt': out.append({'state': 'ok', 'v': s.clock})
                elif path == 'maps.Count': out.append({'state': 'ok', 'v': 2 if s.tile is not None else 1})
                elif path.startswith('maps[') and path.endswith('tile.tileId'):
                    out.append({'state': 'ok', 'v': s.tile if (path.startswith('maps[1]') and s.tile is not None) else 0})
                elif path == 'ambientTemp' and of.startswith('thing:'):
                    pid = of.split(':', 1)[1]
                    base = (-15.0 if s.biome == 'IceSheet' else 32.0) - (20.0 if 'ColdSnap' in s.conds else 0.0)
                    out.append({'state': 'ok', 'v': base + s.pawn_offset(pid)})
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
            s.tile = None
            return {'success': True, 'mapCountBefore': had, 'mapCountAfter': had - 1}
        if tool == 'jawa/world_tile_map_generate':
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
        if tool == 'jawa/safe_advance':
            s.ticks += kw.get('ticks', 0); s.clock += kw.get('ticks', 0); s.hour = (s.hour + kw.get('ticks', 0) / 2500.0) % 24.0
            return {'success': True, 'executed': kw.get('ticks', 0), 'state': 'done'}
        if tool == 'jawa/build_batch':
            for d, (x, z, w, h) in rects(kw['ops']):
                if d == 'RM_ShadeTent': s.tents.add((x, z))
                elif d == 'Sandstone': s.rocks.add((x, z))
                elif d == 'RM_LongShadeMast': s.masts.add((x, z))
                elif d == 'RM_LureAwning': s.awnings.add((x, z))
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
                if d == 'CLEAR':
                    pts = {(x + i, z + j) for i in range(w) for j in range(h)}
                    s.trees -= pts
                elif d.startswith('Plant_Tree'):
                    # a staged pine is grown and drawn 3 cells (the scenes' hc 0.5 x 3.0): a full 3 x 3 crown
                    s.trees.add((x, z)); s.big_trees.add((x, z)); s.n += 1; s.things['T%d' % s.n] = (x, z, d)
                elif d.startswith('Plant_'): s.n += 1; s.things['C%d' % s.n] = (x, z, d)
            return {'success': True, 'planted': 1}
        if tool == 'jawa/spawn_pawn':
            out = []
            for i in range(kw.get('count', 1)):
                s.n += 1; pid = 'P%d' % s.n; s.pos[pid] = (kw['x'], kw['z']); out.append({'id': pid})
                if kw.get('kindDef') == 'RM_Harrok': s.harroks.add(pid)
                if kw.get('kindDef') == 'Colonist': s.colonists.add(pid)
            return {'success': True, 'pawns': out}
        if tool == 'jawa/pawn_gear':
            if kw.get('action') == 'wear':
                if 'Goggles' in str(kw.get('def') or ''): s.goggles.add(kw['pawn'])
                else: s.worn.add(kw['pawn'])
            return {'success': True}
        if tool == 'jawa/set_draft':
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
                lamp_near = any(abs(c[0] - lx) <= 2 and abs(c[1] - lz) <= 2 for lx, lz in s.lamps)
                sh = 0.0 if own_tree else cell['shade']
                share = 1.0 if (lamp_near or not (s.on('shadeTakesLightEnabled') and s.on('shadeGridEnabled'))) else (1.0 - 0.6 * sh)
                if not s.day() and not lamp_near: share = 0.0     # resting: vanilla's sky glow is 0 at local night
                lines = ['Growth: 30%', 'Growth rate: %.0f%% (temperature growth multiplier 95%%)' % (100.0 * share)]
                if share < 0.999 and cell['cause'] and not own_tree:
                    lines.append('Shaded (%s): gets %.0f%% of the sun\'s light' % (cell['cause'], 100 * share))
                return {'success': True, 'things': [{'inspect': lines}]}
            return {'success': True, 'things': [{'inspect': ['Growth: 30%', 'Growth rate: 100%']}]}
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
 'felled_crown_stays': ("                    s.trees -= pts\n", "                    s.trees -= pts - s.big_trees\n"),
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
        def __init__(self, cause):
            self.cause = cause
            self.planted = False

        def call(self, tool, **kw):
            if tool == "jawa/get_defs":
                assert kw["defs"] == "ThingDef/Plant_TreePine", kw
                return {"success": True, "defs": [
                    {"defName": "Plant_TreePine", "found": True, "label": "pine tree"}
                ]}
            if tool == "jawa/set_plants":
                self.planted = not kw["ops"].startswith("CLEAR:")
                return {"success": True, "planted": int(self.planted)}
            if tool == "jawa/safe_advance":
                return {"executed": kw["ticks"]}
            if tool == "jawa/shadegrid_read":
                cells = []
                for coord in filter(None, kw["cells"].split(";")):
                    x, z = map(int, coord.split(","))
                    shaded = self.planted and (x, z) == (60, 60)
                    cells.append({"x": x, "z": z, "shade": int(shaded), "canopy": int(shaded),
                                  "cause": self.cause if shaded else None})
                return {"present": True, "shadeGrid": {"isDirectional": False, "shadowDirX": 0}, "cells": cells}
            raise AssertionError(tool)

    for cause, expected in (("pine tree canopy", 0), ("oak canopy", 1)):
        output = io.StringIO()
        with patch("northstar_driver.session.FastSession", return_value=contextlib.nullcontext(Grove(cause))), patch.object(
            sys, "argv", ["live_tree_crowns.py", "--cell", "60,60"]
        ), contextlib.redirect_stdout(output):
            rc = C.main()
        assert rc == expected, output.getvalue()


class Forge:
    """A Forge whose air heat follows its setting only at the sync tick (RM_MapComponent_AirHeat: TicksGame % 2500 ==
    41) and whose outdoor air follows 120 ticks later, on a clock that stops `over` ticks past each advance's aim (the
    quiet range's scene.py run stops on "tick >= start + n")."""
    def __init__(self, over):
        self.over, self.t, self.on, self.cond, self.since = over, 2500 * 40 + 7, True, True, -10 ** 6

    def call(self, tool, **kw):
        if tool == "jawa/mod_settings_fields":
            if kw.get("setField"): self.on = kw["setValue"] == "true"; return {"success": True}
            return {"success": True, "values": {"airHeatEnabled": "True", "airHeatC": "15"}}
        if tool == "jawa/static_call": return {"success": True, "result": "1.0"}
        if tool == "jawa/read_paths": return {"values": [{"state": "ok", "v": self.t}]}
        if tool == "jawa/map_info": return {"mapId": 7}
        if tool == "jawa/safe_advance":
            n = kw["ticks"] + self.over
            for _ in range(n):
                self.t += 1
                if self.t % 2500 == 41 and self.cond != self.on: self.cond, self.since = self.on, self.t
            return {"success": True, "executed": n, "state": "done"}
        if tool == "jawa/cell_temperature":
            heat = self.cond if self.t - self.since >= 120 else (not self.cond)
            return {"outdoorTemp": 30.0 + (15.0 if heat else 0.0)}
        if tool == "jawa/shadegrid_read": return {"cells": [{"x": 5, "z": 5, "exposure": 1.0}]}
        raise AssertionError(tool)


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
    for over in (0, 5):
        row = A.air_heat_row(Forge(over), (5, 5))
        assert row["verdict"] == "PASS", "a clock that stops %d tick(s) late: %s" % (over, row)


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


# A component that a realistic toy world shows wrong and that waits on a named item: printed, never counted green.
KNOWN_OPEN = {}


def main():
    bad = []
    for check in (silent_chain_is_reported, advance_keeps_map, advance_goes_on_after_a_part, shared_wrong_sun_offset_fails, wrong_canopy_species_fails,
                  air_heat_waits_from_the_tick_it_reads, a_resting_open_crop_is_no_comparison):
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
