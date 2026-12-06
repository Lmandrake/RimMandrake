jawa/static_call reads args='' as ZERO arguments ('No public static X with 0 params'), and a non-empty string is split on '|' and passed untrimmed. A probe declared X(string args) therefore needs args of at least one character: Graffiti's validation._static sends ' ' (measured on Steve2 2026-12-05: '' refused, ' ' answered). An offline fake bridge that accepts any args hides this; selftest_graffiti_static_args.py models the companion's arity rule.
item: RIMMANDRAKE_LIFT_GRAFFITI_HOLD_AND_START_ITS_BUNDLE_WHEN_PREP_LANDS
home: skills/rimbridge/SKILL.md
