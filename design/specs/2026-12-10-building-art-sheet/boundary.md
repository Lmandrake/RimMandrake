# Building subjects on art sheets

Code: `src/RimMandrake/Utils/art/sheet_slots.py` (`derive`) and `src/RimMandrake/Utils/art/art_sheet.py` (`row_effect`, `subject_brief`, subject configuration). This repairs the five cooling-appliance rows of COLD_STORAGE_LADDER_ART_JUDGE_SHEET. The metadata is rebuilt from each input; no state is added.
Tests: `src/RimMandrake/Utils/art/selftest_building_subjects.py`.

## PROMISES

- **buildings_are_placed_buildings.** a ThingDef whose category is Building has a building slot and a footprint description.
- **ordinary_items_keep_item_slots.** a loose Item keeps its item slot and ground description.
- **effects_omit_unknown_spawn_data.** an absent spawn commonality contributes no field; a measured zero remains visible.
- **subject_brief_describes_subjects.** a subject sheet describes its supplied subjects without unrelated animal slots or a past biome sitting.
- **non_roster_building_states_no_canon_entry.** a building without an entry says no canon-library entry, without an unchecked-creature claim, and passes the existing canon gate.

Non-roster subjects state when no canon entry exists. Canon reference pictures remain when an entry exists. The biome sheet keeps its roster instructions. Art choices, letters, saved picks and installation are unchanged.
