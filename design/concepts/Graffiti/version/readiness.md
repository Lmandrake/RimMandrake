# Graffiti 0.1.0 pipeline readiness

Read 2026-12-09 between 12:58 PM and 2:45 PM PST against origin/main `bdc6c07ed5` to `a09b7f28fb`, by the BENCH helper
of item `RIMMANDRAKE_REREAD_READINESS_LISTS_BEFORE_GAME_CONTENT_REOPENS` (Opus session on SteveDesktop, in a full clone
with media; the readings spend no model tokens; no build, no deploy, no game). It replaces the reading of 2026-12-08
3:05 PM PST (git holds it). Graffiti 0.1.0 has **passed** (`stage_record.json` stage `passed`, 2026-12-06 11:45 PM). The
mod is OFF by pipe (act `ct_000781`, "Game content work is paused in full").

## Verdict

**READY** (2026-12-09 2:45 PM PST). No row reads BLOCKS and every component was looked at. Nothing read red at the start
of this reading: the certificate reads **OK** (7 bars) with no rerun, and no Graffiti decider changed since the reading
of 2026-12-08. The three judge briefs that read "a calibration is due" yesterday were recalibrated today and read
CALIBRATED with none due.

The next step is not a pipeline step: "he reviews the scope of the next version" (`maturation.py next Graffiti`). The
act that lets the mod's pipeline work start again is the Conductor's or his: lift the game content pause on his word
(`./pipe on Graffiti --why "<reason>"`).

## Why this reading differs from the READY of 2026-12-08

| What read not green | Its input that changed | Commit | Class |
| --- | --- | --- | --- |
| nothing on the certificate | none of its deciders' reads changed (`maturation.py certificate Graffiti`: OK in the slim clone and in the full clone) | none | — |
| Judge briefs `live_game`, `repaired_check`, `walk_brief` "a calibration is due" (yesterday) | recalibrated by the dispatch | `04b2ebb692`, `e4a89e7b71`, `6ad77857e5` (12:12 to 12:21 PM PST) | CLEARED: all eight briefs CALIBRATED, none due |
| The tick's zero-token restamp of a parked mod never ran (found on Ignition, WreckedMachines, FlowWorks and Pyrelands today) | `maturation_dispatch._tick`: the pause gate withheld it, because `pipeline_pause.state` reads `pipe off <Mod>` as the mod's pause | `39a3e04ae9` (2026-12-08) | PIPELINE DEFECT, fixed in this list's landing (selftest red before, green after). Not on Graffiti's route: its stamps are green. |

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Owner hold, pipe, pause | OFF by pipe, act `ct_000781`, his pause; `pipeline_pause.state` reads the same switch as PIPELINE PAUSED. No owner hold. | Not a ticket: his pause. |
| Offline certificate | OK, 7 bars, at the start and on the tip. | Looked. Green. |
| Report cards | Offline build complete; In-game acceptance complete; Blind challenge and Walk brief open, "completed on 4da738d1112a / 060bd716d350, and a change since touches what its exit reads" (pipeline writes into `test_table.json`, as in yesterday's reading). `mod_built`: BUILT (47 built). | Looked. Bookkeeping. |
| Live card | `report_cards.py live-gate`: OPEN. | Looked. |
| Dispatch tick | Its reading lives on Archmagi; from SteveDesktop `reading.json` is absent and ssh to Archmagi is refused (publickey). Alive by the ledger: DISPATCHER notes and judge calibration commits today up to 12:42 PM PST. A dry tick here reads Graffiti as held, no launch. | Looked through the ledger and a dry tick. |
| Judge calibration | all eight briefs CALIBRATED, none due. | Looked. Green. |
| Walk stage | `RIMMANDRAKE_FIX_OR_FILE_WALK_STAGE_PY_REFUSES_A_GAME` reads done on the ledger. | Looked. |
| Next version | Scope review is his act. | NOT ON PATH for the pipeline now. |

Open items read (14 name or title matches that are not built or validated): next-version and series items
(`GRAFFITI_IMPERIAL_FIRST_SCRIPT_1`, `GRAFFITI_PUNK_ART_REVIEW_1`), mod findings for the next version
(`RIMMANDRAKE_REDRAW_GRAFFITI_FOUR_MARKS_LOST_AT_PLAY_ZOOM`, `RIMMANDRAKE_TRACE_GRAFFITI_CRIMSON_SMEAR_UNDER_PAINTED_MARKS`,
`RIMMANDRAKE_PROVE_GRAFFITI_MARKS_RELOAD_AFTER_IDEO_LOST`, `RIMMANDRAKE_PAINT_GRAFFITI_ROOFED_TWIN_RANDOM_ENEMY_WONT_DO`,
`GRAFFITI_SUITE_DIAGNOSE_QUIET_KILLS`), the long-play cut item (`RIMMANDRAKE_APPLY_LONG_PLAY_CUTS_GRAFFITI_AND_SLACK_LOCKED`,
Graffiti half done at `3afa74a53a`) and Conductor acts. None is a pipeline fault on this route: NOT ON PATH. Pipeline
items read for every mod: `RIMMANDRAKE_FIND_SIX_RUNS_SHARED_ONE_PYRELANDS_CLONE` RARE (one sighting, 2026-11-21);
`RIMMANDRAKE_FIX_ROUTER_REFUSES_ORDERED_READ_ON_OFF_MOD` NOT ON PATH after `pipe on`.
