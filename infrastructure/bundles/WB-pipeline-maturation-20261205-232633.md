# WB-pipeline-maturation-20261205-232633 (pipeline:maturation)

State: DONE, 1 of 1 member.

- `RIMMANDRAKE_NARROW_SLACK_CHECKS_TO_CSHARP_MEMBERS_TOOLTIP_RERUNS_ALL`: REAL, fixed and closed at 50a5935c20 (with
  a1ea312e0a, 7b79f84a31). GSS exercises.json declares C# by parts (narrow_exercises.py); the relation's part-words cache
  is shared by declaration (35 s for the GSS table). Acceptance: src/RimMandrake/GimmeSomeSlack/selftest_gss_exercises_narrowed.py
  4/4, red 2/4 on the old declarations. Evidence: design/specs/2026-11-21-rerun-only-related/evidence/gss_030_narrowed_plants.out.json.
  Fresh read of 50a5935c20 done (one test gap, repaired by the reader at 32e01009c5).
