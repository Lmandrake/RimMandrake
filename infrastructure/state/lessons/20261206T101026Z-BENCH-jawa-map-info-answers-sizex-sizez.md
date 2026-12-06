jawa/map_info answers sizeX and sizeZ and has no 'size' key. A wait loop that polls map_info for mi.get('size') never ends, so every save reload reads as failed although the map loaded (Graffiti validation.py _load/_reload, repaired at 4a7f14c597). Read sizeX, or a field that the tool documents.
item: RIMMANDRAKE_DRIVE_GRAFFITI_IN_GAME_VISIT_ONE_SHARE
home: skills/rimbridge/references/traps.md
