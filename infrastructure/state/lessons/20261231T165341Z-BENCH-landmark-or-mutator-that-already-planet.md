A landmark or mutator that is already on a planet tile is not checked again by RimWorld when the tile's biome, heat, height or neighbours change: the limits in LandmarkDef and TileMutatorDef are read at worldgen only. A repaint of the planet therefore leaves false marks (1,757 of 2,029 landmarks on the planet of 2026-10-21). After any repaint, run the check of src/RimMandrake/Utils/maptable/needs.py on a fresh dump.
item: RIMMANDRAKE_WRITE_THE_PLAN_S_MARKS_ONTO_THE_REAL_PLANET
home: rimbridge
