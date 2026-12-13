walk_twins.py reads only SIGN books inside the .rws, but walk_stage.py writes its station labels to the sign sidecar (JawaBenchReviewSigns/<save>.txt, 'STATION n: NAME'), so walk_twins check says COULD NOT LOOK on every walk_stage save while the Stage 6 exit (save_why) reads it as nothing lacking. A walk_stage station that shows an aftermath must get its START twin by hand until walk_twins reads the sidecar.
item: RIMMANDRAKE_DRIVE_GIMMESOMESLACK_IN_GAME_VISIT_THREE_RUN_FOUR
home: src/RimMandrake/Utils/walk_twins.py
