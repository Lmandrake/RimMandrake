#!/usr/bin/env python3
"""Geometry checks prevent false water placement; a separate judge decides the pictures."""
import unittest
from unittest.mock import patch

import numpy as np
import fountain_options as F


class FountainRoundTwoChecks(unittest.TestCase):
    def test_upper_pool_has_water_where_original_mask_cut_the_front(self):
        mask = F.round_two_pool_mask('A')
        self.assertGreater(mask[101, 126], 0)
        self.assertEqual(mask[150, 128], 0)  # solid stem stays dry

    def test_full_ribbons_cover_measured_notch_widths(self):
        # Stone opening edges measured on the dry 256 x 384 pictures.
        openings = {'A': [(85,98),(121,137),(160,174)],
                    'B': [(79,89),(167,177)],
                    'C': [(122,136),(123,139),(124,142),(125,143)]}
        for design, spans in openings.items():
            geometry = F.round_two_geometry(design, 1, 0)
            self.assertEqual(len(geometry['falls']),len(spans))
            for flow, (left, right) in zip(geometry['falls'], spans):
                centre = flow['points'][0][0]
                self.assertLessEqual(centre - flow['width']/2, left)
                self.assertGreaterEqual(centre + flow['width']/2, right)
            spill = geometry['spills'][0]
            left, right = {'A': (107,149), 'B': (102,156), 'C': (104,152)}[design]
            centre = spill['points'][0][0]
            self.assertLessEqual(centre - spill['width']/2, left)
            self.assertGreaterEqual(centre + spill['width']/2, right)

    def test_zero_supply_leaves_no_free_water(self):
        for design in 'ABC':
            geometry = F.round_two_geometry(design, 0, 2)
            self.assertEqual(sum(len(flows) for flows in geometry.values()), 0)

    def test_cairn_foam_is_at_next_ledge_not_halfway_down_each_riser(self):
        g = F.round_two_geometry('C', 1, 0)
        ledges = [(130, 126), (131, 164), (132, 206), (134, 255)]
        self.assertEqual([tuple(f['points'][-1]) for f in g['falls']], ledges)

    def test_pillar_calm_side_spouts_land_comfortably_inside_lower_basin(self):
        for supply in (.1, .45, 1, 4):
            for flow in F.round_two_geometry('B', supply, 0)['falls']:
                x, y = flow['points'][-1]
                r2 = ((x - 128) / 104) ** 2 + ((y - 236) / 55) ** 2
                self.assertLess(r2, .75)

    def test_strong_wind_moves_real_jet_to_ground_beyond_basin(self):
        calm = F.round_two_geometry('A', 1, 0)['jets'][0]
        wind = F.round_two_geometry('A', 1, 2)['jets'][0]
        self.assertEqual(calm['landing'], 'bowl')
        self.assertEqual(wind['landing'], 'ground')
        self.assertGreater(wind['points'][-1][0], 250)

    def test_high_supply_grows_jet_but_respects_maximum_head(self):
        low = F.round_two_geometry('A', 1, 0)['jets'][0]
        high = F.round_two_geometry('A', 4, 0)['jets'][0]
        capped = F.round_two_geometry('A', 100, 0)['jets'][0]
        head = lambda j: j['points'][0][1] - min(p[1] for p in j['points'])
        self.assertGreater(head(high), head(low) * 3)
        self.assertLessEqual(head(capped), 256 * F.MAX_HEAD + .01)

    def test_cairn_half_and_full_are_visibly_different(self):
        look = F.RoundTwoLook()
        half = np.asarray(look.frame('C', .45, .35))
        full = np.asarray(look.frame('C', 1, .35))
        self.assertGreater(np.count_nonzero(np.max(abs(half.astype(int)-full.astype(int)),axis=2)>5), 1000)

    def test_bore_sources_match_the_actual_dark_apertures(self):
        g = F.round_two_geometry('B',1,0)
        self.assertEqual(tuple(g['jets'][0]['points'][0]), (127,47))
        source = F.round_two_source_mask('B')
        self.assertGreater(source[47,123],0)
        self.assertGreater(source[47,132],0)
        self.assertGreater(source[82,84],0)
        self.assertGreater(source[87,172],0)
        self.assertEqual(source[57,127],0)  # solid top cap face

    def test_wind_never_moves_water_across_the_guided_notch_walls(self):
        for design in 'ABC':
            calm = F.round_two_geometry(design,1,0)
            windy = F.round_two_geometry(design,1,2)
            self.assertEqual(calm['channels'],windy['channels'])
            self.assertEqual(calm['spills'][0]['points'][0],windy['spills'][0]['points'][0])
            self.assertGreater(windy['spills'][0]['points'][-1][0],calm['spills'][0]['points'][-1][0]+40)

    def test_outer_slots_cover_their_angled_floors_and_leave_raised_stone_dry(self):
        mask = F.round_two_slot_mask('A')
        for x,y in ((86,109),(87,112),(96,114),(171,109),(171,112),(161,114)):
            self.assertGreater(mask[y,x],0, (x,y))
        for x,y in ((102,113),(155,113),(81,107),(177,107)):
            self.assertEqual(mask[y,x],0,(x,y))
        geometry = F.round_two_geometry('A',1,0)
        for flow in (geometry['falls'][0],geometry['falls'][2]):
            mouth=flow['mouth']
            self.assertGreater(abs(mouth[0][1]-mouth[1][1]),4)

    def test_cairn_oversupply_changes_silhouette_at_play_zoom(self):
        look=F.RoundTwoLook()
        left,top,right,bottom=F.ROUND_TWO_BOUNDS
        size=(round((right-left)*32/256),round((bottom-top)*32/256))
        full=np.asarray(look.frame('C',1,.35).resize(size))
        high=np.asarray(look.frame('C',4,.35).resize(size))
        above_stone=round((74-top)*32/256)
        delta=np.max(abs(high[:above_stone].astype(int)-full[:above_stone].astype(int)),axis=2)
        self.assertGreaterEqual(np.count_nonzero(delta>25),6)

    def test_padding_does_not_change_object_scale_or_clip_flow(self):
        left, top, right, bottom = F.ROUND_TWO_BOUNDS
        for design in 'ABC':
            for supply, wind in ((.1, 0), (.45, 0), (1, 0), (4, 0), (1, .75), (1, 2)):
                g = F.round_two_geometry(design, supply, wind)
                for flow in g['falls'] + g['jets'] + g['spills']:
                    for x, y in flow['points']:
                        self.assertTrue(left + 10 < x < right - 10)
                        self.assertTrue(top + 10 < y < bottom - 10)
        look = F.RoundTwoLook()
        sizes = [look.frame('A', s, .35, w).size for s, w in ((.1,0),(1,0),(4,0),(1,2))]
        self.assertEqual(len(set(sizes)), 1)
        self.assertEqual(sizes[0], ((right-left)*F.S,(bottom-top)*F.S))


    def test_strong_wind_splash_fits_before_right_edge(self):
        left, top, right, bottom = F.ROUND_TWO_BOUNDS
        width = (right - left) * F.S
        frame = F.RoundTwoLook().frame('A', 1, .35, 2)
        with patch.object(F, 'ROUND_TWO_BOUNDS', (left, top, right + 64, bottom)):
            reference = F.RoundTwoLook()
            wet = np.asarray(reference.frame('A', 1, .35, 2))
            dry = np.asarray(reference.frame('A', 0, .35, 2))

        overflow = np.count_nonzero(np.any(wet[:, width:] != dry[:, width:], axis=2))
        self.assertEqual(overflow, 0, 'strong wind puts water beyond the frame')
        np.testing.assert_array_equal(np.asarray(frame), wet[:, :width])


if __name__ == '__main__':
    unittest.main()
