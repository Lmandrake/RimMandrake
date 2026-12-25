A timeout round a deploy script that first copies the game's folders to a keep folder kills the copy half way, and the cleanup after a FAILED cp never runs. Before a restore, diff each kept folder against the folder still in the game; run such a deploy detached, with no time limit. Seen on Steve3 with FlowWorks, 2026-12-24.
item: RIMMANDRAKE_SAND_EDGE_SMALL_ITEMS_PLANTS_WALLS_AND_SWIMMERS
