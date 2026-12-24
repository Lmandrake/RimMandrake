Raising SubstructureSupport alone does not enlarge a gravship: a deck cell also has to lie inside the radius of a footprint maker that itself stands within its maxDistance of the grav engine (vanilla engine 18.9; extender 16.9 up to 18.9 away). With the cap at 6,656 and the rest vanilla the engine took 455 of 6,656 deck cells; with radius 62 on the engine and on extenders allowed 100 away it took all (SteveH1, RimWorld 1.7.5041, 2026-12-24). Compute the reach first: HanSolo concepts/BlueDesert/sister_ship/flight_test/reach.py.

A grav engine footprint radius above 79.8 cells is past the 20,000-cell pattern of GenRadial (read in the 1.7 source): the cell test still works, but drawing the footprint of a selected engine logs red errors. Use two footprint makers of a smaller radius.
item: NONE
home: skills/rimworld-modding/references/project-engine-facts.md
