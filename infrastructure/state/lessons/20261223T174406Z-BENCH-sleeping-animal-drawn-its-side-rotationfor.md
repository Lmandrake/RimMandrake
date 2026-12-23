PawnRenderer.BodyAngle lays every sleeping animal at 90 or 270 degrees, so an animal that sleeps as a boulder, a nodule or a kettle is drawn tipped over even when its own body node draws the right picture. Override RotationFor in the body's PawnRenderNodeWorker and undo the root turn (Quaternion.Inverse(parms.matrix.rotation) * rotation), as TheForge RM_PawnRenderNodeWorker_DormantBody does; a check of the def or the texture alone does not show the fault.
item: RIMMANDRAKE_HANSOLO_LANDER_THEFORGE_0_5_1_FROM_NOMAD_SOURCE
home: rimworld-modding
