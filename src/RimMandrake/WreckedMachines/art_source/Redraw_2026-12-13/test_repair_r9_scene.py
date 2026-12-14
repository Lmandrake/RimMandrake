import copy
import unittest
from repair_r9_scene import relocated_grid, require_clear


class RepairGuards(unittest.TestCase):
    def test_translates_owned_grid_without_mutating_historical_record(self):
        old = {'key': 'R9', 'rect': [84,44,32,32], 'cells': [dict(x=96,z=56,thingId='owned',grade='kludged')]}
        frozen = copy.deepcopy(old)
        new = relocated_grid(old, [48,216,32,32])
        self.assertEqual(old, frozen)
        self.assertEqual((new['cells'][0]['x'],new['cells'][0]['z']), (60,228))
        self.assertNotIn('thingId',new['cells'][0])

    def test_clear_site_rejects_protected_building_item_pawn_and_partial_read(self):
        for row in ({'def':'VoidMonolith'}, {'def':'Steel'}, {'def':'Human'}):
            with self.assertRaises(RuntimeError): require_clear({'success':True,'things':[row]}, {'success':True,'pawns':[]})
        for reply in ({}, {'success':False,'things':[]}, {'success':True,'things':[],'truncated':True}):
            with self.assertRaises(RuntimeError): require_clear(reply, {'success':True,'pawns':[]})
        with self.assertRaises(RuntimeError): require_clear({'success':True,'things':[]}, {'success':True,'pawns':[{'id':'Human1'}]})
        require_clear({'success':True,'things':[]}, {'success':True,'pawns':[]})

    def test_only_live_classified_plant_and_filth_may_be_cleared(self):
        reply = {'success':True,'things':[{'def':'Plant_Grass'}, {'def':'Filth_RubbleRock'}]}
        require_clear(reply, {'success':True,'pawns':[]}, {'Plant_Grass':'Plant', 'Filth_RubbleRock':'Filth'})
        with self.assertRaises(RuntimeError):
            require_clear(reply, {'success':True,'pawns':[]}, {'Plant_Grass':'Plant'})

if __name__ == '__main__': unittest.main()
