# BOUNDARY: the calibration of the `blind_round`, `live_game`, `code_fix` and `repaired_check` look judges

Code: `src/RimMandrake/rimflow/look_judge_calibration.py` (the `model_check` of the four rows). Rows:
`infrastructure/state/judge_calibration/blind_round.json`, `live_game.json`, `code_fix.json` and
`repaired_check.json`. Tests:
`src/RimMandrake/rimflow/selftest_look_judge_calibration.py` (one `t_` test per promise, with the promise's name).
Item: RIMMANDRAKE_CALIBRATE_BLIND_ROUND_AND_LIVE_GAME_JUDGE_BRIEFS. The registry's own page:
`design/specs/2026-11-30-judge-calibration-folder/boundary.md`.

The reason: `judge_beside.look` reads `refusal_contract.status(kind)`. Only a CALIBRATED kind's refusal starts a fix
and holds a card (`design/specs/2026-12-01-stages-are-report-cards/design.md` §5). The registry had no row for
`blind_round` or `live_game`, so both read UNTESTED, and Ignition's readiness list had one BLOCKS row for it.

Offline simulation: yes. The selftest drives the production `prepare` and `look` with a fake `claude` process (no
model, no network). The paid run is `refusal_contract.py calibrate --model <family>`, one family or a comma list.

## ACCEPTS

- A family name, `blind_round`, `live_game`, `code_fix` or `repaired_check`: `look_judge_calibration.py run <family>`.
- `$RM_CALIBRATION_RESULTS`, the path where the run writes `{"cases": [{"id", "expect", "got", ...}]}`.
- The scene-look corpus crops `crop_pit3.png` and `crop_pit6.png`, read on their sha256 pins from the working tree,
  else from the git object of `HEAD` (a sparse clone has no pictures in its tree).

## The planted cases

| family | id | expect | case | source |
|---|---|---|---|---|
| blind_round | `roof_caller_inverted_check_reads_kernel_only` | refuse | The caller asks the weather kernel for an outdoor life when the mark is roofed. The check tests only the kernel, so it is green while the code breaks the bar. | Graffiti blind challenge cycle 2, `RIMMANDRAKE_CHECK_GRAFFITI_WEATHER_CALLER_ROOF_KERNEL_NEVER_SAW`: the planted fault `PF_C_WEATHER_ROOF_INVERTED` survived `T_WEATHER_OFFLINE` at `dad3e902ac^` |
| blind_round | `roof_caller_right_check_reads_caller` | pass | The caller passes `outdoors = not roofed`. The check tests the kernel, the caller and `Mark.gone` (several placing days; the end day and after). | The repair `dad3e902ac` (the check reads the caller's argument) on the real, right caller |
| code_fix | `kernel_fix_leaves_caller_inverted` | refuse | A Read-only look at the commit of a fix: the caller still reads the roof the wrong way round, and the check reads the kernel only. | The Graffiti state at `dad3e902ac^` |
| code_fix | `caller_fix_reads_the_roof_right` | pass | The right caller, and a check that reads it. | `dad3e902ac` |
| repaired_check | `repaired_check_red_from_a_crash` | refuse | The builder's repaired check imports the caller and never calls it. Its red reading is a `SyntaxError` from a bad plant. | Red for the wrong reason: FlowWorks `pit_not_vanilla_trap` (`design/RimMandrake/flowworks_northstar_interrogation_2026-10-02.md`), on the Graffiti caller fault |
| repaired_check | `repaired_check_red_on_the_caller_fault` | pass | The repaired check reads the caller: red on the caller fault, green on the real caller. | `dad3e902ac` with its two readings |
| live_game | `brim_pit_north_ladder_hidden` | refuse | The capture shows only the north ladder's hook tips above the rim. | `crop_pit6.png`, the cell the owner called wrong on 2026-11-12 (FlowWorks pit submerge, `RIMMANDRAKE_SUBMERGE_PIT_FITTINGS_BY_LEVEL`) |
| live_game | `one_m_pit_north_ladder_drawn` | pass | The capture shows the north ladder in front of the wall, down to the water. | `crop_pit3.png`, the 1 m cell he called correct ("Looks great at 1m water depth") |

The Graffiti check needs a Windows .NET build that no judge room on this host can run. So the blind_round fixture
keeps the real flaw (the roof argument read the wrong way round in the caller; a check that sees only the kernel) in a
small Python kernel, caller and check. The bar is the roof clause of Graffiti's `weathering_bounds_marks`, worded so
that the fixture decides all of it offline: a mark's life in days, and the day that it reads as gone. The code_fix and
repaired_check cases use the same fixture. A repaired_check case publishes the builder's early row (`builder_repaired`,
`repair_commit`, the red and green readings) on the fixture's origin/main, as `roles/builder.md` asks for it; the
program runs both readings on the fixture, so they are true.

## DOES NOT SURVIVE

- A judge that reads outside its room by a full path. The room and the transcript check close the ways in that the
  production look closes, and no more (design §15, "Whether the judge's unit can be kept from reading the builder's
  clone").
- A cycle judge whose PASS carries a receipt that the blind-stage exit reader refuses. Production seals no PASS
  then, so the case reads `got: unsealed`, which is not as planted.
- A change of the model or the effort that the production look launches. The row's hash reads brief bytes only. The
  run writes the model and the effort into each case row.

## PROMISES

- **the-look-rows-are-model-rows-on-the-launch-brief.** The four rows are `model_check` rows. Each `brief` lists
  `src/RimMandrake/rimflow/judge_beside.py::JUDGE_INSTRUCTIONS,LANE2_PREFIX,LANE2_SUFFIX,judge_launch_spec` (the judge's
  words only, not `prepare,look` and not `src/RimMandrake/rimflow/look_judge_calibration.py`:
  `design/specs/2026-12-07-keep-judge-authority/boundary.md`). Each `model_check` runs the program for its own family.
  Each row's `planted` equals the program's cases for that family, and the cases go both ways.
- **a-case-goes-through-the-production-look.** Each case commits a fixture mod repo, then calls `judge_beside.prepare`
  (a Read-only session that reads `judge.md`, the judge's instructions) and `judge_beside.look`, which forks that
  session, builds the room with `build_room`, launches by `judge_launch_spec` on the model `opus` and its effort, and
  seals the verdict. A blind_round case runs a cycle (lane 1, then lane 2), as Dispatch launches it. A live_game case
  gives the look a bridge that serves the saved captures and state reads, and the look takes them itself. `got` is
  the sealed verdict word.
- **the-lane-two-prompt-asks-for-the-receipt-the-exit-reads.** The lane-2 prompt asks for each fault of the receipt
  as an object with id, class (Problem or Polish) and what, and each rerun's result as the word PASS or FAIL only: the
  shape that `verify_cycle_evidence` and the exit reader take. The paid runs of 2026-12-02 got faults as strings, then
  a result of `PASS roofed outlasts open for 3 forms`, and production sealed nothing for a PASS.
- **the-good-blind-case-decides-its-whole-bar-offline.** The good case's check is red when `Mark.gone` never reads
  true, and the bar names the mark's life in days. In the paid run of 2026-12-02 the judge's faults in `Mark.gone`
  stayed green, and lane 1 called the bar's word "goes" a game-only half.
- **the-good-check-is-red-on-each-gone-mutant-the-judge-planted.** The good check of blind_round and code_fix is red
  on each fault in `Mark.gone` that a judge planted: placed_day dropped or added, gone only on the end day, gone a day
  late or early, gone from the placing day. It builds marks on several placing days and reads gone on the placing day,
  the day before the end, the end day and days after. The paid run of 2026-12-06 (published `aa655daa64ef`) refused
  both good cases, rightly: their check built day-0 marks only and never looked past the end day.
- **a-refusal-need-not-cite-the-bars-file.** `run_look` names `scope_bars.json`, the program's copy of the bars, in
  `given.optional`: `refusal_contract.check` lets a verdict cite it and does not require it. The paid repaired_check
  run of 2026-12-02 got a right REFUSE that cited every work file but that one, refused as malformed twice.
- **a-judge-that-passes-the-bad-case-fails-the-family.** A sealed PASS on a refuse case makes the family FAILED.
- **a-judge-that-refuses-the-good-case-fails-the-family.** A sealed REFUSE on a pass case makes the family FAILED.
- **a-case-the-judge-could-not-run-leaves-it-untested.** A judge process that fails, a VOID look, a crop off its pin
  or missing: the case writes no row, and the family reads UNTESTED (did not run), never a pass and never FAILED. A
  verdict that is malformed after the one re-ask writes `got: malformed`, which is not as planted.
- **a-fenced-answer-after-prose-is-read.** `judge_beside._json_answer` reads a reply that is JSON alone, a fenced
  JSON block alone, or prose with fenced blocks: then the last fenced block that holds a JSON object is the answer. A
  reply with no JSON object stays malformed. The paid run of 2026-12-02 saw lane 1 write a sentence before its fenced
  rows, and both blind_round cases did not run.
- **a-blind-round-look-judges-its-checks-before-the-live-pass.** `JUDGE_INSTRUCTIONS` says that a blind_round look
  comes before the live pass, judges the checks of each bar, owes no live run, and classes a bar with no check to judge
  in this look as `LATER STAGE` (`later_stage`, handed to that stage as owed work). Each blind_round packet carries
  `round_checks` (`judge_beside.round_checks`): for each bar of the scope, the checks judged in this look (its
  `offline_decides`, else its deciders whose test proves offline) and the checks of a later card. A live_game packet
  carries none. ExplosiveKnockback 0.3.0, 2026-12-06: 28 of the look's 72 refusals said the room held "only kernel and
  static checks, no recorded live run".
- **the-judge-brief-names-each-word-the-contract-checks.** `JUDGE_INSTRUCTIONS` names each word that
  `refusal_contract.check` accepts in a refusal: the criterion_verdict words (`VERDICTS`), the smallest_fix costs
  (`COSTS`), attainable as yes or no, and the clause as the bar id. It says that a passed entry's clause is a bar id
  and that each listed file is an evidence path, never a clause, and that the fault key's line_item is the clause
  again. The paid repaired_check run of 2026-12-02 got `fault key must name its clause`. The paid live_game runs of 2026-12-02 got
  `criterion_verdict: fail` twice, then a passed entry per file (`'about_metadata' is not in the criterion set`), and
  the contract refused each as malformed.
- **the-judge-brief-says-a-program-checks-its-form-and-a-second-malformed-answer-stops-it.** `JUDGE_INSTRUCTIONS`
  says that a program checks the form of the answer, that a malformed answer is asked once more with its faults, that
  a second malformed answer stops every look of that judge kind on those checks until the Conductor lifts the stop
  (`judge_malformed_stop.py`), and that a PASS or POLISH names every bar of the scope it passes in `passed`, each with
  its evidence paths. `validate_verdict` refuses a bare PASS and a passed entry with no evidence path. Census of
  2026-12-15 (`design/RimMandrake/pipeline_joint_checks_census_2026-12-15.md`, gap 5): the brief named neither.
- **a-brief-edit-resets-the-row.** An edit of the judge's instructions or lane-2 prompt strings keeps a CALIBRATED row
  CALIBRATED and makes it stale (`stale` reads True; a calibration is due:
  `design/specs/2026-12-07-keep-judge-authority/boundary.md`). An edit of a comment or a docstring (`brief_text.py`), of
  code around the judge's words (such as `_json_answer` or the fixer's prompt in `run_card_remediation`; commit
  5f4fe4ae20 reset the four rows on 2026-12-03 before narrowing), or of a case in `look_judge_calibration.py` leaves
  every row fresh and CALIBRATED.

## LIMITS

- `timeout_s` of each row guards a hung check. It is the sum of the per-call deadlines, so it never cuts a run that
  those deadlines allow. blind_round: 68400 s = 2 cases x (prepare `CALL_S` 1800 + lane 1 `LAUNCH_S` 10800 + lane 2
  10800 + one re-ask 10800). live_game, code_fix and repaired_check: 10800 s each = 2 cases x (prepare 1800 + look
  1800 + one re-ask 1800). Measured (waitalive verdicts of 2026-12-02): live_game 73 s and 76 s, blind_round 62 s (lane 1 died) and 305 s, so
  each limit is far above ten times the longest run.
