# RIMMANDRAKE_ASK_FIREHAWK_EAST_KEPT_CHEST_RISES_ON_UPSTROKE

## question for the owner

The FireHawk's east flight flip-book is flip-book S. He kept it on 2026-11-23 ("Install Firehawk.", after his look at
strip_S_scale.png). His line test of 2026-10-20 ("Those lines should be level, not moving up and down with wing
flaps.") reads MOVING on this one facing:

- The eye line holds: the eye stays within about 1 px in all five frames.
- The chest line does not hold. Frames 1, 3 and 5 are separate drawings. On the upstroke frames 1 and 5, the chest
  underside is 5 to 7 px higher than on frames 2 and 4 (columns x 200 to 220 of the 256 px frame: rows 160/159/156/154
  against 166/164/163/160). The legs rise with the chest. The head and beak do not move.
- FireHawk north and south, and all three facings of Sketto, PekoPeko_f, Uvak, Hawkbat and Hawkbat_j, read LEVEL.

The tool reading and a fresh Opus judge agree:
`infrastructure/state/delegated/2026-12-05/FLIER_FRAMES_AUDIT_BODY_NOT_WING_EXTREMES__lines__r1.json`. Overlays:
`D:\ClaudeWork\rimmandrake\scratch\flier_lines_2026-12-05\final\FireHawk_lines.png` on SteveDesktop.

The choice:
- **Keep S as it is** (the obvious answer: he looked at it and kept it). Then FireHawk east is recorded as an
  exception that he ruled, in the way that `flyer_gate.WHOLE_BODY` records Skinflap. After that, the flip-book gate
  stops holding the FireHawk flip-book back from review sheets, and the plan stops sending FireHawk to tier 2.
- **Rebuild east with the cut-out body lock.** The body comes from master frame 2 of S, and only the wings move. The eyes
  and the look of S stay. This replaces kept frames 1, 3 and 5, and so it is his act.

Evidence against the obvious answer: his own test of 2026-10-20 fails on this facing, and his rule of that day says
"Their bodies should be kept static while the wings flap."

## what is done

- `src/RimMandrake/Utils/art/flyer_cutout_sets/FireHawk.json` east `eyes` now marks the pupil of S's master
  (236.75, 130.75). The old mark was for the frames that S replaced (da1eb9d65c).
- `design/RimMandrake/flyer_regen_plan.json` row RM_FireHawk no longer says `locked` (da1eb9d65c).

Never live-test or capture flight.
