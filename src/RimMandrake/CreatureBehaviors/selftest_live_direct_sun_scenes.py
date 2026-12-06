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
from suite import TestContext  # noqa: E402

BREAK = ""
pk = json.load(open(os.path.join(R, "design", "concepts", "DirectSun", "version", "small_list.json")))["packages"]
csvp = os.path.join(tempfile.mkdtemp(prefix="ds_tiles_"), "tiles.csv")
with open(csvp, "w") as f:
    f.write("index,latitude,longitude,biome\n")
    for i in range(180):
        f.write("%d,%f,%f,Desert\n" % (i, 0.0, i - 90))


def rects(ops):
    for op in (ops or '').split(';'):
        if ':' in op:
            d, r = op.split(':', 1); v = [int(x) for x in r.split(',')]
            if len(v) == 2: v += [1, 1]
            yield d, v
class Fake:
    def __init__(s):
        s.set = {}; s.pos = {}; s.n = 0; s.tile = None; s.roof = set(); s.tents = set(); s.walls = set(); s.trees = set()
        s.sand = set(); s.worn = set(); s.drafted = set(); s.things = {}
    def on(s, f, d=True): v = s.set.get(f); return d if v is None else v.lower() == 'true'
    def cell(s, c):
        x, z = c; sh, cause, can, ex = 0.0, None, 0.0, 1.0
        grid = s.on('shadeGridEnabled')
        if not grid: return dict(x=x, z=z, shade=0, cause=None, canopy=0, exposure=1.0)
        if c in s.roof: sh, cause = 1.0, 'roof'
        elif any(abs(x - a) <= 1 and abs(z - b) <= 1 for a, b in s.tents): sh, cause = 0.85, 'shade tent'
        elif s.on('directionalShadeEnabled') and any((x - 1, z) == w for w in s.walls): sh, cause = 1.0, 'lee'
        elif not s.on('directionalShadeEnabled') and any(abs(x - a) <= 2 and abs(z - b) <= 2 for a, b in s.walls): sh, cause = 1.0, 'lee'
        if s.on('treeCanopyShadeEnabled') and any(abs(x - a - 1) <= 1 and abs(z - b) <= 1 for a, b in s.trees): can = 1.0; sh = max(sh, 1.0); cause = cause or 'tree canopy'
        if s.on('mountainShadeEnabled') and x == 100: sh, cause = 1.0, 'mountain shade'
        ex = 1.0 - sh
        if c in s.sand and s.on('sandGlareEnabled'): ex = max(ex, 0.3)
        return dict(x=x, z=z, shade=sh, cause=cause, canopy=can, exposure=ex)
    def call(s, tool, **kw):
        if tool == BREAK: return {'success': True}
        if tool == 'jawa/running_mods': return {'success': True, 'packageIds': pk}
        if tool == 'jawa/static_call':
            if kw['method'].startswith('get_'): return {'success': True, 'result': 'True'}
            if kw['method'] == 'SunOffsetFor':
                pid = kw['args'].split('|')[0]
                if not (s.on('sunHeatEnabled') and s.on('shadeGridEnabled')): return {'success': True, 'result': '0'}
                ex = s.cell(s.pos[pid])['exposure']
                if pid in s.worn and s.on('parasolShadeEnabled'): ex *= 0.1
                return {'success': True, 'result': str(20.0 * ex)}
            return {'success': True, 'result': '1.0'}
        if tool == 'jawa/read_paths':
            reads = json.loads(kw.get('reads') or '[]')
            return {'success': True, 'values': [{'state': 'ok', 'v': (0 if 'stellar' in r['path'] else 18 * 3600000 + 5)} for r in reads]}
        if tool == 'jawa/world_tile_export': return {'success': True, 'path': csvp}
        if tool == 'jawa/world_tile_map_generate': s.tile = kw['tile']; return {'success': True, 'mapId': 7}
        if tool == 'jawa/map_info': return {'success': True, 'tile': s.tile, 'sizeX': 120, 'sizeZ': 120, 'mapId': 7}
        if tool == 'jawa/shadegrid_read':
            cells = [tuple(int(v) for v in c.split(',')) for c in (kw.get('cells') or '').split(';') if c]
            e = 90 - abs((s.tile or 0) - 90)
            return {'success': True, 'present': True, 'sunHeatActive': True,
                    'shadeGrid': {'sunElevationDegrees': e, 'isDirectional': True, 'shadowDirX': 1.0, 'shadowDirZ': 0.0},
                    'cells': [s.cell(c) for c in cells]}
        if tool == 'jawa/weather_get': return {'success': True, 'weather': {'current': 'Clear'}, 'conditions': []}
        if tool == 'jawa/safe_advance': return {'success': True, 'executed': kw.get('ticks', 0), 'state': 'done'}
        if tool == 'jawa/build_batch':
            for d, (x, z, w, h) in rects(kw['ops']):
                (s.tents if d == 'RM_ShadeTent' else s.walls).add((x, z))
            return {'success': True}
        if tool == 'jawa/set_roof_batch':
            for d, (x, z, w, h) in rects(kw['ops']): s.roof.update((x + i, z + j) for i in range(w) for j in range(h))
            return {'success': True}
        if tool == 'jawa/set_terrain_batch':
            for d, (x, z, w, h) in rects(kw['ops']):
                if d == 'Sand': s.sand.add((x, z))
            return {'success': True}
        if tool == 'jawa/set_plants':
            for d, (x, z, w, h) in rects(kw['ops']):
                if d.startswith('Plant_Tree'): s.trees.add((x, z))
                elif d == 'Plant_Rice': s.n += 1; s.things['C%d' % s.n] = (x, z)
            return {'success': True, 'planted': 1}
        if tool == 'jawa/spawn_pawn':
            out = []
            for i in range(kw.get('count', 1)):
                s.n += 1; pid = 'P%d' % s.n; s.pos[pid] = (kw['x'], kw['z']); out.append({'id': pid})
            return {'success': True, 'pawns': out}
        if tool == 'jawa/pawn_gear':
            if kw.get('action') == 'wear': s.worn.add(kw['pawn'])
            return {'success': True}
        if tool == 'jawa/set_draft':
            (s.drafted.add if kw['drafted'] else s.drafted.discard)(kw['pawnId']); return {'success': True}
        if tool == 'jawa/pawn_census':
            ids = (kw.get('ids') or '').split(',')
            hot = 90 - abs((s.tile or 0) - 90) > 30
            return {'success': True, 'pawns': [{'id': i, 'x': s.pos.get(i, (0, 0))[0], 'z': s.pos.get(i, (0, 0))[1],
                     'job': 'RM_ShadeDash' if hot and s.on('shadeHopEnabled') else 'Wander'} for i in ids if i]}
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
        if tool == 'jawa/mod_settings_fields':
            return {'success': True, 'values': {f: s.set.get(f, 'False' if f in ('decoyShadeEnabled', 'smokeHazeEffectsEnabled') else 'True') for f in kw['fields'].split(',')}}
        if tool == 'rimbridge/list_logs': return {'success': True, 'logs': [{'Sequence': 1}]}
        if tool == 'jawa/list_things':
            if kw.get('defName') == 'Plant_Rice': return {'success': True, 'things': [{'id': k, 'x': v[0], 'z': v[1]} for k, v in s.things.items()]}
            if kw.get('rect'): return {'success': True, 'things': []}
            return {'success': True, 'things': [{'id': 'T', 'def': 'Plant_TreeOak', 'x': x, 'z': z} for x, z in sorted(s.trees)] or
                    [{'id': 'T%d' % i, 'def': 'Plant_TreeOak', 'x': 10 + 3 * (i % 5), 'z': 10 + 3 * (i // 5)} for i in range(25)]}
        if tool == 'jawa/inspect_string':
            c = s.things.get(kw.get('thingIds')); lit = s.cell(c)['exposure'] if c else 1
            rate = 100 * (lit if s.on('shadeTakesLightEnabled') and s.on('shadeGridEnabled') else 1)
            return {'success': True, 'things': [{'inspect': ['Growth: 30%', 'Growth rate: %d%%' % rate]}]}
        if tool == 'jawa/architect_designator_visible': return {'success': True, 'rows': [{'drawn': s.on('decoyShadeEnabled', False)}]}
        if tool == 'jawa/get_roof_batch':
            z0 = int(kw['rects'].split(',')[1]);
            return {'success': True, 'ops': ';'.join('RoofRockThick:95,%d,4,1' % z for z in range(z0, z0 + 40) if 30 <= z <= 90)}
        return {'success': True}
    def stepwalk(s):
        for pid, path in list(getattr(s, 'walk', {}).items()):
            i = path.index(s.pos[pid]) if s.pos[pid] in path else 0
            if i + 1 < len(path): s.pos[pid] = path[i + 1]
F = Fake
orig = F.call
def call(s, tool, **kw):
    if tool == 'jawa/safe_advance': s.stepwalk()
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
        out += [(n, c.name, c.verdict, str(c.detail)[:170]) for c in t.components]
    return out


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
 'roof_leaks': ("if c in s.roof: sh, cause = 1.0, 'roof'", "if c in s.roof: sh, cause = 0.0, None"),
 'parasol_ignored': ("if pid in s.worn and s.on('parasolShadeEnabled'): ex *= 0.1", "pass"),
 'parasol_row_dead': ("if pid in s.worn and s.on('parasolShadeEnabled'): ex *= 0.1", "if pid in s.worn: ex *= 0.1"),
 'decoy_visible': ("'rows': [{'drawn': s.on('decoyShadeEnabled', False)}]", "'rows': [{'drawn': True}]"),
 'mountain_row_dead': ("if s.on('mountainShadeEnabled') and x == 100", "if x == 100"),
 'mountain_takes_lee': ("elif s.on('directionalShadeEnabled') and any((x - 1, z) == w for w in s.walls)", "elif s.on('mountainShadeEnabled') and s.on('directionalShadeEnabled') and any((x - 1, z) == w for w in s.walls)"),
 'light_row_dead': ("if s.on('shadeTakesLightEnabled') and s.on('shadeGridEnabled')", "if s.on('shadeGridEnabled')"),
 'canopy_row_dead': ("if s.on('treeCanopyShadeEnabled') and any(", "if any("),
 'dash_row_dead': ("if hot and s.on('shadeHopEnabled')", "if hot"),
 'dash_gentle': ("hot = 90 - abs((s.tile or 0) - 90) > 30", "hot = True"),
 'drafted_detours': ("if not kw.get('draft') and s.on('sunPathingEnabled') and z1 == z0", "if s.on('sunPathingEnabled') and z1 == z0"),
 'no_detour': ("if not kw.get('draft') and s.on('sunPathingEnabled') and z1 == z0", "if False"),
}


def main():
    bad = []
    base = run(Fake)
    cover = "scene_cover_at_two_heights"
    required = {"start_small_list_and_fixed_sun", "cover_high_sun", "foil_parasol_row_off", "cover_low_sun"}
    missing = required - {c for n, c, _, _ in base if n == cover}
    if missing:
        bad.append("toy world: %s skipped %s" % (cover, ", ".join(sorted(missing))))
    for n, c, v, d in base:
        if v != "PASS":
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
