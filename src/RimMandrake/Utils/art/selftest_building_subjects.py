#!/usr/bin/env python3
"""Building art sheets describe placed buildings; ordinary item and fauna metadata remain correct.
Page: design/specs/2026-12-10-building-art-sheet/boundary.md.
"""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import art_sheet as A
import sheet_slots as S

class BuildingSubjects(unittest.TestCase):
 def test_buildings_are_placed_buildings(self):
  slots=S.derive('Cooler',{'category':'Building','graphicData':{'texPath':'Own/Cooler'}},{},[])
  self.assertEqual(('building','BUILDING'),(slots[0]['kind'],slots[0]['label']))
  self.assertIn('footprint',A.SLOT_DESC[slots[0]['kind']])
 def test_ordinary_items_keep_item_slots(self):
  slot=S.derive('Meal',{'category':'Item','graphicData':{'texPath':'Own/Meal'}},{},[])[0]
  self.assertEqual(('item','ITEM'),(slot['kind'],slot['label']))
  self.assertIn('ground',A.SLOT_DESC[slot['kind']])
 def test_effects_omit_unknown_spawn_data(self):
  effect=A.row_effect({'kind':'building','commonality_max':None},1,1)
  self.assertEqual(['building','1 picture set(s)'],effect.split(' · '))
  fauna=A.row_effect({'kind':'fauna','layer':'wild','commonality_max':0},2,1)
  self.assertIn('commonality 0',fauna)
 def test_subject_brief_describes_subjects(self):
  brief=A.subject_brief('Coolers',5)
  self.assertIn('Coolers',brief);self.assertIn('5 rows',brief)
  self.assertNotIn('desert sitting 1',brief);self.assertNotIn('ADULT · MALE',brief)

if __name__=='__main__':unittest.main()
