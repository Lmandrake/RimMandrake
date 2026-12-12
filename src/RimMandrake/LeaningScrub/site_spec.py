"""LeaningScrub saved test site: the data prep_site.py, test_site_saves.py and the preflight read.

Item LEANING_SCRUB_SITE_BUILD_LEANS_ONE_WAY (the legacy name LEANING_SCRUB_LEAN_SITE_1 was refused at filing); kickoff
packet design/RimMandrake/biome_sprint_kickoff_2026-10-15.md §1.3 "New, needing a Scrub site". The Lean applies only on
a map whose BIOME carries RM_LeanExtension; RM_MapComponent_Lean's wind points from the map's tile toward the substellar
point (SCRUB_WIND_BUILD_LEAN_ON_PURPOSE, owner card 2026-10-20 "Point it at the sun, snap to a side"): a pure function of
the tile, resolved on first use and never Scribed. So the site LEANS ONE WAY by construction: before the save the
heading is read and must equal 90 - the sun bearing; after the reload the SAME heading must come back off the same tile.
Pattern: Cauldron/site_spec.py; recipe shared in Utils/modcheck/biome_site.py. Dev tooling only, never shipped.

A SCRATCH vanilla quicktest world with a 2-ring patch re-tiled to RM_LeaningScrub: never Ash'karr, never a seed
sweep, never anything a player receives (CLAUDE.md worldgen ban). RM_LeaningScrub on 0 real tiles is expected.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

SITE = "leaningscrub"                     # key in Utils/modcheck/test_site_saves.SITES and its registry
# v3 (FIXTURES_FIX_REST_STILL_COMPRESSED): v2 with its compressed thing grid expanded by save_uncompress.py.
SAVE = "RM_TestSite_leaningscrub_v3"      # a site save is never overwritten: a rebuild bumps _vN here AND in SITES
BIOME = "RM_LeaningScrub"
PROFILE = "danger"                        # ruins and camps are the subject (item text): they stay, dangers go
MAP_SIZE = 250                            # validation.py pads sit 45 cells from the centre, PAD_SIZE 24 (<= 57 out)
COLONISTS = 3
TEMP_BAND = (0.0, 32.0)                   # check_map's outdoor band at save and at every load

# Tile values, from design/Jawa/worldbuilding/biomes/arid_shrubland.md (measured, 665 tiles): temp median 19.7 C,
# elevation median 15 m, flat (312/361 core tiles), no rain planet-wide (rule 1), |lat| median 22.5.
TILE = {"temperature": 19.7, "rainfall": 0.0, "elevation": 15.0, "hilliness": "Flat", "swampiness": 0.0}
LAT_MAX = 45.0                            # scratch world only: any temperate land; the tile temperature is written

# Natives: RM_LeaningScrub's MayRequire-free wildAnimals rows whose race is NOT a predator -- the Lean's scent row
# needs "a wild non-predator" to flee a person standing upwind. selftest_leaningscrub_site.py re-derives this from
# the BiomeDef + race defs and fails on drift.
NATIVES = ("RM_Thunderstep", "RM_Vurra", "RM_Chikka", "RM_Durrok", "RM_Mullgoth", "RM_Fuzzrunner", "RM_Thornhold", "RM_Vissler", "RM_Dustflutter", "RM_Shirrel", "RM_Crustweevil",
           "RM_Rollbug", "RM_Tikkit")
MIN_NATIVES = 1

# The Lean, read by jawa/map_comp_read (properties; each getter resolves the wind once). The private FIELD headingDegrees
# reads 0 until something resolves it, so the site reads the PROPERTY HeadingDegrees, never the field.
LEAN_COMP = "RM_MapComponent_Lean"
LEAN_LOCK_MEMBERS = ("Applies", "SunBearingDegrees", "HeadingDegrees", "Downwind")
LEAN_RELOAD_MEMBERS = ("Applies", "HeadingDegrees")
HEADING_TOL = 0.01
DOWNWIND_TOL = 0.06                        # Vector2 text is rounded (F1/F2): cos/sin of the heading within this

FOOD_PACKS = 60                           # 6 stacks along +x from centre+25 (x 150..155), clear of the dripping pad
COLONY_NAME = "Northstar Scrub"

SERVES = ("the Lean rows: heading locks per map, scent flee upwind within leanScentRange, downwind fire bias",
          "every LeaningScrub chain on a real Scrub map (packet §1.3)")


def site_entry():
    """The SITES row test_site_saves.py carries for this site (single-sourced here; selftest compares them)."""
    return {"save": SAVE, "profile": PROFILE, "size": MAP_SIZE, "temp": TEMP_BAND, "minColonists": COLONISTS,
            "biome": BIOME, "builder": "LeaningScrub/prep_site.py",
            "suites": ["northstar_driver/cli.py run --mod LeaningScrub --plan "
                       "src/RimMandrake/LeaningScrub/northstar_plan.py"]}
