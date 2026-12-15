#!/usr/bin/env python3
"""Offline check of live_sluice_panel_seal.py against a fake bridge (RIMMANDRAKE_SEAL_SLUICE_AT_ITS_PANEL_NOT_ITS_SQUARE).

The scene's contract forbids water lost or made beyond rounding over the five squares in (a) and (c). The fake is a five-square
1-wide trench whose shut sluice's panel seals the gate square's north edge (a gate in a north-south trench faces North,
RM_FlowDoorFacingMath.FacesNorth), so the gate square joins the south side; each wait levels every joined run. Plants:
  - 'healthy': water kept: every row PASS, exit 0;
  - 'oldseal': the old build, the shut sluice seals its whole square (the gate reads 0.0): exit 1;
  - 'make': the gate square stands at its side's level without taking water from it (water made): exit 1;
  - 'leak': the gate square loses 0.2 m to nowhere each wait (water lost): exit 1;
  - 'liftleak': lifted, the five squares level but 0.1 m of water is lost: exit 1;
  - 'noread': the rect read answers nothing: exit 2 (UNMEASURED, never PASS).
  - 'nolift': the healthy fake run with the scene's own --plant nolift (the gate never lifts): row (c) FAILs, exit 1.
    python3 selftest_live_sluice_panel_seal.py
"""
import json
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


class Bridge:
    def __init__(self, plant):
        self.plant, self.ox, self.oz = plant, None, None
        self.d, self.w, self.lifted = {}, {}, False

    def cells(self):
        return [(self.ox, self.oz + i) for i in range(5)]

    def settle(self):
        cs = self.cells()
        if self.plant == 'oldseal' and not self.lifted:
            groups = [cs[:2], cs[3:]]
        elif self.lifted:
            groups = [cs]
        else:
            groups = [cs[:3], cs[3:]]
        for g in groups:
            if self.plant == 'make' and not self.lifted and cs[2] in g:
                side = [c for c in g if c != cs[2]]
                lv = sum(self.w.get(c, 0.0) for c in side) / len(side)
                for c in side:
                    self.w[c] = lv
                self.w[cs[2]] = lv
                continue
            lv = sum(self.w.get(c, 0.0) for c in g) / len(g)
            if self.plant == 'leak' and not self.lifted and cs[2] in g:
                lv = max(0.0, lv - 0.2 / len(g))         # the gate square drains 0.2 m to nowhere; its run levels after
            if self.plant == 'liftleak' and self.lifted:
                lv = max(0.0, lv - 0.1 / len(g))
            for c in g:
                self.w[c] = lv

    def call(self, tool, **kw):
        if tool == 'jawa/flowworks_excavation_drive':
            c = (kw['x'], kw['z'])
            if self.ox is None:
                self.ox, self.oz = c
            self.d[c] = self.d.get(c, 0) + kw['deepenLevels']
            return {'success': True}
        if tool == 'jawa/flowworks_excavation_rect':
            if self.plant == 'noread':
                return {'success': False}
            return {'success': True, 'rows': [{'x': kw['x'], 'z': z, 'd': self.d.get((kw['x'], z), 0),
                                               'waterM': round(self.w.get((kw['x'], z), 0.0), 6)}
                                              for z in range(kw['z'], kw['z'] + kw['h'])]}
        if tool == 'rimworld/step_game_ticks':
            self.settle()
            return {'success': True}
        if tool == 'jawa/static_call':
            m, a = kw['method'], kw.get('args', '')
            if m == 'ProofFillRect':
                x, z, _w, _h, metres = a.split(',')
                if self.plant == 'refused_fill' and (int(x), int(z)) == self.cells()[0]:
                    return {'success': False}
                self.w[(int(x), int(z))] = float(metres)
                return {'success': True, 'result': 'FILLED'}
            if m == 'ProofSetGate':
                self.lifted = a.endswith('|true')
                return {'success': True, 'result': 'DOOR RM_Sluice lifted=%s open=%s' % (self.lifted, self.lifted)}
            return {'success': True, 'result': 'OK'}
        return {'success': True}


def run(plant):
    import live_sluice_panel_seal as S
    b = Bridge('healthy' if plant == 'nolift' else plant)
    sys.modules['proof_hose'] = types.SimpleNamespace(PB=lambda: b)
    sys.modules['validation_core'] = types.SimpleNamespace(_wait_playing=lambda B, leave_s=0: (True,),
                                                           open_sky_site=lambda B, rect: None)
    fd, out = tempfile.mkstemp(suffix='.json')
    os.close(fd)
    try:
        rc = S.main([out] + (['--plant', 'nolift'] if plant == 'nolift' else []))
        with open(out, encoding='utf-8') as f:
            rows = {r['id']: r for r in json.load(f)['rows']}
    finally:
        os.remove(out)
    return rc, rows


def main():
    bad, n = [], 0
    A, B, C = ('SLUICE_gate_square_holds_its_body_level', 'SLUICE_gate_square_drains_with_its_side',
               'SLUICE_lifted_levels_all_five')
    # each plant: the exit it must give and the row that must read FAIL (None: no row may PASS)
    for plant, want, red in (('healthy', 0, None), ('oldseal', 1, A), ('make', 1, A), ('leak', 1, A), ('liftleak', 1, C),
                             ('nolift', 1, C), ('noread', 2, None), ('refused_fill', 2, None)):
        rc, rows = run(plant)
        n += 1
        statuses = {k: v['status'] for k, v in rows.items()}
        print('%-9s exit %s (want %s, red row %s) %s' % (plant, rc, want, red, statuses))
        if rc != want:
            bad.append('%s exit %s' % (plant, rc))
        if want == 0 and sorted(statuses) != sorted((A, B, C)) or want == 0 and any(v != 'PASS' for v in statuses.values()):
            bad.append(plant + ' not every row PASS')
        if red and statuses.get(red) != 'FAIL':
            bad.append('%s: %s read %s' % (plant, red, statuses.get(red)))
        if want == 2 and statuses != {'SLUICE_site': 'UNMEASURED'}:
            bad.append(plant + ' missing UNMEASURED site row')
    print('selftest_live_sluice_panel_seal: %d plants read, %d wrong%s' % (n, len(bad), (': ' + ', '.join(bad)) if bad else ''))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
