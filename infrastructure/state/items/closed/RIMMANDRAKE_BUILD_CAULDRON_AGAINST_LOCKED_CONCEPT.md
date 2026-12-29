# RIMMANDRAKE_BUILD_CAULDRON_AGAINST_LOCKED_CONCEPT

## spec

Take Cauldron 0.1.0 through Maturation preflight against the signed design in `design/concepts/Cauldron/`. Use `sheet.md`, `plan.md`, `scenes.json` and `floor.json` in that folder with the accepted tree. CoverageJudge run `rm-coverage-judge-1796898431` verified all eight repairs and signed the design.

Existing scene implementation items are `CAULDRON_ACCEPTANCE_SCENES_ASSERT_CONTROL_RECOVER` and `RIMMANDRAKE_SCRIPT_CAULDRON_SMALL_WALK_SCENES_NOT_FORTY_HANDS`. The construction dependencies and scene-specific controls are listed in `plan.md`. The current admission authorizes Maturation preflight. Construction depends on advancement through the Maturation controls.

## verify

Use `old-designs:design/concepts/Cauldron/tree.json` at accepted tree hash `591884862d10d9d1bc89f3eeeeced3473cfd9a045818ebfaeae8bae3a1f22de8`. Run `python3 src/RimMandrake/rimflow/concept_tree.py gate design/concepts/Cauldron` and `python3 src/RimMandrake/rimflow/designer_stage.py showcases design/concepts/Cauldron`.

## criteria

The signed tree passes its gate, and the showcase set passes validation. Build and runtime acceptance are tracked by the version's Maturation cards and the outcome checks in `scenes.json`. Runtime acceptance and first-touch certification are pending.

Acceptance test: none, this whole-version item uses the signed design gate at intake and the Maturation card checks for implementation and live acceptance.
