# Graffiti 0.1.0 pipeline readiness

Read 2026-12-08 between 2:10 PM and 3:05 PM PST against origin/main `55e2b338c85` to `a79da69385`, by the BENCH helper of
item `RIMMANDRAKE_WRITE_READINESS_LISTS_FOR_ADVANCING_MODS_BEFORE_REOPEN` (Opus session on the Work Desktop; reruns on
Archmagi; no model tokens, no build, no deploy, no game). It replaces the reading of 2026-12-05 4:30 PM PST (git holds
it). Graffiti 0.1.0 has since **passed** (`stage_record.json` stage `passed`, 2026-12-06 11:45 PM). The mod is OFF by
pipe (act `ct_000781`, "Game content work is paused in full").

## Verdict

**READY** (2026-12-08 3:05 PM PST). No row reads BLOCKS and every component was looked at. Everything that read red at
the start of this reading was bookkeeping. Two zero-token acts cleared it, both landed at `fa9c475ad27`:

1. `maturation.py certificate Graffiti --run` reran 11 offline tests (18 s), all green.
2. `maturation.py red-seen Graffiti T_SETTINGS_SCREENS --patch <the stored patch>` recorded the red proof again. It used
   the same planted fault as the proof of 2026-12-06 05:05Z (the stored patch still applied), and the run went red
   under the fault: "866/867 ok".

The certificate reads **OK** (7 bars). No real defect was found on current bytes. Three judge briefs on the later path (`live_game`, `repaired_check`, `walk_brief`) still read CALIBRATED with "a calibration is due": a rerun does not clear that, and it is RARE (row below), not a block. 

One trap, measured in this reading: the first rerun read `T_V1_LIVE_VERDICTS` FAIL ("the sigil's halo frame ... has no
texture") because the clone was slim and held no PNGs. With the mod's textures checked out it reads PASS.

The next step is not a pipeline step: "he reviews the scope of the next version" (`maturation.py next Graffiti`).

## Why this reading differs from the READY of 2026-12-05

| What read not green | Its input that changed | Commit | Class |
| --- | --- | --- | --- |
| `T_SETTINGS_SCREENS` red proof void, and its stamp stale | `src/RimMandrake/Utils/selftest_settings_screens.py`, the shared settings test, edited by Pyrelands work | `74758fafc0` (Pyrelands 0.3.0 Stage 3, 2026-12-06) | BOOKKEEPING: another mod's edit of a shared test; proof re-recorded with the stored patch |
| `T_FUZZ`, `T_PLAY_ZOOM`, `T_SPREE_SURPRISE`, `T_WEATHER_OFFLINE`, `T_MSG_COUNTERS_RESET`, `T_UGLINESS_OFFLINE`, `T_V1_LIVE_VERDICTS` stale; `T_STATIC_ARGS_BIND`, `T_FIGHT_GIVER_SITE`, `T_STING_OFFLINE` unstamped | Graffiti's own visit-1 and visit-2 repairs (`eb541a2734`, `4de049a8a6`, `5e0e9da733`, `2f288f5823`, `cb829b558a` and others, all 2026-12-06), which landed before the pass | those commits | BOOKKEEPING on current bytes (rerun green), but a pipeline event worth naming: the version passed while these offline stamps were of an older build; nobody reran them after the repairs |
| Blind challenge and Walk brief cards "reopened by a later change" (completions `4da738d1112a`, `060bd716d350`) | the cards' exit reads, which include `design/concepts/Graffiti/version/test_table.json` | `09bcfa7cab` ("testq blocks written for FlowWorks and Graffiti", pipeline, 2026-12-06) is the only commit since the completions that touches those reads (git log over `report_cards.exit_reads`); `fa9c475ad27` of this reading rewrote the same table | BOOKKEEPING: pipeline writes into the mod's table |

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Owner hold, pipe, advancing | OFF by pipe, act `ct_000781`, his pause; in `mod_pipeline.advancing`. | Not a ticket: his pause. |
| Offline certificate | Before: REFUSED 4 of 7. After `--run` and the red proof: OK. Read again on origin/main `a79da69385`: OK. | Looked. Green. |
| Report cards | Offline build complete; In-game acceptance complete; Blind and Walk brief open (above). `mod_built`: BUILT (47 built). | Looked. Bookkeeping. |
| Code review status | `check` on `AutoCleanProtection.cs`: exit 3, "locked bars green 34 of 47, UNRUN 13": in-game bars whose PASS the check does not count from the passed visit. | Looked. Not a gate: the version passed. |
| Walk stage | `RIMMANDRAKE_FIX_OR_FILE_WALK_STAGE_PY_REFUSES_A_GAME` (open): walk_stage.py refuses a game under the pipe-off walk hold. | NOT ON PATH: his walk of 0.1.0 is done. Read again before a walk of the next version. |
| Next version | Scope review is his act. | NOT ON PATH for the pipeline now. |

Open items read (22 name or title matches): next-version and series items (`GRAFFITI_STARWARS_RESKIN_NOT_ONE_TERRAN_TAG`,
`SACRED_GRAFFITI_FINISH_NINE_GODS_WAIT_TURN`, `LUMINOUS_GRAFFITI_BUILD_SHIMMER_THAT_STAYS`, `GRAFFITIIMPERIAL_DESIGN_FIRST_TOUCH`),
mod findings for the next version (`RIMMANDRAKE_REDRAW_GRAFFITI_FOUR_MARKS_LOST_AT_PLAY_ZOOM`,
`RIMMANDRAKE_TRACE_GRAFFITI_CRIMSON_SMEAR_UNDER_PAINTED_MARKS`, `RIMMANDRAKE_REFUSE_HIDDEN_FACE_PAINT_ORDER_OUTLIVED_ITS_WALL`,
`RIMMANDRAKE_REPAIR_GRAFFITI_PASS_TWO_ORDERS_AND_LEFTOVER_STATE`, `RIMMANDRAKE_PROVE_GRAFFITI_MARKS_RELOAD_AFTER_IDEO_LOST`),
Conductor acts, and the walk_stage item above. None is a pipeline fault on this route: NOT ON PATH.

The pipeline flaw that let the stamps go stale while the mod was parked is filed as `RIMMANDRAKE_RESTAMP_PARKED_MOD_CERTIFICATES_AFTER_PIPELINE_EDITS` (filed 3:08 PM PST, landed with this list).
