A testq stage-6 route with site "game" runs on whatever quicktest map comes up (a random biome: RM_TheRot read a false FAIL 6 of 11 for a Pyrelands fire scene). A scene that reads one biome's ground needs site "biome:<BiomeDef>" (live_site --biome regenerates the tile), and usually sweep: True, because our biome maps generate hostile insects and stage6_site refuses a site with hostiles (UNMEASURED).
item: OPS_INGAME_VISIT_NO_PROGRESS_FYQL
home: src/RimMandrake/Utils/testq/stage6_checks.py
