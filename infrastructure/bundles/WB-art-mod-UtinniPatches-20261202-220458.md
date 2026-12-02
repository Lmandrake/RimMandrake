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

## Fix plan

- Bulwark, Prowler: `facing_scale_lint.py fix --dry-run` (shift only: Bulwark seats every facing on row 0.968
  because its north fills the canvas; Prowler north moves up 22 px).
- Harvester: the tool proposed a common 0.65 shrink of S and N. That would shrink the creature by a third when it
  turns south. Its north instead carries a downward tail spike below an outline identical to south's. The fix caps
  the north's tail at row 328 with a rounded outlined end (depth 12 px), then seats S and N on east's row
  (shift only).

## State

- [x] intake, shapes, red run
- [ ] independent art judge (rm-judge)
- [ ] art install, checks green, publish, close
