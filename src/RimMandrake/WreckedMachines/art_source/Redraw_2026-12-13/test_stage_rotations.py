"""Offline staging checks; the mod's gameplay bars and checks are unchanged."""
import unittest

import stage_rotations as S


class RotationPlan(unittest.TestCase):
    def test_every_facing_of_every_multifacing_machine(self):
        grids = S.plan(250, 250)
        self.assertEqual({g['line'] for g in grids}, {
            'alloyforge', 'ammopress', 'assembler', 'autofarmer', 'autoloom',
            'biofuelrefinery', 'cannery', 'conveyoroven', 'crematorium', 'distillery',
            'drill', 'fishfarm', 'granulator', 'machiningbay', 'masonrysaw',
            'mincer', 'neutroamine', 'powercell', 'smelter'})
        for grid in grids:
            pairs = {(c['grade'], c['rotation']) for c in grid['cells']}
            self.assertEqual(pairs, {(g, r) for g in S.GRADES for r in S.FACINGS})
            self.assertEqual(len(grid['cells']), 16)
            self.assertTrue(all(c['def'] for c in grid['cells']))
            by_pair = {(c['grade'], c['rotation']): c for c in grid['cells']}
            defs = [by_pair[(g, S.FACINGS[0])]['def'] for g in S.GRADES]
            self.assertEqual(len(set(defs)), len(S.GRADES), grid['line'])
            for r in S.FACINGS:
                row = [by_pair[(g, r)] for g in S.GRADES]
                self.assertEqual([c['def'] for c in row], defs, (grid['line'], r))
                self.assertEqual(len({c['z'] for c in row}), 1, (grid['line'], r))
                self.assertTrue(all(a['x'] < b['x'] for a, b in zip(row, row[1:])), (grid['line'], r))
            for g in S.GRADES:
                col = [by_pair[(g, r)] for r in S.FACINGS]
                self.assertEqual(len({c['x'] for c in col}), 1, (grid['line'], g))
                self.assertTrue(all(a['z'] < b['z'] for a, b in zip(col, col[1:])), (grid['line'], g))

    def test_grid_rects_disjoint_and_clear_of_sign_and_colonist(self):
        grids = S.plan(250, 250)
        for i, a in enumerate(grids):
            ax, az, aw, ah = a['rect']
            for b in grids[i + 1:]:
                bx, bz, bw, bh = b['rect']
                self.assertTrue(
                    ax + aw <= bx or bx + bw <= ax or az + ah <= bz or bz + bh <= az,
                    (a['key'], a['rect'], b['key'], b['rect']),
                )
            markers = ((ax, az), (ax, az + ah - 1))
            for cell in a['cells']:
                self.assertGreaterEqual(cell['x'] - 3, ax, (a['key'], cell))
                self.assertLessEqual(cell['x'] + 3, ax + aw - 1, (a['key'], cell))
                self.assertGreaterEqual(cell['z'] - 3, az, (a['key'], cell))
                self.assertLessEqual(cell['z'] + 3, az + ah - 1, (a['key'], cell))
                for mx, mz in markers:
                    self.assertTrue(abs(cell['x'] - mx) > 3 or abs(cell['z'] - mz) > 3,
                                    (a['key'], (mx, mz), cell))

    def test_original_walk_stations_stay_clear(self):
        for grid in S.plan(250, 250):
            x, z, w, h = grid['rect']
            self.assertTrue(z + h <= 85 or z >= 175, grid)
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(z, 0)
            self.assertLessEqual(x + w, 250)
            self.assertLessEqual(z + h, 250)

    def test_machine_art_footprints_do_not_overlap(self):
        cells = [c for g in S.plan(250, 250) for c in g['cells']]
        for i, a in enumerate(cells):
            for b in cells[i + 1:]:
                self.assertTrue(abs(a['x'] - b['x']) >= 7 or abs(a['z'] - b['z']) >= 7,
                                (a, b))

    def test_map_that_cannot_fit_grids_is_refused(self):
        with self.assertRaises(ValueError):
            S.plan(100, 100)


if __name__ == '__main__':
    unittest.main()
