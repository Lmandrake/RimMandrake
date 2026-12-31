"""forms.py: the landform sheets of the world map looks. One layout for every look: 5 sheets, 4 x 4 cells of 512 px.
`python3 forms.py` writes ../landform_sheets.json, which names the sheet and the cell of each landmark defName."""
import json, os
SHEETS = {
 'RM_Landforms_A': 'lake reed_ponds sinkhole_lakes crescent_lake three_ponds pool_crooked pool_round pool_forked pool_ledge pool_chain pool_islands pool_hidden canyon dry_river dry_river_forked dry_lake',
 'RM_Landforms_B': 'dry_lake_salt gorge valley hollow crater pit_scar cave_a cave_b ruins_a ruins_b cliffs_a cliffs_b jagged_a jagged_b chasm valley_b',
 'RM_Landforms_C': 'complex garrison dunes heat_vent gravel_beach serpentine meteor_crater islet salt_plain warehouse pebble_dunes dust_bowl archipelago crevasse refinery quicksand',
 'RM_Landforms_D': 'bay toxic_lake rock_ridge harbor ice_dunes sulfur_lake tribal_huts frozen_ruins flesh_pits sarlacc tar_lakes dead_sarlacc quarry alluvial_fan cactus_fields stone_forest',
 'RM_Landforms_E': 'infested_settlement magma_quagmire relict_delta launch_site smoke_vent tox_vent hot_springs plateau contaminated_reservoir red_desert abandoned_colony basin lava_crater lava_lake gaping_doom crater_lake',
}
SHEETS = {k: v.split() for k, v in SHEETS.items()}
WHERE = {f: (s, i) for s, fs in SHEETS.items() for i, f in enumerate(fs)}
# forms of open water keep their own colour; every other form takes a share of the colour of the ground under it
WATER = set('lake reed_ponds sinkhole_lakes crescent_lake three_ponds pool_crooked pool_round pool_forked pool_ledge pool_chain pool_islands pool_hidden bay harbor islet archipelago toxic_lake sulfur_lake tar_lakes relict_delta hot_springs contaminated_reservoir crater_lake magma_quagmire lava_crater lava_lake'.split())
# forms whose own colours say what they are (a vent, red sand, white salt, ice): they take a small share of the colour of the land. Every other form is
# made of the land it lies on, or half buried in it: it takes nearly all of its colour, or it lies there as a patch of sand on grey ice
COLOURED = set('heat_vent smoke_vent tox_vent red_desert salt_plain dry_lake_salt flesh_pits ice_dunes frozen_ruins sarlacc dead_sarlacc gaping_doom infested_settlement cactus_fields'.split())
# forms that lie on the coast: the drawing code turns the bottom edge of the cell to the sea
COAST = set('bay harbor gravel_beach'.split())
LANDMARKS = {   # most frequent first; the numbers are the tiles of the user's planet on Dec 29 2026
 'Cavern': 'cave_a cave_b', 'Valley': 'valley valley_b canyon', 'VEE_Cenotes': 'sinkhole_lakes three_ponds pool_chain',
 'Oasis': 'pool_crooked pool_round pool_forked pool_ledge pool_chain pool_islands pool_hidden', 'Cliffs': 'cliffs_a cliffs_b', 'Ruins': 'ruins_a ruins_b',
 'DryLake': 'dry_lake dry_lake_salt', 'VEE_DryRiver': 'dry_river dry_river_forked', 'VEE_JaggedRocks': 'jagged_a jagged_b', 'Chasm': 'chasm gorge',
 'TerraformingScar': 'pit_scar', 'RUT_ComplexStructures': 'complex', 'AncientGarrison': 'garrison', 'Dunes': 'dunes', 'AncientHeatVent': 'heat_vent',
 'VEE_GravelBeach': 'gravel_beach', 'VEE_SerpentineCanyons': 'serpentine', 'VEE_MeteorCrater': 'meteor_crater crater', 'CoastalIsland': 'islet',
 'VEE_SaltPlains': 'salt_plain', 'AncientWarehouse': 'warehouse', 'VEE_PebbleDunes': 'pebble_dunes', 'VEE_DustBowl': 'dust_bowl', 'VEE_StagnantRivulet': 'reed_ponds pool_chain',
 'Archipelago': 'archipelago', 'Crevasse': 'crevasse', 'AncientChemfuelRefinery': 'refinery', 'VEE_QuicksandDunes': 'quicksand', 'Bay': 'bay', 'Hollow': 'hollow',
 'ToxicLake': 'toxic_lake', 'VEE_RockRidge': 'rock_ridge', 'Harbor': 'harbor', 'IceDunes': 'ice_dunes', 'VEE_SulfuricLake': 'sulfur_lake', 'AbandonedColonyTribal': 'tribal_huts',
 'FrozenRuins': 'frozen_ruins', 'VEE_FleshPits': 'flesh_pits', 'RSW_Sarlacc': 'sarlacc', 'RM_TarLakes': 'tar_lakes', 'RSW_DeadSarlacc': 'dead_sarlacc', 'AncientQuarry': 'quarry',
 'VEE_AlluvialFan': 'alluvial_fan', 'VEE_CactusFields': 'cactus_fields', 'VEE_QuicksandPits': 'quicksand', 'RM_QuicksandPits': 'quicksand', 'VEE_StoneForest': 'stone_forest',
 'AncientInfestedSettlement': 'infested_settlement', 'RM_MagmaticQuagmire': 'magma_quagmire', 'VEE_RelictDelta': 'relict_delta', 'AncientLaunchSite': 'launch_site',
 'AncientSmokeVent': 'smoke_vent', 'AncientToxVent': 'tox_vent', 'HotSprings': 'hot_springs', 'Plateau': 'plateau', 'VEE_ContaminatedReservoir': 'contaminated_reservoir',
 # five marked places that had no landmark (design/specs/2026-12-30-marked-places/boundary.md) borrow the nearest piece
 'RM_Landmark_Uplink': 'complex', 'RM_Landmark_JunkField': 'abandoned_colony', 'RM_Landmark_RichLode': 'jagged_a jagged_b', 'RM_Landmark_GiantBones': 'dunes', 'RM_Landmark_IslandHarbor': 'harbor',
 'VEE_RedDesert': 'red_desert', 'AbandonedColonyOutlander': 'abandoned_colony', 'Basin': 'basin', 'LavaCrater': 'lava_crater', 'LavaLake': 'lava_lake',
 'RUT_GapingDoom': 'gaping_doom', 'VEE_CraterLake': 'crater_lake', 'VEE_ResurgentCaldera': 'lava_crater', 'VEE_ToxicCrater': 'toxic_lake',
 # kinds of the game that had no form and showed the flat icon of the game
 'Lake': 'lake crescent_lake', 'LakeWithIsland': 'pool_islands', 'LakeWithIslands': 'pool_islands', 'Pond': 'pool_round three_ponds', 'Wetland': 'reed_ponds', 'LavaFlow': 'lava_lake',
 'Cove': 'bay', 'Fjord': 'harbor',
 # our own places that had none (the Conductor, 2026-12-31: no flat old icon on any look but Today)
 'RUT_Landmark_Kiln': 'meteor_crater', 'RUT_Lightfall': 'chasm', 'RUT_ShadowedOverhang': 'chasm gorge', 'RUT_LightlessSink': 'hollow', 'RUT_ColdLavaTube': 'cave_a cave_b', 'RUT_AshfallSpire': 'jagged_a',
 'RUT_Slough_GelatinousBreach': 'flesh_pits', 'RM_Geo_BlackStair': 'cliffs_a cliffs_b', 'RM_Geo_SaltKnolls': 'jagged_b', 'RM_Geo_StarfallRim': 'crater', 'RM_Geo_Hullbed': 'complex',
 'RM_Geo_ChalkStep': 'cliffs_a', 'RM_Geo_ColdstoneShield': 'crevasse',
}
# the features of our own TileFeatures mod look as those of the mod they stand for
for _ours in ('Cenotes DryRiver JaggedRocks GravelBeach SerpentineCanyons MeteorCrater SaltPlains PebbleDunes DustBowl StagnantRivulet QuicksandDunes RockRidge SulfuricLake FleshPits '
              'AlluvialFan CactusFields StoneForest RelictDelta ContaminatedReservoir RedDesert CraterLake ResurgentCaldera ToxicCrater').split():
    LANDMARKS['RM_' + _ours] = LANDMARKS['VEE_' + _ours]
LANDMARKS = {k: v.split() for k, v in LANDMARKS.items()}

def table():
    return {'_doc': 'The landform sheets of every look: Textures/World/Looks/<Look>/Landforms/<sheet>. One layout for all looks. grid = cells on a side; '
            'cell counts from 0, left to right, then top to bottom, as the picture is seen. Written by method/forms.py; do not edit by hand.',
            'grid': 4, 'cell_px': 512, 'sheets': list(SHEETS),
            'landmarks': {k: [{'sheet': WHERE[f][0], 'cell': WHERE[f][1], 'form': f, 'keeps_own_colour': f in WATER, 'coast': f in COAST, 'made_of_land': f not in WATER and f not in COLOURED} for f in v] for k, v in LANDMARKS.items()}}
if __name__ == '__main__':
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'landform_sheets.json')
    json.dump(table(), open(p, 'w'), indent=1); print(len(LANDMARKS), 'landmarks', len(WHERE), 'cells ->', os.path.normpath(p))
