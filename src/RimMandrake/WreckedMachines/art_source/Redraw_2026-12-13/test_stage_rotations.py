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
