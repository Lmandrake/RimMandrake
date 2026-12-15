#!/usr/bin/env python3
"""Acceptance test of RIMMANDRAKE_REBUILD_FLOWWORKS_LIVE_PROOFS_TO_READ_THE_MAP (FlowWorks 0.2.0).

The five stage-6 scenes sc_pit_depth_look, sc_fountain_liquids, sc_works_rebuild_turn, sc_steel_span_pawn and sc_every_switch_off
each decide a locked bar. Their proofs once read constants (the math classes, the defs, their own flips), so no staged state could
turn them red. Now each scene stages the MAP and decides from what the probes read off it. This test runs every scene against a fake
map (`World`): the map answers each probe from the state the scene staged, so

  * the good map reads PASS on every row;
  * each planted known-bad staged state (scene_plants) reads FAIL on the row of its bar;
  * each fault in the world itself (the mod drawing it wrong) reads FAIL on its row;
  * a probe that reads nothing reads UNMEASURED, never PASS;

and the C# of the five probes is held to the rule that they read the map: no call of the mod's math with literal arguments, and the
map reads each one is built on. The fake copies the probes' arithmetic from the C#; the live rows (maturation.py live-row) check the copy.

    python3 selftest_live_proofs_read_the_map.py [concept_scenes.py to test]
"""
import importlib.util
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
for p in (HERE, ROOT / 'src/RimMandrake/Utils', ROOT / 'src/RimMandrake/Utils/modcheck'):
    sys.path.insert(0, str(p))
import scene_plants as SP

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / 'concept_scenes.py'
spec = importlib.util.spec_from_file_location('concept_scenes_under_test', SRC)
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

MACH = 'RimMandrake.FlowWorks.Machinery.RM_MachinerySettings'
SHEET = 'RimMandrake.FlowWorks.Sheet.RM_SheetSettings'
SWITCHES = {MACH: ['fountainEnabled', 'fountainMotionEnabled', 'tankGaugeEnabled'], SHEET: ['rainCollectionEnabled'],
            'RimMandrake.FlowWorks.Sprinklers.RM_SprinklerSettings': ['sprinklersEnabled', 'vfeSprinklerAdapterEnabled']}
FREEZE = {'Water': 0.0, 'Chemfuel': -40.0, 'Slime': -5.0, 'Tar': -15.0}
WORK_BASES = ('RM_PumpingStation', 'RM_DetoxWorks', 'RM_DesalPlant', 'RM_TarRefinery')
WORK_GRADES = ('Wrecked', 'Kludged', 'Repaired')


def _load_work_def_sizes(folder=HERE.parent / 'Defs/Machinery'):
    """{defName: (w, h)} for the four liquid works from Defs/Machinery/*.xml, inheriting <size> via Name/ParentName."""
    by_name, defs = {}, []
    for f in sorted(Path(folder).glob('*.xml')):
        for el in ET.parse(f).getroot().iter('ThingDef'):
            sz = el.findtext('size')
            rec = {'parent': el.get('ParentName'), 'size': sz.strip() if sz else None, 'defName': el.findtext('defName')}
            if el.get('Name'):
                by_name[el.get('Name')] = rec
            if rec['defName']:
                defs.append(rec)
    out = {}
    for rec in defs:
        r, visited = rec, set()
        while r and not r['size']:
            parent = r['parent']
            if not parent or parent in visited:
                r = None
                break
            visited.add(parent)
            r = by_name.get(parent)
        if r and r['size']:
            nums = re.findall(r'\d+', r['size'])
            if len(nums) >= 2:
                out[rec['defName']] = (int(nums[0]), int(nums[1]))
    missing = [f'{b}_{g}' for b in WORK_BASES for g in WORK_GRADES if f'{b}_{g}' not in out]
    assert not missing, 'missing work ThingDef sizes under %s: %s' % (folder, missing)
    return out


WORK_DEF_SIZES = _load_work_def_sizes()


def wall(drop):             # RM_PitLookMath.WallHeightForDrop / SideWidthForDrop / FloorShadeForDepth, copied
    return 0.0 if drop <= 0 else min(0.72, 0.72 * (1 - math.exp(-0.21 * drop)))


def side(drop):
    return 0.0 if drop <= 0 else min(0.34, 0.34 * (1 - math.exp(-0.21 * drop)))


def shade(d):
    return 0.0 if d <= 0 else min(0.85, 0.85 * (1 - math.exp(-0.14 * d)))


def port(minx, minz, w, h, px, pz, s):          # RM_PumpPortMath.PortCell, copied
    dx = {1: 1, 3: -1}.get(s, 0)
    dz = {0: 1, 2: -1}.get(s, 0)
    x, z = px + dx, pz + dz
    while minx <= x < minx + w and minz <= z < minz + h:
        x, z = x + dx, z + dz
    return x, z


def kind_of(liquid):
    for key, kind in (('fuel', 'ChemfuelFineSpray'), ('tar', 'TarOozeSputter'), ('slime', 'MucusClumpSplatter')):
        if key in liquid.lower():
            return kind
    return 'WaterArc'


def freeze_of(liquid):
    return FREEZE[{'ChemfuelFineSpray': 'Chemfuel', 'TarOozeSputter': 'Tar', 'MucusClumpSplatter': 'Slime', 'WaterArc': 'Water'}[kind_of(liquid)]]


class World:
    """A map the scenes stage through the bridge and the five probes read. `fault` is a way the mod itself draws or behaves wrong."""

    def __init__(self, fault=None, blind=False):
        self.fault, self.blind = fault, blind
        self.depth, self.water, self.things, self.pawns, self.tanks, self.fountains = {}, {}, [], [], {}, {}
        self.settings = {(t, f): True for t, fs in SWITCHES.items() for f in fs}
        self.defaults = dict(self.settings)
        self.tick, self.temp, self.cold, self.look, self.seq = 0, 20.0, False, 'Scrapper', 100
        self.errors = []

    # ---- the bridge
    def ticks(self, n):
        before, self.tick = self.tick, self.tick + n
        self.temp = max(-3.0, self.temp - 0.005 * n) if self.cold else min(20.0, self.temp + 0.01 * n)
        for _ in range(before // 250, self.tick // 250):
            for f in self.fountains.values():
                self.rare(f)
        return {'success': True}

    def probe_of(self, typ, cmd, wait=20.0, poll=0.3):
        return {'success': True, 'powered': True}

    def call(self, tool, **kw):
        if tool == 'rimbridge/list_logs':
            logs = [{'Sequence': self.seq, 'Level': 'Info', 'Message': 'ok'}]
            if self.fault == 'ERROR_LINE' and kw.get('afterSequence') is not None:
                logs.append({'Sequence': self.seq + 1, 'Level': 'Error', 'Message': 'Exception in the mod'})
            return {'success': True, 'logs': [e for e in logs if e['Sequence'] > (kw.get('afterSequence') or -1)]}
        if tool == 'jawa/flowworks_excavation_drive':
            c = (kw['x'], kw['z'])
            self.depth[c] = self.depth.get(c, 0) + int(kw.get('deepenLevels') or 0)
            if (kw.get('setBodyWaterM') or -1) >= 0:
                self.water[c] = kw['setBodyWaterM'] * 2.0
            return {'success': True}
        if tool == 'jawa/build_batch':
            for op in kw['ops'].split(';'):
                name, _, rest = op.partition(':')
                nums = [int(v) for v in rest.split(',')]
                self.build(name, nums[0], nums[1], nums[2] if len(nums) > 2 else 0, bool(kw.get('wipeExisting')))
            return {'success': True}
        if tool == 'jawa/spawn_pawn':
            self.pawns.append({'x': kw['x'], 'z': kw['z']})
            return {'success': True, 'pawns': [{'id': 'Pawn_%d' % len(self.pawns)}]}
        if tool == 'jawa/list_pawns':
            return {'success': True, 'pawns': []}
        if tool == 'jawa/list_things':
            return {'success': True, 'things': [{'id': 'Battery_1'}]}
        if tool == 'jawa/battery_set':
            return {'success': True, 'storedEnergyPctAfter': 1.0}
        if tool == 'jawa/game_condition':
            self.cold = kw.get('action') == 'start'
            return {'success': True}
        if tool == 'jawa/mod_settings_field':
            key = (kw['typeName'], kw['field'])
            if kw['action'] == 'get':
                return {'success': True, 'value': self.settings.get(key, False)}
            if self.fault == 'NOT_RESTORED' and key[1] == 'tankGaugeEnabled' and str(kw['value']) == 'True':
                return {'success': True}                       # the mod ignores this one switch being put back
            self.settings[key] = str(kw['value']).lower() == 'true'
            return {'success': True}
        if tool == 'jawa/static_call':
            if not kw.get('args'):                         # the bridge reads '' as a call with no argument: a one-string proof is not found
                return {'success': False, 'message': 'No public static %s with 0 params.' % kw['method']}
            return {'success': True, 'result': self.static(kw['method'], kw.get('args') or '')}
        return {'success': True}

    # ---- the staged map
    def build(self, name, x, z, rot, wipe):
        head, sep, tail = name.rpartition('_')
        base = head if sep and tail in WORK_GRADES and head in WORK_BASES else None
        w, h = WORK_DEF_SIZES[name] if base else (1, 1)
        if self.fault == 'WRONG_SIZE' and base == 'RM_TarRefinery':
            w, h = 3, 3
        if rot % 2:
            w, h = h, w
        minx, minz = x - (w - 1) // 2, z - (h - 1) // 2
        if wipe:
            self.things = [t for t in self.things if not (t['minx'] < minx + w and minx < t['minx'] + t['w'] and t['minz'] < minz + h and minz < t['minz'] + t['h'])]
        self.things.append({'name': name, 'base': base, 'x': x, 'z': z, 'rot': rot, 'minx': minx, 'minz': minz, 'w': w, 'h': h})
        if name.startswith('RM_Fountain_'):
            self.fountains[(x, z)] = {'choose': None, 'basin': None, 'active': None, 'supply': 0.0}

    def rare(self, f):                                       # Building_RM_Fountain.TickRare, in the parts the proofs read
        fx = next(k for k, v in self.fountains.items() if v is f)
        tank = self.tanks.get((fx[0] - 5, fx[1]))
        enabled = self.settings[(MACH, 'fountainEnabled')] or self.fault == 'SWITCH_NO_EFFECT'
        if not enabled or not tank or tank[1] <= 0:
            f['supply'] = 0.0
            return
        stock = tank[0]
        liq = stock if f['choose'] == stock or (f['choose'] is None and 'fuel' not in stock.lower()) else None
        if liq is None:
            f['supply'] = 0.0
            return
        if f['basin'] and f['basin'] != liq and (self.temp <= freeze_of(f['basin']) or self.temp <= freeze_of(liq)):
            f['supply'] = 0.0
            return
        f['active'], f['supply'] = liq, 1.0
        if self.temp > freeze_of(liq) or self.fault == 'NO_FREEZE':
            tank[1] -= 1000
            f['basin'] = liq

    # ---- the probes
    def static(self, method, arg):
        if method == 'ProofTank':
            cell, _mode, liquid, units = arg.split(';')
            x, z = (int(v) for v in cell.split(','))
            self.tanks[(x, z)] = [liquid, int(units)]
            return 'TANK mode=Store effective=Store liquid=%s units=%s' % (liquid, units)
        if self.blind and method != 'ProofBuild':
            return 'REFUSED: no map'
        return getattr(self, 'p_' + method, lambda a: 'REFUSED: no such proof')(arg)

    def p_ProofPitDepthLook(self, arg):
        def lvl(c, d):
            return self.depth.get(c, 0)
        out = []
        for part in arg.split(';'):
            x, z = (int(v) for v in part.split(','))
            d = lvl((x, z), 0)
            n, s, w, e = (lvl((x + dx, z + dz), d) for dx, dz in ((0, 1), (0, -1), (-1, 0), (1, 0)))
            lv = self.water.get((x, z), 0.0)
            eff = max(0.0, d - lv)
            if self.fault == 'UNEVEN_NEST' and n > 0:
                wl = wall(eff)                                 # an absolute-depth wall inside a nested cut
            else:
                wl = wall(eff - n) if n < eff else 0.0
            edge = 0.035 if d > s else 0.0
            if self.fault == 'UNEVEN_EDGE' and (x, z) == (self.pit_probe_cell('p2S')):
                edge = 0.07
            floor = (1 - (side(eff - w) if w < eff else 0) - (side(eff - e) if e < eff else 0)) * (1 - (wall(eff - n) if n < eff else 0))
            out.append('PITCELL x=%d z=%d d=%d n=%d s=%d w=%d e=%d lv=%.3f wall=%.4f left=%.4f right=%.4f edge=%.4f shade=%.4f floor=%.4f'
                       % (x, z, d, n, s, w, e, lv, wl, 0, 0, edge, shade(d), floor))
        for p in self.pawns:
            near = max([self.depth.get((p['x'] + dx, p['z'] + dz), 0) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if dx or dz] or [0])
            out.append('PITPAWN x=%d z=%d own=%d beside=%d' % (p['x'], p['z'], self.depth.get((p['x'], p['z']), 0), near))
        return 'PITLOOK cells=%d pawns=%d|%s' % (len(arg.split(';')), len(self.pawns), '|'.join(out))

    def pit_probe_cell(self, key):
        ox, oz = C.O[0] + 4, C.O[1] + 4
        return (ox + 7, oz + 2)

    def p_ProofFountainLiquids(self, arg):
        parts = arg.split(';')
        f = self.fountains.get(tuple(int(v) for v in parts[0].split(',')))
        if f is None:
            return 'REFUSED: no fountain at cell'
        for q in parts[1:]:
            if q.startswith('choose='):
                f['choose'] = q[7:]
        liq = f['active']
        kind = 'WaterArc' if self.fault == 'SAME_MOTION' or liq is None else kind_of(liq)
        frz = freeze_of(liq) if liq else 0.0
        if not self.settings[(MACH, 'fountainEnabled')] or f['supply'] <= 0:
            mode = 'Dry'
        elif self.temp <= frz and self.fault != 'NO_FREEZE':
            mode = 'FrozenIce'
        elif self.settings[(MACH, 'fountainMotionEnabled')] or self.fault == 'NO_PAINTED':
            mode = 'AnimatedMotion'
        else:
            mode = 'PaintedFallback'
        return 'FOUNTAINLIQUIDS liquid=%s kind=%s mode=%s supply=%s ambient=%.1f freezeC=%.1f ribbon=1 head=1' % (
            liq or '-', kind, mode, '%g' % f['supply'], self.temp, frz)

    def p_ProofWorksFootprint(self, arg):
        out = []
        for t in self.things:
            if not t['base']:
                continue
            ports = []
            for s in range(4):
                px, pz = port(t['minx'], t['minz'], t['w'], t['h'], t['x'], t['z'], s)
                if self.fault == 'BAD_PORT' and s == 1 and t['base'] == 'RM_DesalPlant':
                    px += 1                                    # a port square drawn one square off its side
                back = next((q for q in range(4) if port(t['minx'], t['minz'], t['w'], t['h'], t['x'], t['z'], q) == (px, pz)), -1)
                ports.append('%d,%d,%d' % (px, pz, back))
            grade = t['name'].rsplit('_', 1)[1]
            label = ('Repaired ' if self.fault == 'LABEL_REPAIRED' else 'Refurbished ') + t['base'] if grade == 'Repaired' else grade + ' ' + t['base']
            out.append('WORKT base=%s grade=%s x=%d z=%d rot=%d minX=%d minZ=%d w=%d h=%d specW=%d specH=%d rotatable=%d ports=%s label=%s desc=A work.'
                       % (t['base'], grade, t['x'], t['z'], t['rot'], t['minx'], t['minz'], t['w'], t['h'], 3, 3, 1, ';'.join(ports), label))
        return 'WORKS things=%d|%s' % (len(out), '|'.join(out))

    def p_ProofBuild(self, arg):                           # the mod's own drag: a record, anchors at the ends, decks between
        (x1, z1), (x2, z2) = (tuple(int(v) for v in q.split(',')) for q in arg.split(';')[:2])
        for x in range(x1, x2 + 1):
            self.build('RM_SuspensionAnchor_Steel' if x in (x1, x2) else 'RM_SuspensionDeck_Steel', x, z1, 0, False)
        self.bridge = True
        return 'BUILD ok=True anchors=2 decks=%d blueprints=0 records=1 reason=-' % (x2 - x1 - 1)

    def p_ProofBridgeLook(self, arg):
        if not getattr(self, 'bridge', False):
            return 'REFUSED: no bridge at ' + arg
        self.look = arg.split(';')[1] if ';' in arg else self.look
        return 'BRIDGELOOK gizmo=True changed=1 record=%s parts=' % self.look

    def p_ProofSteelSpanPawn(self, arg):
        if not getattr(self, 'bridge', False):
            return 'REFUSED: no bridge at ' + arg
        rails = [t for t in self.things if t['name'] == 'RM_SuspensionRailing']
        pawn_alt = 0.5
        near = pawn_alt + 0.35 if rails else float('nan')
        far = (pawn_alt + 0.1 if self.fault == 'ONE_LAYER' else pawn_alt - 0.15) if rails else float('nan')
        base = {'Scrapper': 0.114, 'Industrial': 0.1013, 'Modern': 0.036, 'Futuristic': 0.042}[self.look]
        cut = 1.0 if self.fault == 'FAT_CABLES' else {'Scrapper': 0.6, 'Industrial': 0.6, 'Modern': 1.0, 'Futuristic': 0.5}[self.look]
        on = len(self.pawns)
        return 'STEELSPAN look=%s railings=%d nearAlt=%.4f farAlt=%.4f pawns=%d pawnAlt=%.4f onSteel=%d planted=%d cable=%.4f cableBase=%.4f' % (
            self.look, len(rails), near, far, on, pawn_alt, on, 0 if self.fault == 'FLOAT_PAWN' else on, base * cut, base)

    def p_ProofSwitchList(self, arg):
        segs = []
        for t, fs in SWITCHES.items():
            segs.append('%s: %s' % (t, ','.join('%s=%d' % (f, self.settings[(t, f)]) for f in fs)))
        return 'SWITCHES count=%d|%s' % (sum(len(v) for v in SWITCHES.values()), '|'.join(segs))

    def p_ProofSwitchWork(self, arg):
        t, f = arg.split(';')
        tank = self.tanks[tuple(int(v) for v in t.split(','))]
        fnt = self.fountains[tuple(int(v) for v in f.split(','))]
        vfe = int(self.settings[('RimMandrake.FlowWorks.Sprinklers.RM_SprinklerSettings', 'sprinklersEnabled')]
                  and self.settings[('RimMandrake.FlowWorks.Sprinklers.RM_SprinklerSettings', 'vfeSprinklerAdapterEnabled')])
        return 'SWITCHWORK tankUnits=%d tankLiquid=%s supply=%g mode=x vfeRule=%d' % (tank[1], tank[0], fnt['supply'], vfe)


SCENES = {
    'pit': ('scene_pit_depth_look', 'PDL_'), 'fountain': ('scene_fountain_liquids', 'FLQ_'), 'works': ('scene_works_rebuild_turn', 'WRT_'),
    'steel': ('scene_steel_span_pawn', 'SSP_'), 'switch': ('scene_every_switch_off', 'SWO_')}


# Every scene must emit its proof rows even when its probes are blind.
EXPECTED_ROWS = {
    'pit': ('depth_monotonic', 'nested_equal_walls', 'uniform_edge_line', 'pawns_beside_and_trapped'),
    'fountain': ('distinct_liquid_motion', 'freeze_and_painted_fallback'),
    'works': ('footprints_approved', 'labels_refurbished', 'ports_per_rotation'),
    'steel': ('near_over_far_under', 'pawn_feet_planted', 'cables_by_look'),
    'switch': ('all_off_no_work', 'defaults_restored'),
}


def run(scene, fault=None, plant=None, blind=False):
    SP.PLANTS = frozenset([plant] if plant else [])
    try:
        out = getattr(C, SCENES[scene][0])(World(fault, blind), lambda: None, lambda: None, {'calls': []})
    finally:
        SP.PLANTS = frozenset()
    return {r['id']: r['status'] for r in out['rows']}


# scene, plant or world fault, the row that must read FAIL (the bar's own red)
RED = [
    ('pit', 'plant', 'pit_depth_flat', 'PDL_depth_monotonic'), ('pit', 'fault', 'UNEVEN_NEST', 'PDL_nested_equal_walls'),
    ('pit', 'fault', 'UNEVEN_EDGE', 'PDL_uniform_edge_line'),
    ('fountain', 'plant', 'fountain_one_liquid', 'FLQ_distinct_liquid_motion'), ('fountain', 'fault', 'SAME_MOTION', 'FLQ_distinct_liquid_motion'),
    ('fountain', 'plant', 'fountain_motion_stays_on', 'FLQ_freeze_and_painted_fallback'),
    ('fountain', 'fault', 'NO_PAINTED', 'FLQ_freeze_and_painted_fallback'), ('fountain', 'fault', 'NO_FREEZE', 'FLQ_freeze_and_painted_fallback'),
    ('works', 'plant', 'works_rebuilt_elsewhere', 'WRT_footprints_approved'), ('works', 'fault', 'WRONG_SIZE', 'WRT_footprints_approved'),
    ('works', 'fault', 'LABEL_REPAIRED', 'WRT_labels_refurbished'), ('works', 'fault', 'BAD_PORT', 'WRT_ports_per_rotation'),
    ('steel', 'plant', 'steel_span_no_railing', 'SSP_near_over_far_under'), ('steel', 'fault', 'ONE_LAYER', 'SSP_near_over_far_under'),
    ('steel', 'fault', 'FLOAT_PAWN', 'SSP_pawn_feet_planted'), ('steel', 'fault', 'FAT_CABLES', 'SSP_cables_by_look'),
    ('switch', 'plant', 'switch_left_on', 'SWO_all_off_no_work'), ('switch', 'fault', 'SWITCH_NO_EFFECT', 'SWO_all_off_no_work'),
    ('switch', 'fault', 'NOT_RESTORED', 'SWO_defaults_restored'),
]

# the C# of each probe: the map reads it is built on, and the mod math it must not call with literals
PROBES = [
    ('Source/Superdeep/RM_ExcavationWalls.cs', 'ProofPitDepthLook', ('HollowDepthAt', 'NeighbourLevel', 'mapPawns')),
    ('Source/Machinery/Building_RM_Fountain.cs', 'ProofFountainLiquids', ('GetThingList', 'DrawnMode', 'activeLiquid')),
    ('Source/Machinery/RM_LiquidWorksRuins.cs', 'ProofWorksFootprint', ('listerThings', 'OccupiedRect', 'Rotation')),
    ('Source/Pits/Suspension/RM_SuspensionPatches.cs', 'ProofSteelSpanPawn', ('RecordAt', 'DrawPos', 'EdgeAltitude', 'GetThingList')),
    ('Source/RM_ConversionProof.cs', 'ProofSwitchWork', ('GetFirstThing', 'storedUnits', 'lastSupplyRatio')),
    ('Source/RM_ConversionProof.cs', 'ProofSwitchList', ('GetFields', 'GetValue')),
]


def method_body(text, name):
    m = re.search(r'public static string %s\(string arg\)\s*\{' % name, text)
    assert m, 'probe %s missing' % name
    depth, i = 1, m.end()
    while depth:
        depth += {'{': 1, '}': -1}.get(text[i], 0)
        i += 1
    return text[m.end():i]


def source_guards():
    for rel, name, reads in PROBES:
        body = method_body((HERE.parent / rel).read_text(encoding='utf-8'), name)
        for need in reads:
            assert need in body, '%s no longer reads the map through %s' % (name, need)
        const = re.findall(r'\b(?:RM_\w+Math)\.\w+\(\s*(?:-?[\d.]+f?|"[^"]*")\s*[,)]', body)
        assert not const, '%s calls the mod math on literals, not on the map: %s' % (name, const)
        assert 'SetAllBools' not in body and 'ResetAll' not in body, '%s flips the switches itself and reads its own flips' % name
    scenes = Path(SRC).read_text(encoding='utf-8')
    for _s, (fn, _p) in SCENES.items():
        assert fn in scenes


def main():
    source_guards()
    n = 0
    for key, (fn, prefix) in SCENES.items():
        expected = {prefix + suffix for suffix in EXPECTED_ROWS[key] + ('no_new_error_line',)}
        good = run(key)
        assert good.keys() == expected, (fn, 'good map row IDs', sorted(expected - good.keys()), sorted(good.keys() - expected))
        bad = {k: v for k, v in good.items() if v != 'PASS'}
        assert not bad, 'the good map must read PASS on every row of %s: %s' % (fn, good)
        n += 1
        rows = run(key, fault='ERROR_LINE')
        assert rows[prefix + 'no_new_error_line'] == 'FAIL', (fn, rows)
        blind = run(key, blind=True)
        assert blind.keys() == expected, (fn, 'blind map row IDs', sorted(expected - blind.keys()), sorted(blind.keys() - expected))
        assert all(v == 'UNMEASURED' for k, v in blind.items() if k != prefix + 'no_new_error_line'), (fn, 'a probe that reads nothing is UNMEASURED', blind)
        n += 2
    for key, kind, name, row in RED:
        rows = run(key, fault=name) if kind == 'fault' else run(key, plant=name)
        assert rows[row] == 'FAIL', '%s %s must read FAIL on %s: %s' % (kind, name, row, rows)
        others = {k: v for k, v in rows.items() if k != row and v == 'FAIL'}
        assert not others, '%s %s failed rows it should not have: %s' % (kind, name, others)
        n += 1
    print('selftest_live_proofs_read_the_map: PASS (%d cases: 5 scenes good + error + blind, %d known-bad states, probe source guards)' % (n, len(RED)))


if __name__ == '__main__':
    main()
