#!/usr/bin/env python3
"""Offline: the cane heat arm's geometry, verdict and read order against a fake port; no game, bridge or save.

A fake heat model proves the protocol and the verdict, never RimWorld's heat physics; the live reading decides that.
Run: python3 src/RimMandrake/LeaningScrub/selftest_cane_heat_range.py
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'Utils')]
import cane_heat_range as H  # noqa: E402

ORIGIN = (64, 2)


class FakePort:
    """Three campfires and three haulers. Each refuel completes TRIP ticks after its order; a lit fire adds
    factor[arm] * 21 / 64 C per 60 ticks to its room. plant=True gives wood the cane factor (the planted fault)."""
    TRIP = 240

    def __init__(self, factor=1.25, plant=False, hauler_stays=False):
        self.m = H.rooms(ORIGIN)
        self.tick, self.calls, self.factor, self.plant, self.stays = 0, [], factor, plant, hauler_stays
        self.fuel = {a: 0.0 for a in H.ARMS}
        self.temp = {a: 21.0 for a in H.ARMS}
        self.refuel_at, self.goto_at = {}, {}
        self.fires = {a: 'Campfire%d' % i for i, a in enumerate(H.ARMS)}
        self.haulers = {a: 'Human%d' % i for i, a in enumerate(H.ARMS)}

    def manifest(self):
        return dict(origin=list(ORIGIN), rooms=self.m, fires=dict(self.fires), haulers=dict(self.haulers),
                    stacks={a: 'Stack%d' % i for i, a in enumerate(H.ARMS)})

    def call(self, tool, **args):
        self.calls.append((self.tick, tool, args))
        if tool == 'jawa/mod_settings_field':
            return dict(success=True, value=str(self.factor))
        if tool == 'jawa/thing_refuel':
            arm = next(a for a, f in self.fires.items() if f == args['thingId'])
            return dict(success=True, fuelAfter=self.fuel[arm])
        if tool == 'jawa/stop_job':
            return dict(success=True)
        if tool == 'jawa/ordered_job':
            arm = next(a for a, p in self.haulers.items() if p == args['pawnId'])
            (self.refuel_at if args['jobDef'] == 'Refuel' else self.goto_at)[arm] = self.tick + self.TRIP
            return dict(success=True, accepted=True)
        if tool == 'jawa/list_pawns':
            rows = []
            for a, p in self.haulers.items():
                home = a in self.goto_at and self.tick >= self.goto_at[a] and not self.stays
                cell = self.m[a]['start'] if home or a not in self.refuel_at else self.m[a]['fire']
                rows.append(dict(id=p, x=cell[0], z=cell[1]))
            return dict(success=True, pawns=rows)
        if tool == 'jawa/cell_temperature':
            arm = next(a for a in H.ARMS if self.m[a]['probe'] == [int(v) for v in args['cell'].split(',')])
            return dict(success=True, temperature=self.temp[arm])
        raise AssertionError('unexpected tool ' + tool)

    def advance(self, ticks):
        for _ in range(ticks):
            self.tick += 1
            for a in H.ARMS:
                if a in self.refuel_at and self.tick >= self.refuel_at[a] and self.fuel[a] == 0:
                    self.fuel[a] = 2.0 if a == 'cane' else 1.0
                if self.fuel[a] > 0 and self.tick % 60 == 0:
                    f = self.factor if (a == 'cane' or self.plant) else 1.0
                    self.temp[a] += f * 21 / 64


class CaneHeat(unittest.TestCase):
    def test_rooms_fit_the_colony_corner_and_miss_walk_fixtures(self):
        lane = {(a, b) for a in range(35, 64) for b in (14, 18)}
        taken = lane | {(57, 16), (60, 16), (62, 16), (45, 16)}
        cells = set()
        for arm, r in H.rooms(ORIGIN).items():
            x, z, w, h = r['rect']
            self.assertTrue(64 <= x and x + w <= 96 and 2 <= z and z + h <= 26, (arm, r['rect']))
            ring = set(map(tuple, H.walls(r)))
            self.assertNotIn(tuple(r['door']), ring)
            self.assertEqual(len(ring) + 1, 2 * (w + h) - 4)
            inside = {(a, b) for a in range(x + 1, x + w - 1) for b in range(z + 1, z + h - 1)}
            self.assertEqual(len(inside), 64)
            for key in ('fire', 'probe'):
                self.assertIn(tuple(r[key]), inside)
            for key in ('start', 'stack'):
                self.assertTrue(r[key][1] < z and r[key][0] >= 64, (arm, key))
            footprint = {(a, b) for a in range(x, x + w) for b in range(z - 3, z + h)}
            self.assertFalse(footprint & taken)
            self.assertFalse(footprint & cells, 'heat rooms overlap')
            self.assertTrue(all(b < 26 for _, b in footprint), 'production extension starts at z 26')
            cells |= footprint

    def test_verdict_reads_both_ways(self):
        f = 1.25
        self.assertEqual(H.verdict(dict(cane=2.0, wood=1.6, wood2=1.62), f)[0], 'PASS')
        self.assertEqual(H.verdict(dict(cane=2.0, wood=2.0, wood2=1.98), f)[0], 'FAIL')   # the plant: wood heats like cane
        self.assertEqual(H.verdict(dict(cane=1.75, wood=1.6, wood2=1.6), f)[0], 'UNMEASURED')   # between: a look decides
        self.assertEqual(H.verdict(dict(cane=0.3, wood=0.2, wood2=0.2), f)[0], 'UNMEASURED')   # no heat signal
        self.assertEqual(H.verdict(dict(cane=2.0, wood=1.6, wood2=1.2), f)[0], 'UNMEASURED')   # matched rooms disagree
        self.assertEqual(H.verdict(dict(cane=2.0, wood=1.6, wood2=1.6), 1.0)[0], 'UNMEASURED')  # no premium to read

    def test_read_is_green_on_the_real_factor_and_red_on_the_plant(self):
        for plant, want in ((False, 'PASS'), (True, 'FAIL')):
            port = FakePort(plant=plant)
            out = H.read(port, port.manifest())
            self.assertEqual(out['value'], want, out['evidence'])
            orders = [(t, a) for t, tool, a in port.calls if tool == 'jawa/ordered_job' and a['jobDef'] == 'Refuel']
            self.assertEqual(len({t for t, _ in orders}), 1, 'the three refuels start in one tick')
            self.assertEqual(
                [(a['pawnId'], a['targetAId'], a['targetBId'], a['count']) for _, a in orders],
                [(port.haulers[arm], port.fires[arm], port.manifest()['stacks'][arm], 1) for arm in H.ARMS],
            )
            first_temp = min(t for t, tool, _ in port.calls if tool == 'jawa/cell_temperature')
            last_goto = max(port.goto_at.values())
            self.assertGreaterEqual(first_temp, last_goto, 'the window starts after every hauler is out')

    def test_mismatched_start_is_unmeasured_before_advancing_window(self):
        class UnevenPort(FakePort):
            def call(self, tool, **args):
                result = super().call(tool, **args)
                if tool == 'jawa/cell_temperature':
                    if args['cell'] == '%d,%d' % tuple(self.m['cane']['probe']):
                        result['temperature'] = 28.0
                    elif self.tick == 2 * self.TRIP + 2 * H.POLL:
                        result['temperature'] = 21.0
                    else:
                        result['temperature'] = 22.6
                return result

        port = UnevenPort()
        out = H.read(port, port.manifest())
        self.assertEqual(out['value'], 'UNMEASURED')
        self.assertEqual(out['evidence']['start'], dict(cane=28.0, wood=21.0, wood2=21.0))
        self.assertEqual(port.tick, 2 * port.TRIP + 2 * H.POLL)

    def test_hauler_left_inside_is_unmeasured_never_a_verdict(self):
        port = FakePort(hauler_stays=True)
        out = H.read(port, port.manifest())
        self.assertEqual(out['value'], 'UNMEASURED')
        self.assertIn('leave', out['evidence']['why'])

    def test_heat_decides_both_cane_bars_and_nothing_else(self):
        import saved_range as S
        obs = {k: dict(outcome='PASS') for k in ('native_cast', 'cuts', 'settings', 'hatch', 'acoustic', 'persistence')}
        payload, walk = dict(evidence=dict(observations=obs)), dict(value='PASS', evidence=dict(walk=1))
        out = S.loaded_readings(payload, walk, dict(value='FAIL', evidence=dict(heat=1)))
        self.assertEqual((out['cane_fuel']['value'], out['premium_dead_cane']['value']), ('FAIL', 'FAIL'))
        self.assertEqual((out['colony_walk']['value'], out['dead_cane_fuel']['value']), ('PASS', 'PASS'))
        for walk_value, expected in (('PASS', 'UNMEASURED'), ('FAIL', 'FAIL')):
            out = S.loaded_readings(payload, dict(walk, value=walk_value))
            for bar in ('cane_fuel', 'premium_dead_cane'):
                self.assertEqual(out[bar]['value'], expected)
                self.assertIn('rebuild', out[bar]['evidence'][1]['why'])
            self.assertEqual(out['dead_cane_fuel']['value'], walk_value)


def t_test_heat_decides_both_cane_bars_and_nothing_else():
    CaneHeat('test_heat_decides_both_cane_bars_and_nothing_else').test_heat_decides_both_cane_bars_and_nothing_else()


def t_test_rooms_fit_the_colony_corner_and_miss_walk_fixtures():
    CaneHeat('test_rooms_fit_the_colony_corner_and_miss_walk_fixtures').test_rooms_fit_the_colony_corner_and_miss_walk_fixtures()


def t_test_verdict_reads_both_ways():
    CaneHeat('test_verdict_reads_both_ways').test_verdict_reads_both_ways()


def t_test_read_is_green_on_the_real_factor_and_red_on_the_plant():
    CaneHeat('test_read_is_green_on_the_real_factor_and_red_on_the_plant').test_read_is_green_on_the_real_factor_and_red_on_the_plant()


def t_test_hauler_left_inside_is_unmeasured_never_a_verdict():
    CaneHeat('test_hauler_left_inside_is_unmeasured_never_a_verdict').test_hauler_left_inside_is_unmeasured_never_a_verdict()


def t_test_mismatched_start_is_unmeasured_before_advancing_window():
    CaneHeat('test_mismatched_start_is_unmeasured_before_advancing_window').test_mismatched_start_is_unmeasured_before_advancing_window()


def main():
    tests = [t_test_rooms_fit_the_colony_corner_and_miss_walk_fixtures, t_test_verdict_reads_both_ways,
             t_test_read_is_green_on_the_real_factor_and_red_on_the_plant, t_test_hauler_left_inside_is_unmeasured_never_a_verdict,
             t_test_mismatched_start_is_unmeasured_before_advancing_window, t_test_heat_decides_both_cane_bars_and_nothing_else]
    bad = 0
    for t in tests:
        try:
            t()
            print('PASS', t.__name__)
        except Exception as ex:   # every test runs; the count decides
            bad += 1
            print('FAIL', t.__name__, type(ex).__name__, ex)
    print('cane heat arm worst=%d failed tests; limit=0; cases=%d' % (bad, len(tests)))
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
