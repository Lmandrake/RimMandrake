RimWorld 1.7 ships its own shader sources as text in Data/Core/Shaders/Map/*.glsl. Read the colour sum there (CutoutComplex.frag.glsl: picture times mask.r times colour, plus picture times 1 minus mask.r) before you guess what a mask or a colour does; a mask with alpha 0 counts as black.
item: RIMMANDRAKE_TRIAL_OF_LEANING_DOORS_AND_PAINT_THAT_KEEPS_THE_ART
home: skills/rimworld-modding/references/project-engine-facts.md
