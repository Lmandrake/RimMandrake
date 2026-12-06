# FlowWorks 0.2.0: the one bundle for the Stage 3 builder

Made by hand on 2026-12-05 by RIMMANDRAKE_PREPARE_FLOWWORKS_BY_HAND_BEFORE_IT_ADVANCES, on the owner's order of
2026-12-05 (no pipeline thrashing on old tickets). Each ticket below was read against the code of 2026-12-05. A
ticket that is not on this page is NOT ON PATH for 0.2.0. The class of each ticket is on `readiness.md` beside this
page. One builder run holds this bundle from the first build card to its last card.

The bars are the locked list in `VERSION.json` (`bars_new`, 24) and `locked_bars.json`. This page does not add or move
a bar. It names the open tickets that the bars and the `work_no_bar` list already carry, so that the builder closes
each ticket with its build commit and no second run reads it again.

## Build work that a bar decides

| Ticket | Bar or work line | Reading on 2026-12-05 |
| --- | --- | --- |
| `RIMMANDRAKE_BUILD_FLOWWORKS_THIN_FILM_WETTING_FOR_ZERO_TWO` | `canal_film_crops_drink`, `pour_spreads_inspect_tells`, `swale_soaks_and_enriches` | Not built. The film carries the wetness of `RIMMANDRAKE_DESIGN_SPILLED_WATER_WET_GROUND_ONE_STATE` (scope page line 233 marks it IN). Close the design ticket with the film's build commit. |
| `RIMMANDRAKE_ANIMATE_POUR_SPILL_SHEET_ARRIVES_ALL_AT_ONCE` | `pour_spreads_inspect_tells` | Not built. |
| `RIMMANDRAKE_SHOW_TANK_FILL_LEVEL_AND_LIQUID_COLOUR_ON_ITS_SIDE` | `tank_side_shows_fill_and_liquid` | Not built. |
| `RIMMANDRAKE_BUILD_BLACK_RAIN_FILLS_MOATS_TANKS_STAY_DRY` | `rain_fills_open_moat_and_tank` | Not built. |
| `RIMMANDRAKE_BUILD_FLOWWORKS_FOUNTAIN_LOOP_ART_FOR_ZERO_TWO` | `fountain_runs_and_returns`, `fountain_liquid_reads_by_motion` | Not built. The art picks are in `next_version/fountain_*_2026-11-30.md`. |
| `RIMMANDRAKE_DESIGN_FLOWWORKS_DIG_INTERFACE_CONSOLIDATION` | `dig_fill_repair_in_one_place` | The design is the locked bar (scope page line 278, IN). Close the ticket with the bar's build commit. |
| `RIMMANDRAKE_REFUSE_PITS_IN_LOOSE_GROUND_EVEN_BY_BRIDGE` | with `dig_fill_repair_in_one_place` | Scope page line 121: carry the loose-ground refusal and the original-ground label into the dig interface. Today only the Designator and the WorkGiver call `DigRefusal`; the bridge part is not verified. |
| `GRAVSHIP_LOCKED_FIX_ENGINE_TURNS_THEM_ANYWAY` | `works_on_approved_footprints` | Scope page line 203: IN, the FlowWorks part only. |
| `RIMMANDRAKE_REDRAW_FLOWWORKS_FOUR_PLACEHOLDER_ARTS_FOR_ZERO_TWO` | art lines of `VERSION.json` `art` | Art runs on its own schedule through `art install`. |
| `RIMMANDRAKE_REDRAW_FORD_STONES_TILEABLE_CROSSFADE_GHOSTS_STONES` | art | As above. |

## Work with no bar (`VERSION.json` `work_no_bar`)

| Ticket | Reading on 2026-12-05 |
| --- | --- |
| `DROWNING_ESCAPE_FIX_READS_DECK_ABOVE` | Still true: `RM_PitFillEffects.cs:237` `ExitInReach` reads `RM_SuperdeepTrap.StepDepthAt`, the deck's walking height. |
| `INDUSTRIAL_RUINS_FIX_HIDDEN_EH_DEPENDENCY` | Still true: `RM_LiquidWorksScatter.xml` lines 14, 40, 66 and 91 carry `MayRequire="mandrake.rm.environmentalhazards"`. |
| `REFUSED_HANDOVER_DRAIN_FIX_PUDDLE_OVERSTAYS` | Still true: `RM_MapComponent_Sheet.cs:1112` `HandOverTakenCells` leaves the refused remainder. Build it with the film. |
| `RIMMANDRAKE_PIN_FLOWWORKS_FOUR_UNWATCHED_LAWS_FOR_ZERO_TWO` | Not built. |
| `EXCAVATION_COMPONENT_DIAGNOSE_TICK_SPIKES` | Not measured. It needs a live reading. Take it in the live pass. |
| `RIMMANDRAKE_FIX_FLOWWORKS_SWIM_COPY_FOR_ONE_SEVEN` | Still true: `RM_Swim.cs:1047-1050` holds `new NativeArray<ushort>(g.block.cells, Allocator.Persistent)`. `About.xml` lists 1.6 only. |
| `RIMMANDRAKE_RESTORE_FLOWWORKS_PIT_PROOF_SETTINGS_FOUR_NEW_LEAKS` | Still true. With its BASELINE lines removed, `proof_restore_check.py` reads rc=1, new=4 (`RM_NorthstarProofs.cs:1177`, `pawn_in_liquid_matrix.py:471` and `:480`, `stepped_pit_stage.py:134`). |
| `RIMMANDRAKE_LAND_FLOWWORKS_DIRTY_SCAN_HOUR_17_WHEN_IT_ADVANCES` and `RIMMANDRAKE_READ_OUTSIDE_REVIEW_CODE_1A2EAEEF528C` | The pair changes northstar scene scripts. Land the pair before the live pass. |
| `RIMMANDRAKE_READ_FIX_EEA60B2D96_WITH_FRESH_EYES` | One fresh read, owed when FlowWorks advances. |

## Live-pass work (Stage 6)

| Ticket | Reading on 2026-12-05 |
| --- | --- |
| `RIMMANDRAKE_PROVE_FLOWWORKS_NINE_LIVE_ROWS_OWED_ONE_VISIT` | Nine 0.1.0-era live rows. Fold each one that a locked bar still needs into a dense scene of `live_plan.md`. Drop each other one with its reason. |
| `RIMMANDRAKE_REPAIR_FLOWWORKS_HARNESS_SEVEN_RED_OR_BLIND_ROWS` | Its rows E6, S5 and S3 run in `core_live_rows`, which the `testq` chain of `sc_canal_fire` runs. Each row is a harness repair or a site class. |

## Steps that the builder owes the pipeline

1. After each fix: only the checks that the fix touches run again. The measured cost of a typical fix is on
   `readiness.md` (the replay of 70 FlowWorks commits).
2. Declare the C# reach in `exercises.json` of each scene that declares none: the 11 new scenes as you write them,
   and the 14 old scenes on `readiness.md`. A live check with no C# declared runs again on every C# change.
3. Write `version/live_plan.md` after the offline tests are green. Group the 22 single-bar scenes into dense
   scenes. `live_plan.py draft FlowWorks` writes the frame. `live_plan.py check FlowWorks` reads it.
4. When the last build commit of Stage 3 lands and before the blind exit, run the certificate as one named full
   pass: `python3 src/RimMandrake/rimflow/maturation.py certificate FlowWorks --run --all "RIMMANDRAKE_STAMP_CERTIFICATE_WITH_PRODUCTION_CODE_NOT_ONLY_READS: a C# SelfTest decider's stamp misses production changes"`.
   Until that ticket is fixed, the certificate's normal `--run` keeps a stale PASS on 38 C#-suite deciders and on
   47 Python deciders that declare no production code.
5. Record `red-seen` for each edited decider (four are owed now: `PY_FLOWWORKS_PIT_DRAW_CENSUS`,
   `PY_FLOWWORKS_SHEET_DROWN_MESSAGE`, `PY_HOSE_PORTS`, `PY_SWIM_SHORE_REACH`).
6. Run the live pass on a game whose Mods folder holds the whole small list. On 2026-12-05, Steve1 and Steve2 lack
   `vanillaexpanded.vchemfuele`, `dubwise.dubsbadhygiene.lite` and `toastyman.moreritualseats`.
7. The raid bar `raiders_find_their_own_way` stays UNRUN while raid tests are paused (`raid_pause.py show`).
