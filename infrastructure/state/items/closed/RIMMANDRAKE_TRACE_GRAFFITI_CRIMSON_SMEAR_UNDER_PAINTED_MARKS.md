# RIMMANDRAKE_TRACE_GRAFFITI_CRIMSON_SMEAR_UNDER_PAINTED_MARKS

## spec

Graffiti 0.1.0, in-game visit 2 (`design/concepts/Graffiti/version/in_game/visit_2/SUMMARY.md`, "Not seen by any check"):
on the walk save's gallery (GRAFFITI_0.1.0_WALK_REBUILT_20261206_104002, ArchBig), at about 38 px per cell, a crimson
smear sat under each lower-row mark. On the staged gallery at 64 px (`stage_gallery_look.py`, marks with no painter, so no
craft) no smear shows. The walk save's marks were painted by hands. Find what draws the smear. Candidates in
`Filth_Mark.Print` (not told apart offline): the CraftLook mud of a maker's craft, the `RM_GraffitiStage.smearOver` path,
and a target's head drawn under the art.

## verify

Acceptance test: none, a look is the only reader. On the walk save at about 38 px and at 64 px per cell, the smear is
either explained (what draws it and why that is right for the mark) or gone on a fix whose before/after look shows it.
A fix is a mod fix: test first, then one fresh reader.

## criteria

- The cause is named from a read of the live game (a state read of the marks under the smear, or a planted toggle).
- If it is a fault, the fix lands with its before/after look; if it is by design, visit 2's `strange.jsonl` row is
  changed from `filed` to `explained` with the cause.

## refs

file: src/RimMandrake/Graffiti/Source/Filth_Mark.cs
file: design/concepts/Graffiti/version/in_game/visit_2/strange.jsonl
