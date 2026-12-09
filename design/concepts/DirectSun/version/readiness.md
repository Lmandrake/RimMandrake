# DirectSun 0.1.0 pipeline readiness

Read 2026-12-09 between 12:58 PM and 2:45 PM PST against origin/main `bdc6c07ed5` to `a09b7f28fb`, by the BENCH helper
of item `RIMMANDRAKE_REREAD_READINESS_LISTS_BEFORE_GAME_CONTENT_REOPENS` (Opus session on SteveDesktop, in a full clone
with media; the readings spend no model tokens; no build, no deploy, no game). It replaces the reading of 2026-12-08
3:05 PM PST (git holds it). DirectSun is in the Offline build (Stage 3, since 2026-12-05 9:19 PM PST). It is OFF by
pipe, act `ct_000681` (his order of 12:05 AM PST 2026-12-06: "the DirectSun build moves to Gemini, so the tick starts
no Claude builder on it").

## Verdict

**READY** (2026-12-09 2:45 PM PST). No row reads BLOCKS and every component was looked at. Nothing went stale: the
certificate reads **OK** (23 bars) with no rerun. The one fault of yesterday's reading is gone: the independent census
`version/build_state.md` landed at `4496c4ff20` (1:07 AM PST, a Codex lane run that did not write the code), and
`mod_built` reads BUILT (39 built, 3 partial). The three judge briefs that read "a calibration is due" yesterday read
CALIBRATED with none due.

The move out of Stage 3 waits on one act that is the Conductor's: `walk_bars_confirmed` refuses, because the bar
`inv_drawn_crown_shadow` is decided in part by his stage-8 look and flagged not runnable. The record's step: "the
Conductor reads those bars' deciders in the test table and passes --steward-confirms; then maturation.py advance
DirectSun --to blind_challenge". Before that, the act that starts the mod is his or the Conductor's: `./pipe on
DirectSun --why "<reason>"` (his Gemini order is met: the build is done). `./pipe why` reads build provider claude.

## Why this reading differs from the READY of 2026-12-08

| What read not green | Its input that changed | Commit | Class |
| --- | --- | --- | --- |
| `mod_built` NOT BUILT (yesterday): `build_state.md` absent | the census page landed | `4496c4ff20` (2026-12-09 1:07 AM PST) | CLEARED: BUILT |
| Judge briefs "a calibration is due" (yesterday) | recalibrated | `04b2ebb692`, `e4a89e7b71`, `6ad77857e5` | CLEARED |
| The tick's zero-token restamp of a parked mod never ran (found on four mods today) | `maturation_dispatch._tick`: the pause gate withheld it, because `pipeline_pause.state` reads `pipe off <Mod>` as the mod's pause | `39a3e04ae9` (2026-12-08) | PIPELINE DEFECT, fixed in this list's landing. Not on DirectSun's route: its stamps are green. |

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Owner hold, pipe, pause | OFF by pipe, act `ct_000681`; `pipeline_pause.state` reads the same switch as PIPELINE PAUSED. No owner hold. `RIMMANDRAKE_DIRECTSUN_IS_OFF_SINCE_HIS_ORDER_OF_2026_12` and `RIMMANDRAKE_SWITCH_ON_DIRECTSUN_WHEN_READINESS_READS_READY` read done on the ledger. | Not a pipeline fault: his order. |
| Offline certificate | OK, 23 bars, at the start and on the tip. | Looked. Green. |
| Offline build card, `mod_built` | Card open, "Offline build has no completion"; `mod_built`: BUILT at `d60143c540` (39 built, 3 partial). Exit tests passing: `order`, `version`, `hold`, `every_bar_has_a_check_that_runs`, `game_side_build`, `mod_built`, `table_version`, `one_round`, `judge_certificate`. | Looked. Green except the steward's confirmation below. |
| Walk-decided bars | `walk_bars_confirmed` refused: `inv_drawn_crown_shadow` (his stage-8 look), not runnable; a steward confirms at the move. | Looked. The Conductor's act at the move, not a fault. |
| Dispatch tick | Its reading lives on Archmagi; from SteveDesktop `reading.json` is absent and ssh to Archmagi is refused (publickey). Alive by the ledger (DISPATCHER notes and calibration commits today up to 12:42 PM PST). Dry tick here: held, no launch. | Looked through the ledger and a dry tick. |
| Judge calibration on the later path | all eight briefs CALIBRATED, none due. | Looked. Green. |
| Live card | `live-gate`: REFUSED, "Blind challenge open". | Looked. Expected at this stage. |
| Mod list, games | `game_lock.py query all`: Steve1, Steve2 FREE. Solar Mirrors must be installed in the game that takes the live pass (2026-12-05 list). | NOT ON PATH for Stage 3. |

Open items read (5 name or title matches that are not built or validated): the old live rows of Direct Sun
(`DIRECT_SUN_LIVE_VERIFY_ANGLE_NOT_BIOME`, live tests that stay human-only), a performance task
(`RIMMANDRAKE_SPREAD_SHADE_GRID_RECOMPUTE_OVER_ITS_INTERVAL`) and design and held-biome items. None is a pipeline fault
on this route: NOT ON PATH. Pipeline items read for every mod: `RIMMANDRAKE_FIND_SIX_RUNS_SHARED_ONE_PYRELANDS_CLONE`
RARE (one sighting, 2026-11-21); `RIMMANDRAKE_FIX_ROUTER_REFUSES_ORDERED_READ_ON_OFF_MOD` NOT ON PATH after `pipe on`.
