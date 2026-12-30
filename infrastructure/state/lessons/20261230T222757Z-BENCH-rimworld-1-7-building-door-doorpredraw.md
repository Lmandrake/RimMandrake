RimWorld 1.7: Building_Door.DoorPreDraw writes the door's Rotation again on every draw of a 1x1 door (DoorUtility.DoorRotationAt), and that function returns only North or East. A door with four different sides must keep its side in a saved field of its own and must not call DoorPreDraw; a value put in Rotation is lost at the next frame.
item: RIMMANDRAKE_TRIAL_OF_LEANING_DOORS_AND_PAINT_THAT_KEEPS_THE_ART
home: skills/rimworld-modding/references/project-engine-facts.md
