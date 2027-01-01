A flyer's flyingAnimationDrawSize is a factor on its life stage, never squares: the renderer draws the flight frame on the stage's own mesh, and the flag flyingAnimationDrawSizeIsMultiplier=true counts the stage's size twice. 29 of 44 flyers had it wrong: an adult tibidee of 11 squares flew at 93, a dustflutter of 0.3 at 0.1. flyer_size_census.py now reads it the way the engine draws it.
item: NONE
home: skills/rimworld-modding/references/flight.md
