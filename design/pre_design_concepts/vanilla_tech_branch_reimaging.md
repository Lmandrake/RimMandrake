# vanilla tech branch re-imaging

- **Name:** vanilla tech branch re-imaging
- **Kind:** new mod
- **Gets:** a dedicated re-imaging of the whole vanilla tech branch, including larger and clearer charge bars on re-imaged batteries such as the Scrapper battery, kept apart from Gimme Some Slack
- **Added:** 2026-12-25
- **From ticket:** RIMMANDRAKE_HIS_WORDS_OF_2_20_PM_PST_2026_12
- **Code:** none for the standalone vanilla-tech-branch re-imaging mod (checked 2026-12-25; `src/RimMandrake/GimmeSomeSlack/Source/Core/BatteryGauge.cs` holds only the existing per-look battery charge bar drawing inside Gimme Some Slack)
- **Last offered:** never
- **His answer:** none yet

## What the user said

2026-12-15, 2:20 PM PST (`infrastructure/state/ledger/events/OWNER.jsonl`, `RIMMANDRAKE_HIS_WORDS_OF_2_20_PM_PST_2026_12`, `tsn=1797373268101232097`):

> "The foam 1-In-6 test may need to be moved to a stochastic one In which 1-In-6 Is deemed acceptable. Yes, the scrapper battery charge bar Is far too small. Defer that until we work on the re-Imaging for the whole vanilla tech branch, ok? That's a different mod, not a bar here. Show me the lamp pictures here."

## Context from the source ticket

- Source ticket `RIMMANDRAKE_HIS_WORDS_OF_2_20_PM_PST_2026_12` recorded three acts from the 2026-12-15 2:20 PM PST sitting:
  1. Ignition foam check moved to a stochastic X-in-Y check where 1 failure in 6 is acceptable (`3ed782466af`, `design/concepts/Ignition/version/test_table.json`).
  2. The Scrapper battery charge bar is far too small, deferred to the re-imaging of the whole vanilla tech branch as a different mod, not a bar of Gimme Some Slack (this concept page; struck from Gimme Some Slack's open faults).
  3. The standing lamp cord call (answered and closed on `RIMMANDRAKE_TWO_CALLS_FOR_HIM_FROM_THE_GSS_WALK_FAULTS`).
- Existing battery gauge code in Gimme Some Slack: `src/RimMandrake/GimmeSomeSlack/Source/Core/BatteryGauge.cs` and `src/RimMandrake/GimmeSomeSlack/Source/SelfTest/BatteryGaugeChecks.cs`.
- Gimme Some Slack's open faults do not carry the Scrapper battery charge bar (verified 2026-12-25 against `RIMMANDRAKE_GIMME_SOME_SLACK_FIX_BY_CAUSE_THE_31_DEFECTS` and `design/concepts/GimmeSomeSlack/version/`).

## Open for the design talk

- Scope of the vanilla tech branch re-imaging mod (which vanilla buildings and tech tiers it replaces or restyles across the four looks).
- Redesign of the Scrapper battery (and sibling battery looks) so the charge bar reads clearly at normal play zoom.
