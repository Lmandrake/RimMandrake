"""Ignition dense scenario dn_calm_air (design/concepts/Ignition/version/live_plan.md): true calm (every member stages RM_IgnitionFixture_WindScript_Calm; sc_shimmer stages no script and takes the calm). Smoke banks on a shot line, breathing lanes with smoke and gas, sealed and vented rooms beside an outdoor plume, and the shimmer court, side by side on one map.

    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_calm_air   (staged by scenes/range_scenes.py)
"""
SCENARIO = "dn_calm_air"
MEMBERS = ("sc_cover", "sc_breathing", "sc_shelter", "sc_shimmer")
BIG_MAP = True             # True: the dense stage save (dense.dense_save, 200 x 200); False: the game's ordinary stage save
MARGIN = 8              # cells kept clear around every station (the members' own margin when larger)
