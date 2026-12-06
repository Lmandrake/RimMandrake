# RIMMANDRAKE_SWITCH_OFF_SMOKE_HAZE_SHADOWS_STAY_GEOMETRY

Filed by the Designer at stage 3 of Direct Sun 0.1.0 (run `rm-role-designer-1795885290`, 2026-11-28).

## spec

While the Long Shade's smoke condition runs on a map, `RM_MapComponent_ShadeGrid.Recompute`
(`src/RimMandrake/CreatureBehaviors/Source/RM_MapComponent_ShadeGrid.cs`) multiplies the shadow length per height by
`RM_ShadeHaze.ShadowLengthFactor(map)`: every cast shadow on the map grows longer by a condition. That breaks his ruling
that shade is a pure function of geometry (OWNER:1792410159136516913, "a pure function of geometry, NOT biome") and
bar `one_rule_every_map` of `design/concepts/DirectSun/tree.json`. Ordinary play reaches it: the smoke calendar runs on
every Long Shade map.

The Designer recommends retiring the lengthening; retiring is his or the Conductor window's act. Until that act:

- `smokeHazeEffectsEnabled` in `src/RimMandrake/CreatureBehaviors/Source/RM_CreatureBehaviorsMod.cs` defaults to false,
  in its field and in its Scribe default, and its row is labelled as off pending a ruling.
- With the row off the haze factor reads 1 and the camera heat sound is not muffled (the row gates both today).
- Code and defs stay.

## acceptance test

Seen red on `c846ec75b5` (2026-11-28, exit 1, `smoke haze off as shipped: False`). It passes with exit 0. The same
command is the item's `--effect`:

    python3 -c "import re,sys; s=open('src/RimMandrake/CreatureBehaviors/Source/RM_CreatureBehaviorsMod.cs').read(); ok=bool(re.search(r'public static bool smokeHazeEffectsEnabled = false;',s) and re.search(r'\"smokeHazeEffectsEnabled\", false\)',s)); print('smoke haze off as shipped:', ok); sys.exit(0 if ok else 1)"

The live half is check `C_no_condition_lengthens` of the tree: with the row at its default, the haze factor reads 1
while the smoke condition runs.
