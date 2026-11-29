# Polish beside design/specs/2026-11-28-land-sh-helper-door/boundary.md

- not handled: a changed path that git quotes (it holds a newline, tab, double quote or backslash) reaches `land_door.py` in its quoted spelling and matches no glob, so in `-m` mode a pipeline path of such a name lands from a helper run unrefused (sha mode refuses it in `covered()`). No path in the repo has such a name; a line for DOES NOT SURVIVE. (`land.sh` `door()`, `src/RimMandrake/Utils/land_door.py`)
