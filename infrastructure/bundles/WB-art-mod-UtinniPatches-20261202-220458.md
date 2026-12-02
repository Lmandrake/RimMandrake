# Work bundle WB-art-mod-UtinniPatches-20261202-220458 (art:mod:UtinniPatches)

Host SteveDesktop, seat BENCH. Evidence and candidates: `/mnt/d/ClaudeWork/rimmandrake/scratch/wb_utinni_facings/`.

## Intake (step 1)

| ticket | class | evidence |
|---|---|---|
| RIMMANDRAKE_RESCALE_HARVESTER_FACINGS_TALLER_FROM_BEHIND | REAL | repo pictures unchanged since 2f7aa2d84a (2026-11-02); `truth()` FLAG d_north 1.667, feet +0.217 |
| RIMMANDRAKE_RESEAT_BULWARK_NORTH_SEVEN_PERCENT_HOP | REAL | `truth()` FLAG feet +0.070 |
| RIMMANDRAKE_RESEAT_PROWLER_NORTH_JUST_PAST_TOLERANCE | REAL | `truth()` FLAG feet +0.043 |

One group: one cause (facing truth of three NightHorrors pictures), same tool. No owner keep mark on any of the
nine pictures (`art.py status`). No flier (`flier_guard`). Shapes recorded with a host-independent outcome check
(`truth()` on the repo files, plan insect); each seen red rc=1 before the fix.

The filed acceptance test calls `lint()`, which needs a DefDump capture. SteveDesktop has none; Archmagi has one.
The outcome check uses the same `judge()` and `feet_offsets()` through `truth()`.

## Outcome

| ticket | outcome | commit |
|---|---|---|
| RIMMANDRAKE_RESCALE_HARVESTER_FACINGS_TALLER_FROM_BEHIND | closed: S and N seated on east's row, tail kept, north body ground row recorded | 9f5945d963 |
| RIMMANDRAKE_RESEAT_BULWARK_NORTH_SEVEN_PERCENT_HOP | closed: every facing on one feet row; stray mark removed (polish 35c1c5334d) | 9f5945d963 |
| RIMMANDRAKE_RESEAT_PROWLER_NORTH_JUST_PAST_TOLERANCE | closed: north seated on east's row | 9f5945d963 |

- Tool fix without a ticket (f4cf1f03f8, tests red first): `reseat`/`drop` clamp on the any-alpha bbox (the Bulwark
  north lost 3 thin top rows); `ratios()` reads an annotated picture's height to its ground row.
- The tool's own Harvester fix (a common 0.65 shrink of S and N) was wrong: three judges hold that the north's extra
  height is the tail lying back toward the camera. A capped tail and a squashed tail were both refused.
- Fresh reader of f4cf1f03f8: no fault in the change; it repaired an older roster() gap (4a4f79ecb2) and flagged the file.
- Filed: RIMMANDRAKE_REDRAW_NIGHT_HORRORS_PAINTERLY_WITHOUT_KEYLINES (flat cel art with keylines, B1/B1a).
- UNRUN: the filed `lint()` acceptance test needs a DefDump capture (none on SteveDesktop) and a deploy.
