On SteveDesktop, facing_scale_lint.lint crashes with FileNotFoundError on BodyDef.json because no DefDump exists there. Copy BodyDef/ThingDef/PawnKindDef.json of an Archmagi capture (scp from mandrake@archmagi-wsl) into <dir>/DefDump/captures/<id>/defs and set RM_GAME_USERDATA=<dir>; the lint then runs (a ticket's lint acceptance test is otherwise unrunnable there).

The crash exits 1, which an effect check reads as 'unmet', not 'could not look'. A cheaper route than copying the dump: call facing_scale_lint.truth(files, 'elevation', plan) with the plan named on the ticket; the feet-row check reads no plan.
item: BESTIARY_ART_FIX_CRATE_FOR_A_FACE
