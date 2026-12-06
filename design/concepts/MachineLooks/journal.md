# MachineLooks: journal

This is the mod's memory for the Maturation Pipeline (`design/specs/2026-11-13-maturation-pipeline.md` §5, "The steward and the journal").
The top part, **the mod as it stands**, is rewritten at every stage change and stays under two screens. The
**history** below it is only ever added to.

Machine Looks ("RimMandrake: Machine Looks") entered the pipeline at intake by a Conductor act (item
RIMMANDRAKE_ADMIT_MACHINE_LOOKS_MOD_WITH_FRIDGE_AND_BATTERY, per ruling
RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS), on the decision in
`design/specs/2026-11-20-vanilla-electrical-art-home/design.md`: Gimme Some Slack keeps the electrical installation
(wires, switches, poles, lights); Machine Looks takes the vanilla appliances (battery, heater, cooler, benches, research
benches, turrets, televisions, generators, solar) in the four looks Scrapper, Industrial, Modern and Futuristic. The
owner asked for it on 2026-11-20, 3:30 PM PST (`D:\ClaudeWork\rimmandrake\conductor\gss_walk_20261120_his_words.md`,
Message 2): "Go ahead and commission different looks for the battery at this time for the various styles too, like we
did for the lamp already." The fridge art is folded in on his words of the same evening
(`conversations/2026-11-20-2350-97f0c93f.md` line 116, "your call"); the cold-storage FUNCTION stays parked for
Cuisine/ColdStorage. Admission does not move it past intake.

## The mod as it stands

- **Waiting on:** its switch, which is OFF (act ct_000259, end condition `ready:MachineLooks`), and the Designer's first
  run, which is a hand `role_launch.py run-now` (a never-opened concept is never swept). The readiness list is
  `version/readiness.md` (2026-12-05): NOT READY for a build, because no design is locked; nothing blocks the Designer
  once the switch admits it.
- **Stage now:** Intake, ideas waiting, since 2026-11-23 4:05 AM PST.
- **Mod:** `src/RimMandrake/MachineLooks` (mandrake.rm.machinelooks, namespace RimMandrake.MachineLooks, prefix RM_).
  The folder does not exist yet; the Designer's first build creates it.
- **Design Version:** 0.1.0, open (`version/VERSION.json`). No locked design. The proposed 0.1.0 (battery first, the
  fridge pictures, the kept art) and what waits for a later version: `admission_proposal.md` (a proposal for the
  Designer and the owner, not a lock).
- **Design input:** `design/specs/2026-11-20-vanilla-electrical-art-home/` (`design.md`, `commissions.md`, `art/`;
  written before the pipeline; input, not settled). Kept and candidate art: `kept_art.md`.
  Read first: the top section of `admission_proposal.md` (2026-12-05): the battery's four looks already ship in Gimme
  Some Slack 0.2.0, the Modern north included, and his 2026-12-04 finding puts the charge-indicator re-think here.
- **First-touch Designer item:** RIMMANDRAKE_DESIGN_MACHINE_LOOKS_FIRST_TOUCH_BATTERY_LEADS.
- **Next:** the Conductor admits the Designer (`version/readiness.md` §Verdict names the acts); the Designer's first
  touch is item RIMMANDRAKE_DESIGN_MACHINE_LOOKS_FIRST_TOUCH_BATTERY_LEADS, packet `version/bundle_0_1_0.md`.

## History

### 2026-11-23 4:05 AM PST, admitted to ideas waiting (Intake) (by BENCH)

- 2026-11-23, BENCH: seeded at intake. Measured the same day: no mod folder (`src/RimMandrake/MachineLooks` absent);
  7 battery pictures KEEP in the art store (Scrapper, Industrial, Futuristic east + north; Modern east), the Modern
  battery north REDO three times and owed (RIMMANDRAKE_REDO_MODERN_BATTERY_NORTH_VIEW_FAILED_JUDGE_THRICE); 4 look
  icons KEEP; 13 cold-storage renders of 2026-10-26 in the art store, never judged. Nothing installed in any mod.
  Detail: `kept_art.md`, `admission_proposal.md` §What exists.

### 2026-12-04 6:25 AM PST, his finding at the Gimme Some Slack look on RimWorld 1.7: the battery's charge indicator (by BENCH)

- His words: "Ugh. The new battery art we generated is beautiful, but the battery indicator itself is horrible from the
  vanilla game. We will need to re-think battery indicators, but that is not part of this mod. That goes with the total
  vanilla tech reskin project... whichever mod that landed in."
- What he saw: the vanilla charge bar (a flat yellow rectangle in a grey frame) draws over the new Scrapper battery
  picture and hides most of it. Capture: `design/concepts/MachineLooks/battery_indicator_his_capture_20261204.png`.
- Home: this mod, Machine Looks, holds the reskin of vanilla electrical objects, and the battery leads it. The Designer's
  first touch (RIMMANDRAKE_DESIGN_MACHINE_LOOKS_FIRST_TOUCH_BATTERY_LEADS) takes this as an input: each battery look
  needs a charge indicator of its own that fits the picture. Not Gimme Some Slack work.

### 2026-12-05 6:20 PM PST, readiness read by hand (by BENCH)

- Item RIMMANDRAKE_PREPARE_MACHINELOOKS_BY_HAND_SO_THAT_IT_CAN (the Conductor's brief on the owner's order of
  2026-12-05). Wrote `version/readiness.md` (NOT READY for a build: no locked design; no BLOCKS for the Designer) and
  `version/bundle_0_1_0.md` (the one kept ticket and the corrected inputs for the Designer).
- Corrected the records: the battery looks and the Modern north ship in Gimme Some Slack since 2026-11-24
  (`admission_proposal.md` top section, `kept_art.md`, `version/VERSION.json` caveats); `version/stage_record.json`
  `since` now reads the intake heading.
