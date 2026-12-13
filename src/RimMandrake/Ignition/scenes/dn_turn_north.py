"""Ignition dense scenario dn_turn_north (design/concepts/Ignition/version/live_plan.md): ordinary wind toward +x, turning toward +z at +1500 (RM_IgnitionFixture_WindScript_TurnNorth): the plumes, the ash fall and burial, and the whole fire with its crew and sweep.

    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_turn_north   (staged by scenes/range_scenes.py)
"""
SCENARIO = "dn_turn_north"
MEMBERS = ("sc_plumes", "sc_ash", "sc_whole_fire", "sc_incoming_fire_upwind")
BIG_MAP = True             # True: the dense stage save (dense.dense_save, 200 x 200); False: the game's ordinary stage save
MARGIN = 12              # cells kept clear around every station (the members' own margin when larger)
# no EARLY_LOOK: the keeper save EarlyLook_Ignition_0.1.0 was made in live pass 1 and looked at (version/early_look.json);
# saving it again is a changing raw call that stamps the game process EXPLORED, so no run in it would count for a bar
