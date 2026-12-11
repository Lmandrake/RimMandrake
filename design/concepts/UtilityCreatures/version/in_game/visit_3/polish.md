# Polish lines from visit 3 (2026-12-11)

- `src/RimMandrake/UtilityCreatures/Source/` (the command give-up reason; exploration E1, `in_game/visit_3/evidence/explore_run2.json`): a command dropped because the player switched commands off in Mod Settings reads "Last command: Gave up digging: interrupted" (giveUp OtherJob). A reason that names the switch ("commands switched off") would tell the player why. Not a flaw: the command does stop, the gizmo hides, and settings persist through a save and load with no error.
