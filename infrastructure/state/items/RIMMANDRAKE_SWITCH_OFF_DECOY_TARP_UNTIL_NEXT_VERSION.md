# RIMMANDRAKE_SWITCH_OFF_DECOY_TARP_UNTIL_NEXT_VERSION

Filed by the Designer at stage 3 of Direct Sun 0.1.0 (run `rm-role-designer-1795885290`, 2026-11-28), under the fate
of an extra (`src/RimMandrake/rimflow/roles/designer.md` section The fate of an extra; owner by card 2026-11-16: next
version, switched off).

## spec

The decoy shade tarp (`RM_DecoyShadeTarp`, `src/RimMandrake/EnvironmentalHazards/Defs/ThingDefs_Buildings/
RM_DecoyShadeTarp.xml`) reads as shade to shade-seekers and cools no one. It is an extra of Direct Sun 0.1.0, not the
sun felt or the shade cast (`design/concepts/DirectSun/plan.md`, "the fate of each built part"). Its code and defs stay.

- `decoyShadeEnabled` in `src/RimMandrake/CreatureBehaviors/Source/RM_CreatureBehaviorsMod.cs` defaults to false, in
  its field and in its Scribe default.
- Its Mod Settings row is labelled as next version ("Decoy shade tarps fool shade-seekers (next version)").
- With the row off, the tarp is not in the build menu, and no shade-seeker reads a decoy (`RM_FalseShade.cs`,
  `RM_ShadeHop.cs` already read the row). The false-shade ambush (`falseShadeAmbushEnabled`) is not part of this item.
- Search the source for what else calls the decoy before the change; decouple any caller that is not the tarp.

## acceptance test

Seen red on `c846ec75b5` (2026-11-28, exit 1, `decoy off as shipped: False`). It passes with exit 0. The same command is
the item's `--effect`:

    python3 -c "import re,sys; s=open('src/RimMandrake/CreatureBehaviors/Source/RM_CreatureBehaviorsMod.cs').read(); ok=bool(re.search(r'public static bool decoyShadeEnabled = false;',s) and re.search(r'\"decoyShadeEnabled\", false\)',s)); print('decoy off as shipped:', ok); sys.exit(0 if ok else 1)"

The live half (scene `sc_settings_each_off` of `design/concepts/DirectSun/scenes.json`): with default settings on a fresh
map the tarp is absent from the build menu (a designator read) and the log is clean; with the row on it is present.
