# Polish: effort ladder (`2026-11-25-effort-ladder`)

- `design/specs/2026-11-25-effort-ladder/boundary.md:54-55` (and comments/descriptions in `src/RimMandrake/Utils/install_wt_seat_profiles.py:148`, `skills/effort-high/SKILL.md:3`, `skills/effort-medium/SKILL.md:3`): still list "the Conductor window" as starting at `low` from the 2026-12-03 ruling, though `WINDOWS` and the 2026-12-05 promises (`the-conductor-window-is-medium`, `the-window-launch-lines-state-their-level`) set it to `medium`; update the prose next time those files are edited.
- `src/RimMandrake/rimflow/selftest_effort_ladder.py:22,32`: `tempfile.mkdtemp` directories (`TMP` and `effort_ladder_world_`) are not removed on exit (no live state written).
