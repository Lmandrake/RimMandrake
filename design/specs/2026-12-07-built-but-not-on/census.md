# Census: capabilities that are built and not switched on

Date: 2026-12-07, 09:40 AM PST. Line: `RIMMANDRAKE_SWITCH_ON_BUILT_CAPABILITIES_LEFT_IN_SHADOW`.
Asked by the user at 9:25 AM PST: "scan for any other capabilities trapped in Shadow mode rather than authorized to function".
Every reading below was taken on this date. Hosts: the live control store and units are on Archmagi (`archmagi-wsl`);
the repo files are the clone at origin/main. Where a number comes from a file, the file is named.

## Result in short

- **Judge refusals (rows 1 to 12).** At the start of this scan twelve of eighteen judge families read UNTESTED, so their
  refusals bound nothing. Two runs found it at the same hour. This run calibrated ten of them by hand (17:44Z to 17:58Z).
  The run `RIMMANDRAKE_KEEP_JUDGE_AUTHORITY_WHEN_A_NEARBY_FILE_CHANGES` (commit `61c0eadce9`, 10:05 AM PST, the Conductor's
  order) calibrated the same ones at 17:52Z to 17:57Z and removed the cause: a row now keeps the status its last run
  earned, and `judge_calibration_watch.py` starts the next calibration after a brief edit. Where the two overlapped, the
  registry rows on origin/main are that run's; this run kept none of its own rows. Reading now (2026-12-07 18:30Z):
  seventeen of eighteen CALIBRATED; `code_review` UNTESTED (row 8).
- **What this run added that the other run did not:** (a) the one defect that made `live_game` refuse into the air on a
  malformed verdict (row 6, repaired in `refusal_contract.check`); (b) the `art_judge_brief` C2 sentence for a diagonal
  facing (row 2); (c) the retirement of the evidence-record shadow of `rimflow close` (row 15); (d) the work router's plan
  log (row 17); (e) the unit `rm-publish-watchdog` classified in `ops_clocks.json` (row 20).
- No control-store setting needed switching: every flag that is off is off by the user's ruling or by design.
- Four leads of the Conductor were false: the six launch names (row 13), `list_dispatch` "shadows its refusals"
  (row 16), the metronome (row 21) and the preflight (row 14, on purpose).
- Not on: `code_review` (waits for the Codex week to reset), `ticket_preflight` (cut back on purpose), the router
  (nothing to refuse; its record starts today), four hand-off writers with no write site (row 18).

## How a row reads

State = what it does now. Record = how often its word differed from the live path, and who was right where readable.
Act = the one act that turns it on. Breaks = what goes wrong if it is on and wrong.

## A. Judge refusals: a refusal binds only when its brief reads CALIBRATED

Rule: `CLAUDE.md` §A fault of form; `refusal_contract.py`: "Only a CALIBRATED brief's verdict, either way, has a
consequence." An UNTESTED family's refusal is stored and shown and sends nothing back.
Reading: `refusal_contract.status(<family>)`, 2026-12-07, after the run of `61c0eadce9`.

Before: UNTESTED were `coverage_judge`, `art_judge_brief`, `scene_look_judge_brief`, `art`, `walk_brief`, `live_game`,
`repaired_check`, `code_review`, `art_eval_first_pass`, `findings_judge_stop`, `operations_alarm_stop`, `rm_judge_stop`.
Cause (measured): each brief file edit reset its row, the briefs named whole code files that change daily, and only
`blind_round` and `code_fix` had a path that calibrated again (the tick, `LOOK_CAL_FAMILIES`). Since: a row keeps its status.

| # | family | state now | what this run measured |
|---|---|---|---|
| 1 | `coverage_judge` | CALIBRATED 17:53Z | this run: 12 cases as planted, 163 s |
| 2 | `art_judge_brief` | CALIBRATED 17:57Z (17 cases), my C2 edit makes it stale | this run's own runs refused case `regress_RM_Vhakk_fb2-r3` (expect pass) twice, on C2: north 190 px against south 230 px (66%). The other run's 17-case run passed it, so the judge is not stable on that case. The case is the user's own acceptance (`infrastructure/state/art_eval/regression.jsonl`: "owner 2026-12-02 accepted the diagonal front/back of Vhakk"). **Repair:** one sentence in C2 of `design/RimMandrake/art_judge_brief.md`: a foreshortened diagonal is not REDO alone. With it the case read pass on this run's run. **The watch recalibrates the family at the new brief; if it reads FAILED it rings** (`REFUSAL_NOTHING_COULD_EVER_PASS`). Undo: `git revert` the commit (this is a looser bar, taken by the Conductor's delegation; lost: a 66% size drop on a diagonal facing is no longer a REDO by itself) |
| 3 | `scene_look_judge_brief` | CALIBRATED 17:57Z | this run: 3 cases, 55 s, after `scratch_clone.py shape . --full` (the first try read "did not run": no crop pictures in a slim clone) |
| 4 | `art` | CALIBRATED 17:52Z | this run: 2 cases, 56 s |
| 5 | `walk_brief` | CALIBRATED 17:52Z | this run: 2 cases, 64 s |
| 6 | `live_game` | CALIBRATED 17:52Z | **A real defect, repaired here.** Three of my four runs failed on case `brim_pit_north_ladder_hidden` (expect refuse) with "malformed judge verdict after re-ask". Cause, from the judge's raw verdict in three probe runs: the refusal cites the picture `evidence/north_rim.png` and the text file `test_table.json`; its `observed` describes the picture; `refusal_contract.check` demanded two shared words with the cited TEXT file and found none. A refusal that cites a picture is malformed about half the time. In production that is `could not look` (the look is voided), not a refusal. Repair in `refusal_contract.check`: a picture among the cited evidence means `observed` may describe it. Test first: `selftest_refusal_contract.py` "picture+text evidence", red on the parent. After: 3 of 3 runs came out as planted |
| 7 | `repaired_check` | CALIBRATED 17:52Z | this run: 2 cases, 56 s |
| 8 | `code_review` | **UNTESTED (not on)** | its check calls the Codex door and exited 4: `VERDICT=LEAVE_LINE` (Codex left 21.0 against line 25 on Archmagi, 18:08Z). A false FAILED row was written by my script and reverted. **Ticket:** `RIMMANDRAKE_CALIBRATE_CODE_REVIEW_BRIEF_AT_ITS_CURRENT_HASH`, waiting until 2026-12-10 (the Codex week resets 2026-12-09 23:37 PST) |
| 9 | `art_eval_first_pass` | CALIBRATED 17:57Z | this run: 0 of 12 the other way; 8 of 12 cases answer "second look" (the row's abstain), so its refusals bind on the 4 decided |
| 10 | `findings_judge_stop` | CALIBRATED 17:57Z | this run: 5 cases, 3 s |
| 11 | `operations_alarm_stop` | CALIBRATED 17:57Z | this run: 5 cases, 6 s |
| 12 | `rm_judge_stop` | CALIBRATED 17:57Z | this run: 5 cases, 5 s |

Always on before: `blind_round`, `code_fix` (the tick), `guiding_prose_reader`, `maturation_advance` (free check),
`set_down_judge` (CALIBRATED by `RIMMANDRAKE_BIND_SET_DOWN_JUDGE_REFUSAL_SO_FIXABLE_WORK_IS_NOT_FILED_AWAY`).

Measured cost of one calibration: 3 to 6 s for a stop-rule family (5 cases), 52 to 176 s for a look or judge family
(2 to 12 cases). Token counts are not recorded in the registry: unmeasured.

## B. Shadows that decide and record, and refuse nothing

| # | capability | what it does when on | state now and the reading | since | shadow record | act to turn on | breaks if wrong while on | decision |
|---|---|---|---|---|---|---|---|---|
| 13 | Six launch names `codex_lane`, `list_dispatch`, `list_effect`, `outside_review_land`, `outside_reviewer_keep`, `quiet_scan` (Conductor lead) | nothing: they are not judges. `FAMILY` in those files is the hand-off writer or the control family name | `refusal_contract.status("<name>")` reads UNTESTED only because the registry has no row for the name (`status()` returns UNTESTED for any unknown name) | n/a | none; no refusal exists | none | none | **False lead.** Not a capability. The reading is misleading: an unknown name should read "no row". Left as a note, not a ticket (no one acts on it) |
| 14 | `ticket_preflight` at the doors `rimflow file`, `claim`, `start`, `detached_helper.launch` | would refuse a ticket whose `## refs` facts fail | prints "PREFLIGHT, warns only". `Shadow.enforce()` is a stub: "Accept the legacy pickup call without enforcing". Record: `~/.local/state/rimmandrake/preflight/runs.jsonl` on Archmagi, 8710 runs 2026-11-15 to 2026-12-07 | 2026-11-12 spec; claim and start retired 2026-12-01 (`84424a737f`) | check `E1` (no spec, verify or criteria prose) failed 4394 times, `E12` (no refs) 1425; about 55% of `file` runs FAIL. The retire commit: "The audit found 0 stops in 853 claims, at least 751 reporting failure." On 12-05 the create door was cut to ask prose only of a ticket on the expensive list (`f91a04b90f`) | would be one edit in `Shadow.finish` | refuses most known work: the opposite of the user's 12-05 principle "Known work is done directly" | **Do not turn on.** It was cut back on purpose. Kept as a diagnostic. No ticket |
| 15 | `evidence_gate.py` (evidence record close predicate) | refuse a close with no green evidence record for the sha | SHADOW since 2026-11-06. `cli._evidence_shadow` still writes `<store>/evidence_shadow.jsonl` on Archmagi: 541 rows to 2026-12-07 12:52Z, 29 in December | 2026-11-06 | gate and predicate differ in 173 of 541 rows (not counting owner closes); in December 5. In all five the gate accepted and the predicate rejected for "no record: no evidence record at this sha" or "no run: no box run on record". The records it wants come from the retired Relentless store, so the predicate cannot be right for a close of today. | edit `cli._close_gate` to call it: not one line, and wrong | refuses every close of an item that is not in the retired store | **Retired in this commit** (`rimflow close` no longer writes the shadow; `evidence_gate.py`, its corpus, its selftest, its calibration row and its pipeline-list rows are deleted). Test first: `selftest_evidence_gate_retired.py` red on the parent, green now; the related close and calibration selftests pass. Undo: `git revert` the commit. No ticket
| 16 | `list_dispatch.py` about line 1440, "the old path while the work bundle shadows its refusals" (Conductor lead) | work bundle refusal stops the item | the code stops the item (`put("stopped"…)` or `stop(...)`) when `bundle_refused` is set. Only the comment says "shadows". The hand-off record of the bundle is live since 17:28Z today | n/a | none | none | none | **Stale comment**, not a shadow. Left: a comment that misleads one reader fails test 1 (§Touching code has a cost) |
| 17 | `work_router.py plan` and the page `ROUTER_NOW.md` (timer `rm-work-router-page`) | would place each ready ticket on a provider and host | "shadow decisions" only; `send` and `withdraw` act. Placement is done by `list_dispatch` and `codex_lane` | 2026-12-01 | no count of plan against actual placement is recorded (`router_sim.py` runs fixtures, not the real queue) | not one act: the router would replace the placement code in `list_dispatch` | wrong placement of every ticket | **Now has a record.** Added in this commit: `work_router.py page` appends each cycle's plan rows with the snapshot time to `RM_ROUTER_PLAN_LOG` (the page unit sets `/mnt/d/ClaudeWork/rimmandrake/router/plan_log.jsonl`; every 5 minutes). Test first: `t_page_keeps_each_cycle_plan_rows_with_their_snapshot_time` red on the parent. Added: `work_router.py agreement`, which joins each launch of today to the last plan row for its item at or before the launch and counts agree, provider differs, machine differs, planned to wait and no plan before (test first: `t_agreement_joins_each_launch_to_the_last_plan_before_it`). **Still owed:** one day of real rows, then read `RM_ROUTER_PLAN_LOG=<the log> work_router.py agreement`. Not switched on: it has no refusal to bind, and its decision would replace the placement code in `list_dispatch`
| 18 | `handoff_record.py` writers (the Conductor switched five live today) | one hand-off form per program result; a live writer drops its old Conductor line when a program takes the record | `handoff_record.py census` on Archmagi: `shadow`: 16 writers. Daily `assess --apply` (first line of `rm-close-check.service`, timer enabled) moves a writer when it has 3 events and no fault. Table start 2026-12-07 11:35Z (6 hours ago) | 2026-12-07 | **11 have a write site and had 0 events:** `account_plan` (Utils/account_end.py:295), `detached_helper` (writes only for a run that ended in a fault: `_shadow_run_end_line` returns None for success and for a returned clone, so 0 events means no failing run since 11:35Z), `dispatcher` and `seat_restart` (`_shadow_escalation`, dispatcher.py:1574, an escalation is rare), `left_open_continue`, `maturation_rescue`, `ops_watch`, `outside_review_lander`, `pager`, `publish_watchdog`, `red_dispatch`. **`overmeasure`:** 2 of 3 events, 2 old lines, 1 record, matched 2, verdict "wait". **4 have no write site in the code:** `hand` (no program by definition), `repairs_told`, `run_end_class` (its line goes out as `detached_helper`), `work_desktop_door`. | `handoff_record.py writer <name> live --why "…"`; one line, `writer <name> shadow` undoes it | a record to the Conductor with no old line: a lost alarm if the router has a gap | **Not switched by hand.** The daily rule decides; 0 of 3 events is no evidence. Finding for `RIMMANDRAKE_MOVE_WRITERS_TO_HANDOFF_FORM_SINGLY` filed as a note on that ticket: 11 writers wait for events; 4 writers must be built |
| 19 | `modledger_backfill.py` (mod ledger in shadow beside the old files) | one append-only ledger per mod replaces about 17 stores | `modledger_readings/` holds ExplosiveKnockback, FlowWorks, GimmeSomeSlack. Spec 2026-11-15 holder-pipeline-fusion | 2026-11-15 | `compare` prints disagreements; the spec's cutover archives old files and redirects every writer at once | not one act | two stores that disagree | **Already ticketed:** `RIMMANDRAKE_CUTOVER_PILOT_MODS_TO_LEDGER_SAME_DAY` (BLOCKED). No new ticket |

## C. Items found by the other words (second pass)

| # | capability | state and reading | decision |
|---|---|---|---|
| 20 | Units: installed and not enabled | Archmagi: 60 timers in `src/RimMandrake/Utils/systemd`, all 60 installed and enabled and active (`systemctl --user list-unit-files`); 4 retired units are masked on purpose (`rm-artisan-now`, `rm-pulse`, `rm-store-ledger-diff`, `rm-whittle-now`). `ops_clocks.py units`: "OK: 139 unit files, 0 problem(s)". `timers_held.json` is `{}`. SteveDesktop: 8 timers enabled, as designed. **But** `ops_clocks.py check` read FAIL: "rm-publish-watchdog: loaded but not classified in ops_clocks.json" | **Repaired in this commit:** `rm-publish-watchdog` added to `clocks` in `ops_clocks.json`. Red reading before: 1 line naming it. Reading after: 0 lines |
| 21 | Metronome phases without `owns` (`remember`, `ring`, `chores`) | they own no old timer. `remember` builds ops memory, `ring` is `dispatcher.py status` (read by the sense deadman), `chores` has no command. `sense`, `raise`, `dispatch` own their clocks | Not shadows of anything that should refuse. No act |
| 22 | `ticket_lane.narrowed` (control store) | a record, read by nothing but the store. Its first row says `onboard_classes.game` "now off, until Dec 2" while the setting reads `on` since 2026-12-06. The second row is `claude_pause.on = true` (the user's word about Steve's account: a limit) | The first row is a stale record. Test 1: nobody acts on it. Left. The second is a limit: left |
| 23 | Hooks in `.claude/hooks` not named in `settings.json` | `bash_gate.py` and `bash_hook_trial.py` (a SteveDesktop speed trial that merges the Bash hooks into one process; it refuses nothing new), `block_owner_doc_wsl_paths.py` (called from the wired `block_hand_edited_sheet.py` and `block_delegated_cards.py`: on) | Not shadows. No act |
| 24 | `could_not_look_lint.py` | armed: `./publish` runs it refusing since 2026-11-19 (`--shadow` is a hand option) | On before |
| 25 | `weak_reading.acted_weak` | the narrow WEAK rule is live since 2026-11-04 (module moved from the retired Relentless wall) | On before |
| 26 | `modcheck/gate.py` | mode default `on`; `shadow` and `off` are env options | On before |
| 27 | Account plan (`account_plan.py pass`) | live; `decision.json` written 09:35 today; `shadow` is a flag on a record that a hand run writes | On before |
| 28 | Test Pilot (`rm-testpilot`) | live: `maturation_dispatch.pilot_launch` for mod stage 6 and `list_dispatch.py:4074` for tickets. `rimflow pilot` is the read-only list | On before |
| 29 | Publish "shadow check" flag (`publish.py:2858`) | no test row sets it now. The planned use is `RIMMANDRAKE_KEY_TEST_RESULTS_BY_COMPLETE_INPUTS_NOT_BYTES_ALONE` ("shadow mode first"), state `proposed`, not built | Nothing to switch. Existing ticket |
| 30 | `filing_gate.at_door` | the program check is live and records refusals; its judge binds when `set_down_judge` reads CALIBRATED (now it does) | On. The other run owns the binding |

## D. Off or advisory on purpose (a limit, a ruling or by design): left as they are

| # | what | reading | the user's word or the design |
|---|---|---|---|
| 31 | `role_schedule.account_pick.act = "recommend"`, `hold = []`, `helper_budget.pacing_attention = false`, token pacing advisory | control store | "Please make token limits advisory at this time everywhere." (the user, 2026-11-02); 2026-11-04 for pacing attention. Account lines are limits |
| 32 | `role_schedule.seats.bench.wake = false`, `recover_dead = false`, `roles_enabled` Designer and DesignerCodex false | control store | the declarations say why: ring wakes would interrupt the user's session; Designer lanes are on demand |
| 33 | art-eval shadow review sheets (`art_eval/shadow.py`) | creature streak 1 of 30, plant 0, machine 0, head 0; none eligible to turn off | the user's card of 2026-10-23: the user turns it off on the evidence |
| 34 | `concept_floor.json` numeric lines, `role_use.py`, `promise_scan.py`, `wrapup.py` subagent end | advisory or report-only | by design (the bar rule: no bar pins a tuning number; the 12-05 principle of direct work). Not binding on purpose |
| 35 | `raid_pause`, `game_work_pause` (now off), `code_review_pause` (now off), `host_work_switch` | control store | the user's holds and pauses: limits, not shadows |

## Untested and not done

- `code_review` calibration: not run (Codex over its leave line). Ticket above, waiting until 2026-12-10.
- The C2 sentence of `art_judge_brief.md`: tested on one case (Vhakk) only. The other 16 cases were not run on the
  edited brief here (this run's clone lacks the art-eval run folders); the watch runs them.
- The refusal store (`RM_REFUSAL_DIR` on Archmagi) was not read: how many refusals each UNTESTED family stored and
  bound nothing is unmeasured.
- Row 18 "who was right" is unmeasured: no writer has had an event since the table start.
- Row 17: the plan log is new and has no rows yet; `agreement` ran on fixture rows only, never on real launches.
- The `rm-work-router-page.service` change (the log path) takes effect only after the unit file is installed on Archmagi
  (`ops_clocks.py install rm-work-router-page --apply --enable`). Done by the line close, see the commit message.
- `selftest_ops_clocks_check.py` and `ops_clocks.py check` read this host's systemd and are red on SteveDesktop for units
  that are folder files not installed here. Host-specific; red before this change. The reading that changed is the
  `check` line for `rm-publish-watchdog` (1 line before, 0 after) on this host.
- `selftest_no_bare_cuts.py` is red on `gemini_worker.py:4345` on the parent too (not touched here).
