# RIMMANDRAKE_NARROW_SLACK_CHECKS_TO_CSHARP_MEMBERS_TOOLTIP_RERUNS_ALL

The title holds the spec and the acceptance test. This file adds what a starter needs (written 2026-12-05 by the
Conductor's update of old tickets, item RIMMANDRAKE_UPDATE_HELD_GAME_TICKETS_BEFORE_THE_PAUSE_LIFTS).

## spec

The work is pipeline machinery plus Gimme Some Slack's test table: `rerun_relation.py` decides which checks a change
touches, and each in-game check of `design/concepts/GimmeSomeSlack/version/test_table.json` declares what it reads.
Today a check can declare only whole C# files. Let a check declare C# members, derive each check's members, and prove
each derivation with a planted change (red on the planted edit, green on the real code). Read
`design/specs/2026-11-21-rerun-only-related/boundary.md` first: a new promise goes on that page with its test of the
same name (CLAUDE.md §Code is clean when its promises are tested). No game is needed.

## criteria

Acceptance test (red at filing): after the planted tooltip-only edit in
`src/RimMandrake/GimmeSomeSlack/Source/GimmeSomeSlackMod.cs`, `python3 src/RimMandrake/rimflow/rerun_relation.py --mod GimmeSomeSlack`
reads `sc_switch_light` untouched. Evidence of the red case:
`design/specs/2026-11-21-rerun-only-related/evidence/gss_030_plant_reach.out.json` (plant_settings_tooltip).

## refs
file: src/RimMandrake/rimflow/rerun_relation.py
file: design/specs/2026-11-21-rerun-only-related/boundary.md
file: design/concepts/GimmeSomeSlack/version/test_table.json
file: src/RimMandrake/GimmeSomeSlack/Source/GimmeSomeSlackMod.cs
