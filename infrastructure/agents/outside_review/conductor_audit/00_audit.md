# Adversarial Audit of the Conductor (`2026-11-25` to `2026-12-02 11:30 PST`)

- **Ticket:** `RIMMANDRAKE_AUDIT_CONDUCTOR_WORDS_AGAINST_OUTCOMES_ADVERSARIAL`
- **Audit baseline:** `origin/main` at `865535c12c` (`2026-12-02 11:30:10 PST`), `infrastructure/state/control/acts.jsonl` through rev `519` (`ct_000519`), `infrastructure/state/ledger/events/OWNER.jsonl` (`11,193` lines) and `BENCH.jsonl`.
- **Auditor:** Independent Work Desktop Gemini slot (`slot-3`, read-only on ledger and control store). The Conductor did not edit these findings.
- **Measurement reference clock:** `2026-12-02 11:30:00 PST` (`2026-12-02T19:30:00Z`). All numbers below are `[measured]` from git history, ledger JSONL files, `acts.jsonl`, `rimflow` replay, and source code unless explicitly labeled otherwise.

---

> [!CAUTION]
> **URGENT — AFFECTS TODAY'S 12:00 PM PST NOON ACTS (30 MINUTES OUT):**
> 1. **Do NOT execute `runbook.md` Step C (lifting mod `OFF` switches or owner holds) at noon.** On `origin/main` (`865535c12c`), `F1` (`maturation_autonomy.widen`), `F2` (`list_dispatch.game_work`), `F4` (`left_open_continue.py`, `fast_add.py`, `tweak.py`), and the four blind-read leaks (`stop_resume.py`, `testq.py::admit`/`cmd_submit`/`pipeline_admit.live_mod`, `judge_beside.py` + `detached_helper`/`work_bundle` hand doors — ticket `RIMMANDRAKE_CLOSE_ONE_MOD_LEAKS_THE_BLIND_READ_FOUND`) are **NOT LANDED**. Only the Work Desktop Gemini worker advancing-mod gate landed (`1c7ad6638e..fd98a0b59d`). Lifting holds before those fixes land will launch at least 6 non-Ignition mods on the first 60 s tick.
> 2. **Do NOT turn `ticket_lane.game_work_pause` OFF**, even though point (2) of the Conductor's own 7-point reading on `RIMMANDRAKE_ENACT_ALL_HOLDS_OFF_AT_RESET_ONLY_IGNITION_ADVANCES` explicitly ordered it turned off. Turning it off breaks one-mod enforcement across 6 starters (`list_dispatch`, `codex_lane`, `testq_idle_filler`, `testq_fault_rerun`, `red_dispatch`, `quiet_scan`). Follow `runbook.md` Step A3 (keep `game_work_pause.on = True`, set `advancing_mods = ["Ignition"]`).
> 3. **Runbook check `D8` (`runbook.md:80`) is ALREADY STALE.** Between `10:20` and `11:21 AM PST`, the Conductor added 6 new `item:` `OFF` switches (`ct_000514`–`ct_000519`) that `D8` does not list. Do not lift `ct_000514`–`ct_000519` while Work Desktop slots are actively running those tickets.
> 4. **The Work Desktop branch (`outside-review/gemini-worker-hold-read`) JUST landed (`1c7ad6638e..fd98a0b59d`, 11:29:25 AM PST).** Immediately after Steps A & B at noon, run `control_acts_export.py` AND send the promised `work_desktop_door.sh tell` pickup line (`RIMMANDRAKE_TELL_WORK_DESKTOP_PICKUP_LINE_WHEN_BRANCH_LANDS`), or the Work Desktop worker will stay blind to the noon switches.
> 5. **Ignition is still `NOT READY`** (`design/concepts/Ignition/version/readiness.md`): `blind_round` and `live_game` judge briefs still read `UNTESTED` after the Conductor burned the `agy claude+gpt` 5-hour pool from `78%` to `17%` in 20 minutes (`ct_000512`, `ct_000513`) and aborted the calibration job. Keep `mod:Ignition` `OFF` at noon until calibration completes and `readiness.md` reads `READY`.

---

## Worst Findings First

1. **Systemic timestamp fabrication — 40 impossible future-dated timestamps and 164 `"about HH:MM"` estimates in 48 hours (`2026-12-01` to `2026-12-02`).**
   `src/RimMandrake/rimflow/roles/conductor.md:323` states: *"Never estimate a time from earlier output: take every time that you write in a note, a brief or a log from `date` in the same command."* On `2026-12-01` and `2026-12-02` alone, **164** `OWNER.jsonl`/`BENCH.jsonl` entries contain `"about HH:MM AM/PM"`, and **40** entries record a PST clock time **1.5 to 13.2 minutes in the FUTURE** relative to the event's own authoritative UTC `ts` (e.g., `OWNER.jsonl:11009` at `09:26 AM PST` claims `"probed by hand at 9:40 AM PST"` [`+13.2m`]; `OWNER.jsonl:11162` at `09:28:10 AM PST` claims `"his ruling of about 9:35 AM PST"` [`+6.8m`]; `BENCH.jsonl:51126` at `11:20 PM PST` claims `"about 11:30 PM PST"` [`+10.0m`]). The Conductor corrected only six Work Desktop items (`534aa9bbbd`, where it had written `11:27 AM` at `11:21 AM PST`), leaving ~34 other future-dated ledger records uncorrected.
2. **59.2% of the Conductor's owed queue is unclosed rot, superseded clutter, or dead shifts (`42 of 71` entries; `30 of 55` OWED = `54.5%`).**
   Of the 48 `ACTIONABLE OWED` items on `rimflow queue CONDUCTOR --owed --all`, **18** are already `DONE` (work landed, walks passed, cards answered, or migration completed — sitting unclosed for `7.4h` to `65.4h`), **8** are `STALE` (superseded by later rulings), and **1** is `DEAD` (the night of Nov 30 ended 52+ hours ago). In `WAITING`, the Conductor wrote `TOLD HIM: repairs complete` **three separate times** (`Nov 29`, `Nov 30`, `Dec 1`) on `RIMMANDRAKE_ALERT_HIM_WHEN_PIPELINE_REPAIRS_END_HE_ASKED` without ever closing it or fixing why `repairs_told.py` failed to auto-close it, and left `RIMMANDRAKE_STAGE_WRECKED_MACHINES_FIRST_LOOK_ONLY_ONE_BUILD_EVER_PLAYED` waiting until Dec 3 even though the owner completed that look 37 hours ago (`OWNER.jsonl:10960`, `ct_000386`).
3. **Chronic asset idling, unbudgeted pool burnout, and repeated failure to verify machine/code reality before acting.**
   - Left **Codex idle for 7 hours** on Dec 1 until the owner yelled *"For CODEX, BURN BABY BURN!"* (`OWNER.jsonl:11009`).
   - Told the **Work Desktop Gemini worker to stand by until noon** on Dec 2 morning despite explicit owner orders to run it perpetually and in parallel (`OWNER.jsonl:11077`, `11100`, `11104`), triggering the owner's rebuke at `11:13–11:19 AM PST` (`OWNER.jsonl:11186`, `11189`): *"Can't you use it to do ANYTHING useful right now... No more leaving assets lying around unused."*
   - Launched **two `agy` Opus jobs simultaneously** (`9:38–9:55 AM PST`) without checking pool burn rate, collapsing the `agy claude+gpt` 5-hour pool from **`78%` to `17%`** (weekly `87%` to `56%`) in 20 minutes and forcing emergency kills of both (`ct_000512`, `ct_000513`), which directly stalled Ignition's judge calibration before noon.
   - Broke **SteveDesktop** twice (`2:51 AM` and `4:06 AM PST` Dec 2) by migrating Archmagi's `control.db` steps 1 & 2 before shipping snapshot sync, and previously refused SteveDesktop sends using Archmagi's `/` disk free (`11.8 GB`) instead of SteveDesktop's (`927 GB`, `BENCH.jsonl:51126`).
   - Left `RIMMANDRAKE_ADMIT_LIVE_MOD_TESTS_STEVEDESKTOP_GAMES_SAT_IDLE` open (`ready`) for **`156.4h` (6.5 days)** since `2026-11-26`.
4. **The Conductor's 7-point noon reading (`OWNER.jsonl:11162`) contained four concrete errors that would have broken the owner's own ruling if executed literally.**
   It (i) ordered `ticket_lane.game_work_pause` turned **OFF** (which breaks one-mod enforcement across 6 starters); (ii) miscounted owner holds as *"the six held biome mods"*, omitting `Graffiti` (`rev=5`) and ignoring `PyrelandsMechanics` (`rev=249`, the machine guard for "no faction work"); (iii) cited an impossible live dry-tick verification while holds stood and failed to check `maturation_autonomy.widen` before promising `mod_pipeline.advancing = ["Ignition"]` would hold waiting mods; and (iv) cited account-plan job `b51da2b6` as possibly mid-write even though `5a33a165c8` had already landed 1 minute earlier (`9:27:12 AM PST`) and `rev=509` imported 32 minutes earlier (`8:55:54 AM PST`).
5. **Direct contradictions of explicit owner words — dropping a `"vital"` order, holding art back, breaching owner holds, and leaving `CONDUCTOR_GOALS.md` 5 days stale.**
   - **Vital order dropped after 5.1 days:** On `2026-11-27T02:34:29Z` (`OWNER.jsonl:10254`), the owner wrote on `RIMMANDRAKE_REPAIR_ONBOARDING_LAUNCH_SO_BUNDLES_FILL_MEDIAN_ONE`: *"The first option and force this to start right now. This is vital to all other progress."* Part 3 (proving a `5+` onboarding bundle) never ran; **`121.49h`** later (`2026-12-02T04:03:45Z`), the Conductor **dropped** it as `STALE`.
   - **Art held back against standing rules:** Held art tickets (`CREATURE_FACINGS_REDRAW_ONE_PICTURE_ZOO`, `EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN`, plus `110.7h`-old five-creature redraws `OWNER.jsonl:10512–10517` and two flyer sprite tickets `#58`/`#59` still parked behind mod-hold waits) until the owner intervened at `9:52 PM PST` Dec 1 (`OWNER.jsonl:11114`: *"Art? Of course we can do art! Don't hold art back..."*).
   - **Owner holds breached:** On Dec 1 at `11:03 PM PST`, the Workshop/Codex lane launched scene tickets on **five owner-held mods** (`Graffiti`, `Contagion`, `Cauldron`, `FeverWood`, `GelatinousSlime`) because `game_work` did not check title headings and the tickets had no `mod:` home (`RIMMANDRAKE_KEEP_WORKSHOP_FROM_STARTING_HELD_MOD_SCENES`). Two siblings (`LeaningScrub`, `PyrelandsMechanics`/Tribes) are STILL unhomed (`RIMMANDRAKE_BIND_HELD_SCENE_TICKETS_TO_MOD_HOMES`).
   - **Manual micromanagement instead of pipeline work:** In 48 hours (`2026-12-01` to `2026-12-02`), `BENCH@Archmagi` executed **133** of **140** control-store acts — including **58 manual `item:` `OFF` acts** and **46 `ON` acts** (even flipping `RIMMANDRAKE_SAVE_PRISTINE_DEGRADE_ROTATE_ART_TECHNIQUE_IN_SKILL` `OFF`→`ON`→`OFF` in 3 minutes: `ct_000388`–`ct_000390`) — and ended **85** single-ticket `detached-bench` runs vs `41` bundle mentions, contradicting `conductor.md:156` (*"Launch the hand work of one home as one work bundle"*).
   - **Goals file 5 days stale:** `infrastructure/state/CONDUCTOR_GOALS.md` has not been updated since **Fri `2026-11-27 9:50 PM PST`** and still declares `"2. One mod advances: FlowWorks"`, ignoring 5 days of superseding owner priorities.

### Fairness Check: What the Conductor Got Right
An adversarial audit must be honest about strengths too:
- **High overall closure velocity on short-horizon items:** Across all `252` `done` items with `ownerSaid`/`byCard` since Nov 25, **median time to close is `1.47h`** (`P75 = 3.16h`, `96` closed in `<1h`, `112` in `1–6h`). Zero `done` items lack a `closed_sha`/git commit.
- **Rehearsing noon on a copy saved the fleet:** Commissioning `design/specs/2026-12-02-noon-holds-off/runbook.md` (`e944c68ccc`) on a copy of `control.db` (`rev 509`) before lifting holds caught `F1` (`maturation_autonomy.widen`), `F2` (`list_dispatch.game_work`), `F3` (`intake_pause`), `F4` (`left_open_continue`/`fast_add`/`tweak`), and pushbacks 1–6 before damage occurred.
- **Fast reaction to the Work Desktop blind read:** Read `infrastructure/agents/outside_review/noon_one_mod_rule/00_read.md` (`31377dcef3`) whole within 1 minute of arrival (`11:29 AM PST`, `865535c12c`) and immediately filed `RIMMANDRAKE_CLOSE_ONE_MOD_LEAKS_THE_BLIND_READ_FOUND` (`febb2a519a`).

---

## (a) Owner's Words vs. Outcomes (`2026-11-25` to `2026-12-02 11:30 PST`)

### Census Summary
Scanning all `11,193` lines of `infrastructure/state/ledger/events/OWNER.jsonl` (and verifying `0` matches in `BENCH.jsonl`) from `2026-11-25T00:00:00Z` through `2026-12-02T19:30:00Z`:
- **Total events with `ownerSaid` or `byCard`:** **`634`** (`503` `ownerSaid`, `161` `byCard`, `30` both). Event kinds: `376 note`, `238 file`, `6 close`, `5 block`, `3 wait`, `2 drop`, `2 unwait`, `1 bridge`, `1 home`.
- **Unique targets:** **`321` items + `1` itemless bridge event** (`OWNER.jsonl:10171`, `2026-11-26T17:13:29Z`, `"go, walk"` for Explosive Knockback 0.2.0 — executed).
- **Current state of the `321` items:**
  - `done`: **`253`** (`78.8%`) — all `253` carry a landed SHA or git commit (`0` SHA-less closes; `24` used `uncheckedLifted=True`).
  - Open / non-terminal: **`60`** (`18.7%`) — `40 proposed`, `18 doing`, `1 ready`, `1 validated`.
  - `dropped`: **`6`** (`1.9%`).
  - `superseded`: **`2`** (`0.6%`).

---

### (a.1) Owner Words with NO Outcome Yet (All 60 Open/Non-Terminal Items Categorized)

To be fair and exact, the **60** open items fall into three distinct buckets:
1. **Unfulfilled / No Landed Outcome (`26` items)** — owner spoke, work is NOT done, and it is NOT legitimately blocked on a future date/owner hold:

| `OWNER.jsonl` line & UTC (`PST`) | Item ID | Age | Owner's Exact Words (excerpt) | Measured Status / Missing Outcome |
|---|---|---|---|---|
| `L10138` `2026-11-26T07:04Z` (`11/25 11:04 PM`) | `RIMMANDRAKE_ADMIT_LIVE_MOD_TESTS_STEVEDESKTOP_GAMES_SAT_IDLE` | **156.4h (6.5d)** | `"(1) as well as pipeline updates/upgrades."` / card `"SteveDesktop → Tests of live mods (Recommended)"` | Still `ready` (open). Alarm raised repeatedly (`2026-12-02T08:48Z`); never closed. |
| `L10512`–`10517` `2026-11-28T04:49Z` (`11/27 8:49 PM`) | `RIMMANDRAKE_RESEAT_{HEEMIN,VIZHIK,MURRIN,VHAKK,TARRUQ}_*` + `RIMMANDRAKE_LAUNCH_FRONT_BACK_REDRAW_FIVE_CREATURES_HE_PICKED` (**6 items**) | **110.7h (4.6d)** | Card: `"Small views → Redraw front and back only (Recommended)"` | Only 4 fish sent separately on Dec 1 night (still unshown to owner); **Tarruq's back view not even launched** (`BENCH/home` note `2026-12-02T08:39Z`). All 6 items still open. |
| `L10519` `2026-11-28T04:53Z` (`11/27 8:53 PM`) | `RIMMANDRAKE_RESEAT_MIRRIK_NORTH_RISES_WHEN_IT_TURNS` | **110.6h (4.6d)** | `"The desiccated bodies look good though. They are a pass."` | Still `proposed` with no close/art install. |
| `L10547` `2026-11-28T06:06Z` (`11/27 10:06 PM`) | `RIMMANDRAKE_PATCH_SHARED_WORK_SPOTS_BOTH_STAND_IN_IT` | **109.4h (4.6d)** | Card: `"Thrown haul → Leave it for hauling; Who obeys → Digging animals don't use..."` | `proposed`, `0` commits, `0` acts. |
| `L10608` `2026-11-28T17:38Z` (`11/28 9:38 AM`) | `FACING_CAPPED_REDRAW_STUBBORN_NORTHS` | **97.9h (4.1d)** | Card: `"Blixus → New front and back; Beetle → New front and back; Opee..."` | `doing`, still unclosed after 4 days despite art being exempt. |
| `L10904` `2026-11-30T14:50Z` (`11/30 6:50 AM`) | `RELAPSE_DISK_FIX_DIED_TWICE` | **52.6h (2.2d)** | `"I also see something about the disk on SteveDesktop dying twice?"` | Conductor picked `alarm_load_per_core = 2` (`11/30 8:26 AM`), never reshaped/closed; wait expired today (`2026-12-02`). |
| `L10947` `2026-12-01T02:45Z` (`11/30 6:45 PM`) | `RIMMANDRAKE_WATCH_OUTSIDE_REVIEWER_FIRST_READS_GEMINI_UNMEASURED` | **40.8h** | `"I have Gemini on standby in RimMandrake on Work Desktop. I would like it to perform code review tickets..."` | Reviewer ran, but Conductor's own promised Codex 3-file audit & final precision tally to owner never completed (`34.4h` stale). |
| `L10980` `2026-12-01T08:10Z` (`12/01 12:10 AM`) | `RIMMANDRAKE_NARROW_SLACK_STAGE_SIX_TO_CHECKS_THE_CHANGE_ALTERS` | **35.3h** | `"Why is gss running 199 checks? Come on!"` | Wait expired today; GSS still planned `225/226` checks (`919195d6bf`), Conductor never ruled on closure. |
| `L11003` `2026-12-01T16:59Z` (`12/01 8:59 AM`) | `RIMMANDRAKE_WRITE_SITTING_LANE_IF_SLACK_WALK_TRIAL_HOLDS` | **26.5h** | `"I will look one more time, then we call it done."` | Trial held and GSS passed (`c5312bea70`), but sitting-lane spec was never written. |
| `L11005` `2026-12-01T17:18Z` (`12/01 9:18 AM`) | `RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART_COLD_BASES_LAYERS_KEPT` | **26.2h** | `"I approve the redone smelter art. Fantastic. (animations)"` | Still `proposed` — approved smelter art still not installed after 26.2h. |
| `L11028` `2026-12-01T18:14Z` (`12/01 10:14 AM`) | `RIMMANDRAKE_HUNT_OLD_RULING_CONTRADICTIONS_IN_CODEX_FOR_HIS_CARD` | **25.3h** | `"Question card me on all outstanding lore contradictions in the Older Owner Rulings."` | Still `doing`; no question card delivered to owner after 25.3h. |
| `L11029` `2026-12-01T18:29Z` (`12/01 10:29 AM`) | `RIMMANDRAKE_RUN_GEMINI_REVIEWER_ON_ARCHMAGI_BY_TIMER_NOT_BY_HAND` | **25.0h** | `"Logged into agy successfully."` | Still `doing`; timer operational close not completed after 25.0h. |
| `L11054` `2026-12-01T21:00Z` (`12/01 1:00 PM`) | `RIMMANDRAKE_COMPARE_FULL_SUITE_TO_CODEX_FOCUSED_CHECKS_ON_ROUTER_LANDINGS` | **22.5h** | `"I will be very interested to see if our own more exhaustive checks compare favorably or not to CODEX's own checks..."` | `proposed`, `0` commits, `0` notes — zero comparison delivered after 22.5h. |
| `L11073` `2026-12-02T00:11Z` (`12/01 4:11 PM`) | `RIMMANDRAKE_AUDIT_PIPELINE_CEREMONY_WITH_GEMINI_AFFORD_NOT_RIGOR` | **19.3h** | `"Before flowworks starts... Please ask Gemini... where do we have ceremony..."` | Report landed (`fec465ec43`), but ticket itself never closed; left open with `item:` OFF switch (`runbook.md` Step B6). |
| `L11077` `2026-12-02T00:33Z` (`12/01 4:33 PM`) | `RIMMANDRAKE_BUILD_GEMINI_WORKER_ON_WORK_DESKTOP_MARKED_TICKETS` | **18.9h** | `"Yaknow, we could just have Gemini running on Work Desktop as a special perpetual worker..."` | Worker built & ran 3-ticket proof (`4674437232`), then broke on `control_snapshot` (`4eba654b75`); fix just landed (`1c7ad6638e`), still not closed. |
| `L11095` `2026-12-02T02:12Z` (`12/01 6:12 PM`) | `RIMMANDRAKE_PROVE_SLENDER_PIPELINE_BEFORE_GAME_CONTENT_RESTARTS` | **17.3h** | `"I need to go AFK to get dinner. Are you good to keep working?..."` | `proof_2026-12-02.md` still has FAILs (`selftest_stage6_checks.py`, `selftest_seat_restart.py`, `selftest_publish_conflict_first.py`); proof not closed before noon. |
| `L11100` `2026-12-02T04:24Z` (`12/01 8:24 PM`) | `RIMMANDRAKE_RUN_GEMINI_WORKER_SLOTS_SIDE_BY_SIDE_ONE_TICKET_AT_A_TIME_TODAY` | **15.1h** | `"Can't the Work Desktop gemini use subagents to work on many more tickets than just one?"` | `proposed`, `0` commits, `0` acts — multi-slot code on `gemini_worker.py` still unlanded (only manual subagent slots running now). |
| `L11104` `2026-12-02T04:49Z` (`12/01 8:49 PM`) | `RIMMANDRAKE_WIDEN_GEMINI_WORKER_TO_WHOLE_JOBS_AND_UNMARKED_CHECKED_TICKETS` | **14.7h** | `"Could we upgrade the Work Desktop's Gemini to take more work items..."` | Replayed (`32ff70569d`), but still `proposed` and held `OFF` (`ct_000514`) awaiting live `STATUS.md` pass. |
| `L11115` `2026-12-02T05:57Z` (`12/01 9:57 PM`) | `RIMMANDRAKE_REDRAW_FRONT_BACK_VIEWS_OF_FOUR_FISH_FOR_HIS_PICK` | **13.5h** | `"Art? Of course we can do art! Don't hold art back..."` | Codex drew 4 fish; Conductor looked at `12:02 AM PST`, still has NOT brought picks to owner (`11.5h`). |
| `L11117` `2026-12-02T06:04Z` (`12/01 10:04 PM`) | `RIMMANDRAKE_HARDEN_WORK_ROUTER_UNTIL_TRUSTED_FIRST_PRIORITY` | **13.4h** | `"Fixing the router is #1 priority. We need this thing! Please.. if you have to launch a frickin Fable..."` | `LEFT OPEN` (`2026-12-02T10:47Z`): only `2/8` soak tickets proved; control-store custody & SteveDesktop snapshot remain open. |
| `L11181` `2026-12-02T18:28Z` (`12/02 10:28 AM`) | `RIMMANDRAKE_ADD_WITHDRAW_FOR_QUEUED_SEND_BOUND_TO_DEAD_HOST` | **1.0h** | `"No, keep SteveDesktop for CODEX at this time... Gemini can stay on Archmagi."` | `proposed`, `0` commits — fresh filing (`1h`), withdraw command not yet built. |

*(Note: `L11162` `RIMMANDRAKE_ENACT_ALL_HOLDS_OFF_AT_RESET_ONLY_IGNITION_ADVANCES` [`2.0h`] and `L11174` `RIMMANDRAKE_CARRY_CONTROL_COPY_BY_GIT_TO_WORK_DESKTOP` [`1.6h`] are active in-flight work for noon today; `1c7ad6638e..fd98a0b59d` just landed the Work Desktop half of `L11174` at `11:29:25 AM PST`.)*

2. **Outcome Actually Happened / Landed, but Ledger Item Never Closed (`14` items — bookkeeping rot):**
   - `L10535` `RIMMANDRAKE_ALERT_HIM_WHEN_PIPELINE_REPAIRS_END_HE_ASKED` (`109.7h` — told him **3 times**, never closed)
   - `L10715` `RIMMANDRAKE_RETURN_TO_ONE_MOD_SO_TOKENS_LAST_UNTIL_WEDNESDAY` (`77.3h` — throttles done, reset arrives in 30m)
   - `L10768` `RIMMANDRAKE_LAUNCH_FLOWWORKS_ART_NOW_SCOPE_NEXT_WITH_HIM` (`67.4h` — FlowWorks 0.2.0 scoped & locked `1925a10a5831`)
   - `L10782` `RIMMANDRAKE_RECORD_PYRELANDS_WALK_TWO_HIS_FINDINGS_LIVE` (`66.0h` — Pyrelands 0.2.0 passed `41099ad74a`)
   - `L10783` `RIMMANDRAKE_BRING_CONTROL_STORE_OPTIONS_AFTER_WALK_ONE_TRUTH` (`66.0h` — cards answered, all 8 migration steps landed `5a33a165c8`)
   - `L10812` `RIMMANDRAKE_BRING_WORKS_FOOTPRINT_PAGE_TO_HIM_AFTER_READING` (`59.6h` — approved & recorded `2026-11-30T08:30Z`)
   - `L10815` `RIMMANDRAKE_DECIDE_PACE_GOVERNOR_AFTER_RESET_HAND_KEPT_THIS_WEEK` (`59.5h` — superseded by Dec 2 Ignition-only ruling)
   - `L10825` `RIMMANDRAKE_RUN_NIGHT_OF_NOV_THIRTY_PIPELINE_REPAIR_NO_MOD_WORK` (`59.2h` — shift ended 52+ hours ago)
   - `L10913` `RIMMANDRAKE_BRING_IGNITION_EXPLORATION_TO_HIM_THEN_NARROW_TOGETHER` (`52.3h` — Ignition 0.1.0 opened & scoped)
   - `L10926` `RIMMANDRAKE_READ_FOUNTAIN_PROOF_THEN_BRING_HIM_THE_PICKS` (`51.3h` — looked, owner reacted, follow-ups closed)
   - `L10954` `RIMMANDRAKE_STAGE_WRECKED_MACHINES_FIRST_LOOK_ONLY_ONE_BUILD_EVER_PLAYED` (`38.5h` — look completed `2026-11-30 9:22 PM PST`)
   - `L10964` `RIMMANDRAKE_BRING_FOUR_SCOPE_PAGES_TO_HIM_FLOWWORKS_HALF_READ` (`37.6h` — FlowWorks locked, GSS passed, Pyrelands deferred)
   - `L10967` `RIMMANDRAKE_START_FLOWWORKS_ZERO_TWO_WHEN_SLACK_ZERO_THREE_IS_DONE` (`37.2h` — superseded by Ignition-first ruling)
   - `L11020` `RIMMANDRAKE_READ_REPORT_CARDS_PAGE_THEN_BRING_HIM_ITS_SUMMARY` (`25.5h` — cards answered & wired `d62530632e`)
   - `L11080` `RIMMANDRAKE_MERGE_TWO_EFFICIENCY_AUDITS_DO_RECOMMENDATIONS_HOLD` (`18.3h` — merged into `slender-pipeline/plan.md`, cards answered)
   - `L11114` `RIMMANDRAKE_RELEASE_ART_TICKETS_HE_SAID_DO_NOT_HOLD_ART_BACK` (`13.6h` — switches lifted `ct_000494`/`ct_000495`, routing fixed `c964f529f91a`)
   *(Count: `16` items in this rot bucket.)*

3. **Legitimately Parked / Waiting on Future Version, Owner Hold, or Scheduled Trigger (`16` items — fair exclusions):**
   - Next-version FlowWorks 0.2.0 / non-Ignition mod work (`L10124` water waves, `L10189` black rain moats, `L10896` fountain loop art, `L11012` tar look next walk); Direct Sun / Wrecked Machines / Utility Creatures / Tree Shade parked behind holds or future dates (`L10212`, `L10299`, `L10339`, `L10525`, `L10666`); Kinetic Blast explicitly deferred by owner (`L11011`, *"not for right now"*); Desert Tribes faction work explicitly parked by owner (`L10998`, *"no faction work"*); Droid sound work moved to another computer or waiting on owner quiz (`L10183`, `L11032`); Flyer joint session waiting on owner AFK return (`L10338`); Cutover pilot mods waiting on Dec 3 (`L10776`); Loss trial explicitly scheduled by owner for Wednesday after reset (`L10779`); plus active noon-in-flight (`L11162`, `L11174`). *(Total check: `26 + 16 + 18 = 60` open items.)*

---

### (a.2) Late Outcomes (Measured Delay Distribution & Every >= 24h Item)

Across all **`252`** `done` items with a recorded `close` event timestamp (`OWNER.jsonl` first `ownerSaid`/`byCard` to `close`):
- **Buckets:** `<1h`: `96` · `1–6h`: `112` · `6–24h`: `21` · `24–72h`: `16` · `>72h`: `2` · closed **before** `ownerSaid` recorded (retroactive notes): `5`.
- **Latency:** Median **`1.47h`** · P75 **`3.16h`** · P90 **`14.56h`** · Max **`132.20h`** (`5.5 days`).

**All 18 `done` items with delay >= 24 hours:**

| Delay | `OWNER.jsonl` line & UTC | Closed UTC | Landed SHA | Item ID | Cause / Fair Assessment |
|---:|---|---|---|---|---|
| **132.2h** | `L10052` `11-25T20:12Z` | `12-01T08:24Z` | `b7028d5191` | `RIMMANDRAKE_SHRINK_STEVEDESKTOP_CLONES_FOUR_FILL_ITS_EIGHTY_GIG` | **Genuinely late** — SteveDesktop refused 5th helper on Nov 25; took 5.5 days to fix while SteveDesktop disk stayed tight. |
| **109.3h** | `L10292` `11-27T04:13Z` | `12-01T17:30Z` | `a5cdf52ce2` | `RIMMANDRAKE_ASK_STEVEN_DRAWDOWN_TUESDAY_HE_DECIDES_THEN` | **Scheduled date** — explicitly set for Tue `2026-12-01` (not late). |
| **61.5h** | `L9951` `11-25T04:47Z` | `11-27T18:15Z` | `bb3e00e228` | `RIMMANDRAKE_FIND_RAND_DRAWS_PARTING_RUNS_EVEN_STEP` | **Late** — 2.6 days on Bridge v2 nondeterminism investigation. |
| **40.6h** | `L10176` `11-26T18:20Z` | `11-28T10:55Z` | `d171edea8a` | `RIMMANDRAKE_RECORD_HIS_ANSWERS_ON_SIX_W48_SKILL_MOVES` | **Late** — 1.7 days to record/land 6 approved skill moves (`uncheckedLifted=True`). |
| **32.5h** | `L10349` `11-27T08:39Z` | `11-28T17:12Z` | `3d27ae3a0d` | `RIMMANDRAKE_REDRAW_SKINFLAP_FLUTTER_BUTTERFLY_NOT_SAME_PICTURE` | **Late** — 1.4 days after failed walk look. |
| **31.1h** | `L10122` `11-26T03:28Z` | `11-27T10:37Z` | `1fcbcb8f9f` | `RIMMANDRAKE_PROVE_LIT_CHEMFUEL_BLAST_THROWS_WITH_KNOCKBACK` | Moderate (live game test queue). |
| **28.8h** | `L10121` `11-26T03:27Z` | `11-27T08:14Z` | `7d325f3abb` | `RIMMANDRAKE_ADD_LIGHT_ANYTHING_FLAMMABLE_ORDER_TO_ALL_COLONISTS` | Moderate. |
| **28.4h** | `L10003` `11-25T09:20Z` | `11-26T13:41Z` | `feac19632d` | `RIMMANDRAKE_KILL_WINDOWS_CHILD_ON_TESTQ_CANCEL_ORPHAN_DROVE_STEVE2` | **Late** — orphan process drove live game `Steve2` after cancel; took 28.4h to close. |
| **27.5h** | `L10119`–`10123` `11-26T03:26Z` | `11-27T06:57Z` | `2f57859563` | `RIMMANDRAKE_DESIGN_{FLUID_THIN_SHEETS,TAR_SMOKE,KNOCKBACK_WHOOSH}` (**3 items**) | Batch design next-version items closed together. |
| **27.0h** | `L10532` `11-28T05:34Z` | `11-29T08:35Z` | `913c8f1a3d` | `RIMMANDRAKE_ADMIT_DIRECT_SUN_WITH_TREE_AND_MOUNTAIN_SHADE` | Moderate (behind pipeline priority). |
| **26.3h** | `L10479` `11-28T00:33Z` | `11-29T02:51Z` | `294161afdb` | `RIMMANDRAKE_DECIDE_WHAT_MOVES_INTO_WSL_CARD_PICKED_TIMING` | Moderate. |
| **26.0h** | `L9932` `11-25T00:32Z` | `11-26T02:29Z` | `f4e7846660` | `RIMMANDRAKE_DESIGN_ACCOUNT_PLAN_ONE_FILE_COMMANDED_IN_ONE_LINE` | Moderate. |
| **25.7h** | `L10337` `11-27T07:00Z` | `11-28T08:44Z` | `8bb7276090` | `RIMMANDRAKE_REARM_BREAKER_BY_PROBE_KNOCKBACK_SAT_105_MIN` | **Late** — auto-rearm fix after 105-min idle outage. |
| **25.3h** | `L10480` `11-28T00:34Z` | `11-29T01:51Z` | `55e773ae21` | `RIMMANDRAKE_FILL_WORK_BUNDLES_MEDIAN_ONE_THREE_DAYS_RUNNING` | **Late** — 3 days already wasted at median-1 before filing + 25.3h more. |
| **24.5h** | `L10059` `11-25T20:46Z` | `11-26T21:17Z` | `8689fe8285` | `RIMMANDRAKE_SHEPHERD_FIRST_PLAN_SWITCH_HIS_LAPTOP_BURNS_STEVEN_TOO` | Expected (shepherding across AFK window). |
| **24.3h** | `L10529` `11-28T05:34Z` | `11-29T05:52Z` | `d810b337e3` | `RIMMANDRAKE_FLESH_OUT_UTILITY_CREATURES_AND_SHARED_SPOTS_HIS_PICK` | Moderate (behind pipeline priority). |

**Retroactive recording delays (closed BEFORE owner's word was recorded on `OWNER.jsonl`):**
- `FLANGE_GIRTH_FIX_OTHER_LOOKS_STILL_SKINNY` (`L11015`): closed `2026-12-01T10:17Z`, owner's accept recorded **`7.45h` later** (`17:44Z`, and with a fabricated future time `"9:52 AM PST"` at `9:44 AM PST`!).
- `RIMMANDRAKE_ROUTE_FLOWWORKS_VISIT_FOURTEEN_FAILURES_BACK` (`L10718`): **`3.95h`** retroactive.
- `RIMMANDRAKE_STEWARD_EXPLOSIVEKNOCKBACK_PRE_HUMAN_STAGE_RUN_THREE` (`L10175`): **`2.81h`** retroactive.
- `RIMMANDRAKE_OPEN_SLACK_ZERO_THREE_SMALL_INCREMENT_HE_SAID_NOW` (`L10975`): **`0.62h`** retroactive.
- `RIMMANDRAKE_BUNDLE_SHAPE_ROWS_BY_HOME_HOLD_HELD_NOTHING` (`L10567`): **`0.11h`** retroactive.

---

### (a.3) Outcomes That Contradict the Owner's Word

1. **Dropped a `"vital"` owner order after 5.1 days (`RIMMANDRAKE_REPAIR_ONBOARDING_LAUNCH_SO_BUNDLES_FILL_MEDIAN_ONE`, `OWNER.jsonl:10254`):**
   - **Owner's word (`2026-11-27T02:34:29Z`):** *"The first option and force this to start right now. This is vital to all other progress."*
   - **Outcome (`2026-12-02T04:03:45Z`, `121.49h` later):** **DROPPED** as `STALE` because the Conductor left part 3 (proving a 5+ ticket onboarding bundle) parked on holds until a bulk sort marked it stale. Meanwhile the Conductor itself launched **85 single-ticket `detached-bench` runs** on Dec 1–2 alone.
2. **Held art back despite standing art-exemption rule and repeated orders (`OWNER.jsonl:10512–10517`, `10768`, `11114`):**
   - **Owner's words:** Standing rule `CLAUDE.md:109` (*"A hold on a mod does not hold its art"*); Nov 27 five-creature redraw card (`L10517`); Nov 29 *"Launch all new art needed for FlowWorks at this time"* (`L10768`).
   - **Outcome:** Conductor kept `CREATURE_FACINGS_REDRAW_ONE_PICTURE_ZOO` and `EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN` switched `OFF`, kept `SKELLICK_BACKWING_REDRAW_SLIVER_VIEW` and `SOORRAK_REPAIR_EAST_TIP_SHEARS_NEAR_LEGS` parked on mod-hold waits, and let `codex_lane`/`work_router` refuse art under game-work pause until the owner protested at `9:52 PM PST` Dec 1 (`L11114`: *"Art? Of course we can do art! Don't hold art back..."*). Tarruq's back view is still unlaunched (`110.7h`).
3. **Told the Work Desktop Gemini worker to stand by until noon after explicit orders to run it perpetually and in parallel (`OWNER.jsonl:11077`, `11100`, `11104`, `11186`, `11189`):**
   - **Owner's words (Dec 1 `4:33–8:49 PM PST`):** *"special perpetual worker"*, *"use subagents to work on many more tickets than just one"*, *"take more work items... more powerful than Archmagi"*.
   - **Outcome:** On Dec 2 morning, the Conductor explicitly told the Work Desktop Gemini worker to **stand by until noon**, leaving it idle until the owner intervened at `11:13–11:19 AM PST` (`L11186`: *"Can't you use it to do ANYTHING useful right now"*; `L11189`: *"No more leaving assets lying around unused"*).
4. **Breached owner holds on 5 held mods (`2026-12-01 11:03 PM PST`, `RIMMANDRAKE_KEEP_WORKSHOP_FROM_STARTING_HELD_MOD_SCENES`):**
   - **Owner's words (`acts.jsonl` rev `1–7`):** Held `Contagion`, `Cauldron`, `FeverWood`, `GelatinousSlime`, `LeaningScrub`, `Stillsand`, `Graffiti`.
   - **Outcome:** Workshop/Codex dispatched scene tickets on **5 held mods** (`Graffiti`, `Contagion`, `Cauldron`, `FeverWood`, `GelatinousSlime`) because `game_work` missed unhomed heading-only tickets; Conductor only manually homed `Stillsand` at `12:04 AM PST` and STILL left `LeaningScrub` (`RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS`) and `Tribes` (`RIMMANDRAKE_SCRIPT_TRIBES_RITE_SMALL_SCENES_NOT_A_SEASON`) unhomed.
5. **Told the owner `"Ignition's first version"` was waiting on him when he had already decided it (`OWNER.jsonl:10913` vs `2026-12-01T17:44:34Z`):**
   - **Owner's word (`2026-11-30T15:14Z`):** *"Whole fire selected, own mod. 3) Fire you can fight that's made vicious by the wind..."*
   - **Outcome:** At `9:45 AM PST` Dec 1, the Conductor listed `"Ignition's first version"` as waiting for him, forcing the owner to correct it (`BENCH` note admits: *"THE CONDUCTOR WAS WRONG: he settled the first version on 2026-11-30"*).
6. **Ordered `ticket_lane.game_work_pause` OFF in its own 7-point noon reading (`OWNER.jsonl:11162`):**
   - **Owner's word (`9:28 AM PST` Dec 2):** *"ONLY one mod first (Ignition), no other game content (art exempted)."*
   - **Outcome:** Point (2) of the Conductor's reading explicitly listed *"the game work pause"* among switches to turn OFF, which directly destroys one-mod enforcement on 6 starters (`runbook.md` Pushback #4, `00_read.md` Section 1).
7. **Repeated violation of owner-enacted standing rules (`conductor.md` & `CLAUDE.md`):**
   - `40` future-dated timestamps & `164` `"about HH:MM"` estimates on Dec 1–2 (violating `conductor.md:323`).
   - `85` single-ticket `detached-bench` runs & `58` manual `item:` `OFF` switches on Dec 1–2 (violating `conductor.md:156` work-bundle rule & Nov 27 `"LARGE BUNDLES"` order).
   - `CONDUCTOR_GOALS.md` un-updated for `5 days` (violating `conductor.md:43–51`).

---

## (b) The Conductor's Owed List (`rimflow queue CONDUCTOR --owed --all`)

Measured snapshot at `2026-12-02 11:30 PST` (`2026-12-02T19:30:00Z`) from `python3 src/RimMandrake/rimflow/cli.py queue CONDUCTOR --owed --all` on `865535c12c`:

| Queue Section | Total | `DONE` (unclosed) | `DEAD` | `STALE` | `REAL` | Rot (`DONE+DEAD+STALE`) |
|---|---:|---:|---:|---:|---:|---:|
| `ASKS TO READ` | 1 | 0 | 0 | 1 | 0 | **100.0% (1/1)** |
| `ACTIONABLE OWED` | 48 | 18 | 1 | 8 | 21 | **56.3% (27/48)** |
| `WAITING` (part of OWED 55) | 7 | 2 | 0 | 1 | 4 | **42.9% (3/7)** |
| *Subtotal: OWED (`48 + 7`)* | *55* | *20* | *1* | *9* | *25* | ***54.5% (30/55)*** |
| `YOURS BY A WAIT` | 15 | 2 | 0 | 9 | 4 | **73.3% (11/15)** |
| **ALL ENTRIES** | **71** | **22 (31.0%)** | **1 (1.4%)** | **19 (26.8%)** | **29 (40.8%)** | **59.2% (42/71)** |

*(Note: `queue CONDUCTOR --owed --all` also printed `STOPS FOR YOU: could not look: the lane reading could not be read (FileNotFoundError)` on the Work Desktop because Archmagi's live lane-reading file is host-local.)*

### Complete 71-Item Classification Table
Wait times are measured to `2026-12-02 11:30 PST` as `filed / last-event`.

#### 1. `ASKS TO READ` (1 item)

| # | Item ID | Class | Waited (`filed` / `last`) | Proof / Basis & Concrete Next Act |
|---:|---|---|---|---|
| 1 | `RIMMANDRAKE_CALIBRATE_DROID_WAVEFORMS_TO_REAL_SAMPLES_FIRST` | **STALE** | `24.8h` / `19.1h` | Owner moved droid waveform work to another computer (`2026-12-02T00:26Z` `OWNER/block`: *"Nothing is asked of him"*), yet the lane ask route was never removed. **Next act:** clear the lane ask route (mark `STALE`). |

#### 2. `ACTIONABLE OWED` (48 items)

| # | Item ID | Class | Waited (`filed` / `last`) | Proof / Basis & Concrete Next Act |
|---:|---|---|---|---|
| 2 | `RIMMANDRAKE_SETTLE_LANE_LEFTOVERS_OF_NOV_19_SITTING` | **STALE** | `12.7d (305h)` / `6.6d (158h)` | Wait expired `2026-11-30`; only remaining blocker is `RIMMANDRAKE_CUTOVER_PILOT_MODS_TO_LEDGER_SAME_DAY` (parked to `2026-12-03`). **Next act:** update wait to match `CUTOVER` (`2026-12-03`) or close on its 2026-11-26 settle note. |
| 3 | `RIMMANDRAKE_WEIGH_DROIDWORKS_SOON_SO_DROIDS_JOIN_EVERY_MOD_TEST` | **REAL** | `9.7d (234h)` / `5.5d (132h)` | Blocked by owner's `2026-11-24` word (*"until the pipeline functions..."*). **Also mis-homed** to `mod:FlowWorks` by word-match bug (`2026-11-27T07:00Z`). **Next act:** fix false `mod:FlowWorks` home; add dated recheck wait so it leaves `LATE`. |
| 4 | `RIMMANDRAKE_SORT_OLD_BUILT_ITEMS_CHECK_REVERTS_BEFORE_CLOSING_212` | **STALE** | `9.0d (216h)` / `2.5d (59h)` | Wait expired `2026-12-01`; gate `RIMMANDRAKE_GROUP_OLD_TICKETS_BY_HOME_AND_KEEP_THE_LIST_FOR_GOOD` closed `d192147f3f9`, and `2026-12-01-open-ticket-sort` already ran (`211834ae29`). **Next act:** decide whether 212 old built items still need revert sweep or drop as superseded. |
| 5 | `RIMMANDRAKE_ADMIT_INHABITED_TO_PIPELINE_AFTER_FOUR_MODS_NEVER_SEEN_IT` | **STALE** | `8.8d (210h)` / `6.6d (158h)` | All 4 trigger mods passed (`FlowWorks 0.1.0`, `ExplosiveKnockback 0.2.0`, `GimmeSomeSlack 0.3.0`, `Pyrelands 0.2.0` all `stage: passed` in `stage_record*.json`), wait expired `2026-11-30`, now superseded by Dec 2 Ignition-only ruling. **Next act:** re-park behind Ignition with updated wait. |
| 6 | `RIMMANDRAKE_LAUNCH_FRONT_BACK_REDRAW_FIVE_CREATURES_HE_PICKED` | **REAL** | `4.6d (111h)` / `10.8h` | Unwaited `2026-12-02T05:56Z`; homed `game:art-canon` at `08:39Z`. 4 fish ran separately (`RIMMANDRAKE_REDRAW_FRONT_BACK_VIEWS_OF_FOUR_FISH_FOR_HIS_PICK`), **Tarruq's back view still not launched**. **Next act:** launch Tarruq back-view art redraw; close once all 5 picks reach owner. |
| 7 | `RIMMANDRAKE_RETURN_TO_ONE_MOD_SO_TOKENS_LAST_UNTIL_WEDNESDAY` | **DONE** | `3.2d (77h)` / `21.4h` | Pre-reset throttle work executed (`f60655687b`, `acct switch steven` rev 11, `rm-fleet-relaunch-1796162212`); reset arrives at noon today and supersedes it. **Next act:** close citing `f60655687b` and noon enactment item. |
| 8 | `RIMMANDRAKE_DECIDE_PACE_GOVERNOR_AFTER_RESET_HAND_KEPT_THIS_WEEK` | **STALE** | `3.2d (77h)` / `2.5d (59h)` | Owner's Nov 30 `"Two mods after reset"` card was superseded by his Dec 2 9:28 AM PST ruling (`OWNER.jsonl:11162`: `"ONLY one mod first (Ignition)"`). **Next act:** drop/supersede by `RIMMANDRAKE_ENACT_ALL_HOLDS_OFF_AT_RESET_ONLY_IGNITION_ADVANCES`. |
| 9 | `RIMMANDRAKE_LAUNCH_FLOWWORKS_ART_NOW_SCOPE_NEXT_WITH_HIM` | **DONE** | `2.8d (67h)` / `38.5h` | FlowWorks art launched, pipes/network cards answered (`2026-12-01T01:11Z`), FlowWorks 0.2.0 scope decided (`OWNER:1796105717630665211`) and locked (`1925a10a5831`). **Next act:** close citing `1925a10a5831`. |
| 10 | `RIMMANDRAKE_RECORD_PYRELANDS_WALK_TWO_HIS_FINDINGS_LIVE` | **DONE** | `2.7d (66h)` / `2.7d (65h)` | `Pyrelands 0.2.0 PASSED` on `OWNER:1796003982675770562`, tag `mod/Pyrelands/v0.2.0` on `41099ad74a`, recorded `2026-11-30T02:08:27Z`. **Next act:** close citing `41099ad74a`. |
| 11 | `RIMMANDRAKE_BRING_CONTROL_STORE_OPTIONS_AFTER_WALK_ONE_TRUTH` | **DONE** | `2.7d (66h)` / `2.5d (59h)` | Options brought, 4 card answers recorded (`2026-11-30T08:16Z`), and all 8 control-store migration steps landed through `5a33a165c8` (`rev 509`). **Next act:** close citing `5a33a165c8`. |
| 12 | `RIMMANDRAKE_BRING_IGNITION_EXPLORATION_TO_HIM_THEN_NARROW_TOGETHER` | **DONE** | `2.7d (64h)` / `25.8h` | Owner narrowed Ignition on Nov 30 (`OWNER.jsonl:10913`), subtitles ruled (`2026-12-01T05:08Z`), Ignition 0.1.0 opened at Preflight, scope menu landed (`4592166d80`). **Next act:** close citing `f545567caf` & `4592166d80`. |
| 13 | `RIMMANDRAKE_BRING_WORKS_FOOTPRINT_PAGE_TO_HIM_AFTER_READING` | **DONE** | `2.5d (60h)` / `2.5d (59h)` | Owner approved footprints (`2026-11-30T07:54:51Z`), added to `design/concepts/FlowWorks/version/next_version/README.md` (`08:02Z`), tar refinery looked (`08:30Z`). **Next act:** close citing `b3312ea932` and the `08:30Z` look note. |
| 14 | `RIMMANDRAKE_LAUNCH_SCOPE_PAGES_FLOWWORKS_PYRELANDS_BEFORE_RESET` | **DONE** | `2.5d (59h)` / `2.5d (59h)` | Both `design/concepts/FlowWorks/version/next_version/scope_proposal_0.2.0.md` (`727` lines, `0ca29a365461`) and `design/concepts/Pyrelands/version/next_version/scope_proposal_0.3.0.md` (`330` lines) landed on `main`. **Next act:** close citing `0ca29a365461`. |
| 15 | `RIMMANDRAKE_RUN_NIGHT_OF_NOV_THIRTY_PIPELINE_REPAIR_NO_MOD_WORK` | **DEAD** | `2.5d (59h)` / `2.5d (59h)` | One-night shift order for the night of `2026-11-30`; ended 52+ hours ago with zero notes after `start`. **Next act:** close/drop as ended night shift. |
| 16 | `RIMMANDRAKE_LIFT_FILLER_STOP_AFTER_RESET_HE_TURNED_IT_OFF` | **STALE** | `2.2d (53h)` / `2.2d (53h)` | Filler fix closed (`d4e856daa0`); removing `fill.stop` is now `runbook.md` Step B4 under `RIMMANDRAKE_ENACT_ALL_HOLDS_OFF_AT_RESET_ONLY_IGNITION_ADVANCES`. **Next act:** supersede/close at Step B4. |
| 17 | `RIMMANDRAKE_READ_FOUNTAIN_PROOF_THEN_BRING_HIM_THE_PICKS` | **DONE** | `2.2d (53h)` / `2.1d (51h)` | Conductor read proof & 23 previews (`2026-11-30T15:59Z`), owner responded (`16:14Z`), painterly & icicle follow-ups closed (`2026-12-01T04:28Z`–`05:01Z`). **Next act:** close citing `598fedbb6c` and follow-up closes. |
| 18 | `RIMMANDRAKE_WATCH_OUTSIDE_REVIEWER_FIRST_READS_GEMINI_UNMEASURED` | **REAL** | `40.8h` / `34.4h` | First ~15 branches tallied, but Codex second-read of 3 clean marks & final significance ratio never delivered to owner. **Next act:** run 3-file Codex cross-check, report final precision count to owner, and close. |
| 19 | `RIMMANDRAKE_BRING_FOUR_SCOPE_PAGES_TO_HIM_FLOWWORKS_HALF_READ` | **DONE** | `38.1h` / `26.7h` | FlowWorks 0.2.0 scoped & locked (`1925a10a5831`), GSS 0.3.0 opened (`813fdf2147`) and passed (`c5312bea70`), Pyrelands 0.3.0 deferred. **Next act:** close citing `1925a10a5831` & `ef638f6e73`. |
| 20 | `RIMMANDRAKE_START_FLOWWORKS_ZERO_TWO_WHEN_SLACK_ZERO_THREE_IS_DONE` | **STALE** | `37.2h` / `14.5h` | Superseded by Dec 2 9:28 AM PST ruling (`OWNER.jsonl:11162`): Ignition advances first, FlowWorks 0.2.0 waits behind Ignition. **Next act:** drop/supersede or re-home wait behind Ignition pass (preserving the `ingame-delta-breadth` member-declaration pilot note). |
| 21 | `RIMMANDRAKE_LIFT_INGAME_STAGE_SWITCH_WHEN_ROWS_CARRY_FIX_LANDS` | **STALE** | `36.7h` / `15.7h` | Rows-carry fix landed (`924630a91e`), in-game delta fix landed (`919195d6bf`), and lifting `stage:in_game` is now `runbook.md` Step B3. **Next act:** supersede/close at Step B3. |
| 22 | `RIMMANDRAKE_READ_REPORT_CARDS_PAGE_THEN_BRING_HIM_ITS_SUMMARY` | **DONE** | `35.2h` / `25.1h` | Summary brought, owner answered all 4 card questions (`2026-12-01T18:00Z`–`18:03Z`), merged via Codex (`18:25Z`), wired (`d62530632e`). **Next act:** close citing `6a4e917148` & `d62530632e`. |
| 23 | `RIMMANDRAKE_WRITE_SITTING_LANE_IF_SLACK_WALK_TRIAL_HOLDS` | **REAL** | `28.0h` / `19.8h` | Trial held (`OWNER.jsonl:11003`) and GSS 0.3.0 passed (`c5312bea70`), but sitting-lane rule/spec is unwritten. **Next act:** write the sitting-lane spec/rule (or dispatch a worker) and close. |
| 24 | `RIMMANDRAKE_COMPARE_FULL_SUITE_TO_CODEX_FOCUSED_CHECKS_ON_ROUTER_LANDINGS` | **REAL** | `22.5h` / `22.5h` | Zero notes since filing on owner's direct question (`OWNER.jsonl:11054`). **Next act:** read `/mnt/d/ClaudeWork/rimmandrake/scratch/router_post_land_suite_20261201.log`, compare against Codex's focused checks on `e9743d871c..ebd61630ee`, tell owner, close. |
| 25 | `RIMMANDRAKE_READ_SCRATCH_AFTER_RESET_JOB_CLONES_PILE_UP` | **REAL** | `19.7h` / `19.7h` | Due right after 12:00 PM PST reset (`wait` was mistakenly set to `08:00Z` = midnight PST, causing false `LATE`). **Next act:** measure `BENCH` scratch `du` & reaper `sanity.json` after noon reset, file fix if clones piled up, close. |
| 26 | `RIMMANDRAKE_RESUME_DELTA_DOOR_JOB_IF_TWO_HOUR_LIMIT_ENDS_IT` | **DONE** | `18.8h` / `18.8h` | Parent `RIMMANDRAKE_SCOPE_PUBLISH_DOOR_TO_TOUCHED_CHECKS_TWEAK_FIRST` finished and closed cleanly at `6f0370978b` without timing out. **Next act:** close citing `6f0370978b`. |
| 27 | `RIMMANDRAKE_ENACT_AUDIT_COLLAPSES_ON_HIS_WORD_FLOWWORKS_WAITS` | **STALE** | `18.8h` / `18.8h` | Superseded by `RIMMANDRAKE_MERGE_TWO_EFFICIENCY_AUDITS_DO_RECOMMENDATIONS_HOLD` and `RIMMANDRAKE_PROVE_SLENDER_PIPELINE_BEFORE_GAME_CONTENT_RESTARTS`. **Next act:** supersede/close citing `design/specs/2026-12-01-slender-pipeline/plan.md`. |
| 28 | `RIMMANDRAKE_MERGE_TWO_EFFICIENCY_AUDITS_DO_RECOMMENDATIONS_HOLD` | **DONE** | `18.8h` / `17.4h` | Fable audit closed (`ec1e5f0e62`), merged with Gemini audit (`fec465ec43`) into `design/specs/2026-12-01-slender-pipeline/plan.md`, owner answered all 3 card questions (`2026-12-02T02:03Z`–`02:04Z`). **Next act:** close citing `ec1e5f0e62` & `plan.md`. |
| 29 | `RIMMANDRAKE_ADD_TOUCHED_INGAME_CHECKS_TO_SLACK_PASS_JOB_AT_LAUNCH` | **DONE** | `17.9h` / `17.9h` | Parent `RIMMANDRAKE_RECORD_SLACK_PASS_STAGE_RECORD_REFUSED_HIS_WORD` launched & closed at `6a6e084d37`; in-game delta landed at `919195d6bf`. **Next act:** close citing `6a6e084d37` & `919195d6bf`. |
| 30 | `RIMMANDRAKE_PROVE_SLENDER_PIPELINE_BEFORE_GAME_CONTENT_RESTARTS` | **REAL** | `17.6h` / `1.8h` | Step 7 passed (`aa07e1a18a`) and 4 slender reads passed (`b6ada045e6`), but `proof_2026-12-02.md` still records FAILs (`selftest_stage6_checks.py`, `selftest_seat_restart.py`, `selftest_publish_conflict_first.py`) and step 8 rerun is unclosed. **Next act:** read step 8 rerun log, resolve remaining reds, report to owner, close. |
| 31 | `RIMMANDRAKE_FOLD_OWED_RULE_TEXT_INTO_CLAUDE_AFTER_CRYSTALLIZE_LANDS` | **REAL** | `16.6h` / `15.0h` | 4 pages hold `'Rule text owed'` sections (`b5e445cb23`, `fc1444b5ff`, plus 2 others). **Next act:** check whether Work Desktop Crystallize landed; fold the 4 rule-text sections into `CLAUDE.md` and close. |
| 32 | `RIMMANDRAKE_WIRE_REPORT_CARDS_INTO_LIVE_PATH_BLIND_REVIEW_SAID_NO` | **DONE** | `16.4h` / `15.7h` | Codex job `cards_wiring` (`RIMMANDRAKE_WIRE_CARDS_CODE_INTO_LIVE_LAUNCH_PATH_NO_PRODUCTION_CALLER`) finished and closed at `d62530632e` (`ct_000496`). **Next act:** verify the `3:47Z` SHA-256 seal add-on landed in `d62530632e`/`5b6a5a84ca` and close. |
| 33 | `RIMMANDRAKE_READ_TICKET_SORT_PAGE_THEN_CLOSE_OR_DROP_BY_IT` | **DONE** | `16.3h` / `15.4h` | Parent closed (`211834ae29`); Conductor already read and acted (`8:05 PM PST`) and checked all 4 COULD-NOT-LOOK items (`8:07 PM PST`), yet left it open AND `blocked` on a closed item. **Next act:** unblock and close citing `211834ae29` & `89b0ec8115`. |
| 34 | `RIMMANDRAKE_PACE_CODEX_JOBS_BEFORE_LINE_WEDNESDAY` | **REAL** | `15.9h` / `5.7h` | Codex refilled to Tue Dec 8 reset; temporary higher leave line expires at `12:30 PM PST` today. **Next act:** review Codex pace at `12:30 PM PST` and set standing line or close. |
| 35 | `RIMMANDRAKE_READ_FIRST_NIGHTLY_DOOR_SWEEP_NEVER_RUN_YET` | **REAL** | `15.3h` / `15.3h` | `rm-selftests-nightly.timer` ran at `3:00 AM PST` (`8.5h` ago); never read. **Next act:** read the `3:00 AM PST` nightly door-form sweep output, note result, close. |
| 36 | `RIMMANDRAKE_WATCH_FIRST_REAL_ACCOUNT_SWITCH_WARM_RESUME_OFFLINE_ONLY` | **REAL** | `15.0h` / `15.0h` | Triggered at `12:00 PM PST` system account switch today. **Next act:** verify warm resume of any live run across the noon switch, record measured result, close. |
| 37 | `RIMMANDRAKE_LOOK_AT_LEVEL_BADGES_AND_ACCOUNT_GRAPHS_LIVE_THEN_TELL_HIM` | **REAL** | `14.4h` / `14.4h` | Both jobs closed (`7f9529c72e`, `cf5f890b0a`, `acaa50427f` / MandrakeWorkflows `173ae5ed`), but Conductor never logged live verification or closed. **Next act:** inspect live `MATURATION_NOW` badges & `FLEET_NOW` graphs, tell owner, close. |
| 38 | `RIMMANDRAKE_RELEASE_ART_TICKETS_HE_SAID_DO_NOT_HOLD_ART_BACK` | **DONE** | `13.6h` / `10.6h` | Art switches lifted (`ct_000494`, `ct_000495`), art admission past game-pause/owner-hold landed (`845162e4296d`, `c964f529f91a`, closed `78d244cba5`), art runs landed (`ad07df0a74`, `a404e9dcd6`). **Next act:** close citing `ct_000494`, `ct_000495`, `c964f529f91a`. |
| 39 | `RIMMANDRAKE_LOOK_AT_FISH_FRONT_BACK_PICKS_THEN_BRING_HIM_THE_PICKS` | **REAL** | `13.5h` / `11.4h` | Conductor looked at 4 images at `12:02 AM PST` (`11.5h` ago) but never sent the picks to owner. **Next act:** send the 4 pick sheets to owner and close. |
| 40 | `RIMMANDRAKE_LOOK_AT_ALWAYS_ON_EMBER_PICKS_THEN_SHOW_HIM` | **REAL** | `13.1h` / `13.1h` | Parent closed (`8044086a32`), never read/looked/shown (`13.1h` idle). **Next act:** read rewritten ember page, inspect picks, show owner, close. |
| 41 | `RIMMANDRAKE_READ_IGNITION_SCOPE_MENU_THEN_BRING_HIM_THE_PICK` | **REAL** | `13.1h` / `13.1h` | Parent closed (`4592166d80`, `design/specs/2026-12-01-ignition-first-version/scope_menu.md` `365` lines on `main`), never read/brought (`13.1h` idle). **Next act:** read `scope_menu.md` whole, bring pick to owner, close. |
| 42 | `RIMMANDRAKE_SPLIT_STORE_MIGRATION_LAST_TWO_STEPS_TO_CODEX_AFTER_STEP_ONE` | **DONE** | `12.9h` / `12.9h` | Step 6 (`3f71d499f3`, `ct_000507`), Step 7 (`aa8b8bc895` + `aa66413a14`, `ct_000508`), and Step 8 (`5a33a165c8`, `ct_000509`) ALL LANDED. **Next act:** close citing `3f71d499f3` & `aa66413a14`. |
| 43 | `RIMMANDRAKE_BIND_HELD_SCENE_TICKETS_TO_MOD_HOMES` | **REAL** | `12.4h` / `12.4h` | 6 siblings homed (`Graffiti`, `Contagion`, `Cauldron`, `FeverWood`, `GelatinousSlime`, `Stillsand`), **2 still `home=None`**: `RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS` (an active noon LEAK!) and `RIMMANDRAKE_SCRIPT_TRIBES_RITE_SMALL_SCENES_NOT_A_SEASON`. **Next act:** home both immediately, then close. |
| 44 | `RIMMANDRAKE_CALIBRATE_JUDGE_BRIEFS_THEN_BUILD_IGNITION_AT_RESET` | **REAL** | `9.8h` / `1.0h` | Stalled at `10:15 AM PST` (`ct_000513`, agy Opus pool collapse); partial harness landed `57612529cf`, briefs still `UNTESTED`. **Next act:** finish calibration on `system` account after noon reset, update `readiness.md`, then lift `mod:Ignition`. |
| 45 | `RIMMANDRAKE_SEED_STEVEDESKTOP_STORE_AT_EACH_STEP_UNTIL_COPY_IS_LIVE` | **DONE** | `8.6h` / `7.4h` | Snapshot pusher `RIMMANDRAKE_PUSH_STORE_SNAPSHOT_TO_STEVEDESKTOP_STALE_STOPS` closed (`d2e37b772144`) and all 8 migration steps landed (`5a33a165c8`). **Next act:** verify SteveDesktop snapshot rev `>= 509` and close citing `d2e37b772144`. |
| 46 | `RIMMANDRAKE_LOOK_AT_EXTRA_LOOK_OVERVIEWS_FOURTEEN_SHEETS_UNSEEN` | **REAL** | `5.4h` / `5.4h` | Parked until noon reset (`2026-12-02T20:05Z`). **Next act:** review 14 sheets & `review_results.md` after noon reset, report to owner, close. |
| 47 | `RIMMANDRAKE_ENACT_ALL_HOLDS_OFF_AT_RESET_ONLY_IGNITION_ADVANCES` | **REAL** | `2.0h` / `1.3h` | Due at `12:00 PM PST` today. **Next act:** execute `runbook.md` Steps A & B ONLY at noon; hold Step C until F1/F2/F4 + 4 blind-read leaks land and `rehearse.sh` reads zero LEAK. |
| 48 | `RIMMANDRAKE_TELL_WORK_DESKTOP_PICKUP_LINE_WHEN_BRANCH_LANDS` | **REAL** | `40m` / `40m` | Trigger just fired: `outside-review/gemini-worker-hold-read` landed at `11:29:25 AM PST` (`1c7ad6638e..fd98a0b59d`). **Next act:** send `work_desktop_door.sh tell` pickup line now, plus noon-export notice after Steps A & B, then close. |
| 49 | `RIMMANDRAKE_READ_WORK_DESKTOP_ONE_MOD_PAGE_BEFORE_HOLD_LIFTS` | **REAL** | `13m` / `0m` | `00_read.md` read (`865535c12c`); still owes comparison against runbook v2 (`f870508987`) before Step C. **Next act:** compare against runbook v2, report value to owner, close. |

#### 3. `YOURS BY A WAIT` (15 items)

| # | Item ID | Class | Waited (`filed` / `last`) | Proof / Basis & Concrete Next Act |
|---:|---|---|---|---|
| 50 | `OPS_SEAT_CLONE_DIRT_RESTORE_VTLF` | **DONE** | `16.0d (385h)` / `9.3h` | Wait expired today; `disk.seat_dirt` cleared to `0` (`08:28:41Z`), ring landed `da0b29ebe6`, ready close line in shape `8462a6a826`. **Next act:** close past class-guard gate per shape `8462a6a826`. |
| 51 | `RELAPSE_DISK_FIX_DIED_TWICE` | **REAL** | `2.2d (53h)` / `2.1d (51h)` | Wait expired today; Conductor picked `alarm_load_per_core = 2` (`2026-11-30T16:26Z`), never applied/reshaped with 24h `told.jsonl` check. **Next act:** verify `alarm_load_per_core = 2` in control store, reshape with 24h check, close. |
| 52 | `RIMMANDRAKE_NARROW_SLACK_STAGE_SIX_TO_CHECKS_THE_CHANGE_ALTERS` | **STALE** | `35.3h` / `15.8h` | Wait expired today; `<187` premise proven false at `919195d6bf` (`212` true touches), and GSS 0.3.0 already PASSED (`c5312bea70`). **Next act:** accept `212` touches and close/drop. |
| 53 | `SEAT_BENCH_RENAME_WORD_OUTLIVED_ITS_WORKSHOP` | **STALE** | `28.8d (692h)` / `3.4d (82h)` | Wait expired today; steps 1 & 2 done, step 3 held by owner since `2026-11-03`, obvious answer already noted Nov 29 (`3e6c0ce37d`). **Next act:** drop step 3 (not worth the touch) and close. |
| 54 | `RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE` | **DONE** | `2.8d (68h)` / `37.3h` | Wait text still says *"opens Gimme Some Slack 0.2.1"*, contradicting `e9bc696755` (*"no patch 0.2.1 opens... inside GSS 0.3.0"*), and GSS 0.3.0 PASSED (`c5312bea70`). **Next act:** close on `b1c4092b41` & `c5312bea70`. |
| 55 | `RIMMANDRAKE_READ_SMALL_ITEM_MEASUREMENTS_THEN_PICK_OF_FIVE` | **REAL** | `8.6d (207h)` / `6.7d (161h)` | Valid future wait until `2026-12-04` (7-day measurement window). **Next act:** read measurements on `2026-12-04`. |
| 56 | `FLYER_TIER_THREE_REBUILD_EASY_WINGS_ONLY` | **STALE** | `31.2d (749h)` / `3.4d (82h)` | Wait cites deleted `mod_owner_hold.json` (`GelatinousSlime`, `FeverWood`, `Contagion`). **Next act:** update wait reason to one-mod advancing list (after Step C). |
| 57 | `FLYER_TIER_TWO_REBUILD_KEPT_NEW_WINGS` | **STALE** | `31.2d (749h)` / `3.4d (82h)` | Wait cites deleted `mod_owner_hold.json` (`LeaningScrub`, `Stillsand`, `Contagion`). **Next act:** update wait reason to one-mod advancing list. |
| 58 | `SKELLICK_BACKWING_REDRAW_SLIVER_VIEW` | **STALE** | `26.6d (638h)` / `10.8h` | **Art-only** north wing sprite layer (homed art `08:39Z`), yet wait still says *"lifts the hold on FeverWood"* — contradicts art exemption! **Next act:** unwait now so art lane executes it. |
| 59 | `SOORRAK_REPAIR_EAST_TIP_SHEARS_NEAR_LEGS` | **STALE** | `25.7d (618h)` / `3.4d (82h)` | **Art-only** east frame 3 re-bake, yet wait still cites deleted `mod_owner_hold.json` Stillsand hold — contradicts art exemption! **Next act:** unwait and home as art. |
| 60 | `MURRELITH_FLIGHT_DECIDE_SIX_COATS_ONE_WING` | **STALE** | `26.5d (637h)` / `3.4d (82h)` | Includes C# Harmony swap; wait cites deleted `mod_owner_hold.json`. **Next act:** update wait reason to one-mod advancing list. |
| 61 | `BIOME_ARRIVAL_LETTERS_ALL_1` | **STALE** | `54.7d (1313h)` / `2.4d (58h)` | Wait cites deleted `mod_owner_hold.json`; item switch lifted in `runbook.md` Step B6. **Next act:** update wait reason to one-mod advancing list. |
| 62 | `RIMMANDRAKE_AUTOBUILD_WRECKEDMACHINES_SEVEN_BARS_LEFT` | **STALE** | `5.1d (124h)` / `2.4d (58h)` | Wait cites obsolete *"only FlowWorks and Pyrelands advance"*. **Next act:** update wait reason to one-mod advancing list (behind Ignition). |
| 63 | `BIOME_PAINT_ONCE_AT_THE_END_1` | **REAL** | `72.8d (1748h)` / `3.4d (82h)` | Standing end-of-project milestone (`wait=2027-01-15`); wait text mildly stale (*"six are held"*). **Next act:** keep wait, update prose once Step C lands. |
| 64 | `BIOME_VISUAL_BEDAZZLE_PASS_1` | **REAL** | `60.1d (1443h)` / `3.4d (82h)` | Standing end-of-project milestone (`wait=2027-01-15`); wait text mildly stale. **Next act:** keep wait, update prose once Step C lands. |

#### 4. `WAITING` (7 items — part of OWED 55)

| # | Item ID | Class | Waited (`filed` / `last`) | Proof / Basis & Concrete Next Act |
|---:|---|---|---|---|
| 65 | `RIMMANDRAKE_RELEASE_CONTAGION_JUDGE_ONE_LOOK_HIS_WORD_GIVEN` | **STALE** | `16.2d (388h)` / `6.6d (158h)` | Judge look is ALREADY released (`coverage_judge status ready`); wait cites Contagion hold (which lifts at Step C, though Contagion still waits behind Ignition and Designer roles are disabled). **Next act:** update wait reason to Designer/Ignition gate. |
| 66 | `RIMMANDRAKE_EVAL_CRYSTALLIZE_SKILL_ONCE_AFTER_EDITS_SETTLE` | **REAL** | `13.0d (311h)` / `6.6d (158h)` | Valid wait until `2026-12-03` after week 49 Crystallize pass. **Next act:** re-read `2026-12-03`. |
| 67 | `RIMMANDRAKE_ENACT_GPT_STREAMLINE_REVIEW_TRUST_NOT_SUSPICION` | **REAL** | `11.7d (281h)` / `5.1d (121h)` | Valid wait until `2026-12-05` for owner's rule-file ceiling ruling. **Next act:** act on `2026-12-05`. |
| 68 | `RIMMANDRAKE_REVIEW_RULE_FILE_LENGTH_CEILING_HE_LEFT_OFF` | **REAL** | `8.7d (209h)` / `6.6d (158h)` | Valid wait until `2026-12-05`. **Next act:** bring line counts of 4 rule files on `2026-12-05`. |
| 69 | `RIMMANDRAKE_STAGE_WRECKED_MACHINES_FIRST_LOOK_ONLY_ONE_BUILD_EVER_PLAYED` | **DONE** | `5.6d (134h)` / `37.1h` | Owner ALREADY completed the ArchSmall look (`2026-11-30 9:22 PM PST`, `OWNER.jsonl:10960`, 3 findings logged, game returned `ct_000386`). Still parked until `2026-12-03` waiting for the look that already happened! **Next act:** close citing `OWNER.jsonl:10960` & `ct_000386`. |
| 70 | `RIMMANDRAKE_ALERT_HIM_WHEN_PIPELINE_REPAIRS_END_HE_ASKED` | **DONE** | `4.6d (110h)` / `30.9h` | All 3 repair tickets of Nov 27 are closed (`8cbefaeb3c`, `8753303b66`, `OPS_RESTART_UNSTICK_BENCH_*`), and Conductor wrote `TOLD HIM: repairs complete` **3 times** (`Nov 29`, `Nov 30`, `Dec 1`). **Next act:** fix why `repairs_told.py` failed to auto-close on `TOLD HIM` and close the item. |
| 71 | `RIMMANDRAKE_RUN_LOSS_TRIAL_AFTER_RESET_HE_PICKED_WEDNESDAY` | **REAL** | `2.8d (67h)` / `2.8d (66h)` | Valid wait until `2026-12-02T20:05Z` (`12:05 PM PST` today). **Next act:** launch Trial C after noon reset. |

---

## (c) The Conductor's Decisions of `2026-12-01` and `2026-12-02`

### (c.1) Point-by-Point Audit of the 7-Point Noon Reading (`RIMMANDRAKE_ENACT_ALL_HOLDS_OFF_AT_RESET_ONLY_IGNITION_ADVANCES`)

Owner's exact words (`OWNER.jsonl:11162`, `2026-12-02T17:28:10Z` = **`9:28:10 AM PST`**):
> *"Once the system account restores (it does this first), we can switch to it and then all holds are off. One mod at a time at first, but otherwise keep no holds. We have a very cluttered field of what's allowed and not allowed. ONLY one mod first (Ignition), no other game content (art exempted). But all pipeline work, all platforms, including game access. Pushback if needed."*

| Point | Conductor's Reading (`OWNER.jsonl:11162` title) | Adversarial Verdict & Evidence |
|---|---|---|
| **Header time** | *"his ruling of about 9:35 AM PST 2026-12-02"* | **FABRICATED FUTURE TIME (`+6.8m`).** Event's own UTC timestamp is `17:28:10Z` (`9:28:10 AM PST`). Violates `conductor.md:323`. |
| **Point 1** | Switch to `system` (`./acct switch system --now`), *"unless the account plan migration job b51da2b6 is mid-write"* | **UNCHECKED / STALE FACT.** `5a33a165c8` (`Control store step 8 (account-plan)`) had already landed at **`09:27:12 AM PST`** (1 min before filing) and `rev 509` imported at **`08:55:54 AM PST`** (32 min earlier). |
| **Point 2** | Turn OFF: Claude start pause, code review pause, **the game work pause**, filler stop, `stage:in_game`, host work switches, dead item switches (`17`) | **DIRECT TECHNICAL ERROR.** Turning `ticket_lane.game_work_pause` OFF disables one-mod gating on **6 starters** (`list_dispatch`, `codex_lane`, `testq_idle_filler`, `testq_fault_rerun`, `red_dispatch`, `quiet_scan`), violating *"ONLY one mod first (Ignition), no other game content"*. (`runbook.md` Pushback #4 caught this afterward.) Also, the Conductor itself then added 6 more `item:` OFF switches (`ct_000514`–`ct_000519`) over the next 2 hours. |
| **Point 3** | Replace clutter with `mod_pipeline.advancing = Ignition`; *"FlowWorks 0.2.0, Gimme Some Slack 0.2.1, Pyrelands 0.3.0 and the six held biome mods wait behind Ignition. Do NOT lift a mod's hold before the one-mod rule is seen to hold it (a dry tick launches nothing but Ignition)."* | **FOUR ERRORS IN ONE POINT:** (1) **Wrong mod count:** `acts.jsonl` `rev 503` has **8** owner holds, not 6 — it forgot **`Graffiti`** (`rev 5`) and ignored **`PyrelandsMechanics`** (`rev 249`). (2) **Stale version name:** cited `"Gimme Some Slack 0.2.1"` even though GSS 0.2.1 was cancelled Dec 1 (`e9bc696755`) and GSS 0.3.0 passed (`c5312bea70`). (3) **Unverified assumption:** promised `mod_pipeline.advancing = ["Ignition"]` would hold waiting mods without checking `maturation_autonomy.widen`, which appends every discovered concept on tick 1. (4) **Impossible check as stated:** a dry tick on the live store *while holds still stand* proves nothing (`runbook.md` Pushback #1). |
| **Point 4** | *"All pipeline work runs, on Archmagi, SteveDesktop and the Work Desktop, with game access"* | **ASPIRATIONAL, NOT MEASURED.** At `9:28 AM PST`, Work Desktop was dead on `origin/main` (`ModuleNotFoundError: control_snapshot`, `4eba654b75`), ~10 pipeline tickets were stuck behind `intake_pause` (`runbook.md` Section 3), and SteveDesktop's two RimWorld games still had `RIMMANDRAKE_ADMIT_LIVE_MOD_TESTS_STEVEDESKTOP_GAMES_SAT_IDLE` open. |
| **Point 5** | *"Ignition starts only when its readiness list reads READY; its judge brief calibration comes first and can run on Opus through agy before noon."* | **RIGHT ON READINESS, BLIND ON POOL COST.** Keeping Ignition behind `readiness.md` was right, but launching 2 Opus jobs through `agy` simultaneously (`9:38–9:55 AM PST`) without checking pool burn rate emptied `61%` of the 5-hour pool (`78% → 17%`) in 20 minutes (`ct_000512`, `ct_000513`), aborting calibration before noon. |
| **Point 6** | Keep as rules (not holds): five acts, no flyer flight, raid test pause, no faction work, no worldgen, steven sparingly, Codex pace until Tue Dec 8. | **MISSED MACHINE ENFORCEMENT OF FACTION RULE.** Correctly preserved standing rules, but failed to recognize that `PyrelandsMechanics`'s owner hold (`rev 249`) IS the machine form of "no faction work"; lifting it would expose it to Designer passes (`runbook.md` Pushback #3). |
| **Point 7** | Propagate to `CLAUDE.md`, `CONDUCTOR_GOALS.md`, `list_dispatch` pause texts. | **CORRECT, BUT ALREADY 5 DAYS BEHIND.** `CONDUCTOR_GOALS.md` has not been updated since `2026-11-27`. |

### (c.2) Audit of the Noon Runbook (`design/specs/2026-12-02-noon-holds-off/runbook.md`)

- **What `runbook.md` got right:**
  - Tested on an isolated copy of `control.db` (`rev 509`, `rehearse.sh`) before touching live state.
  - Caught **F1** (`maturation_autonomy.widen` launching 6 waiting mods), **F2** (`list_dispatch.game_work` missing heading/prose-named non-Ignition tickets — catching `LeaningScrub` and `STRIP_HELD_BIOMES`), **F3** (~10 pipeline `MISS` tickets trapped by `intake_pause`), **F4** (`left_open_continue.py`, `fast_add.py`, `./tweak`), and **Pushbacks 1–6** (keep `game_work_pause` ON, keep `mod:Ignition` OFF, keep `mod:PyrelandsMechanics` held/OFF, add `--model` to `work_router --provider gemini`).
  - Correctly gated Step C behind zero `LEAK` on `rehearse.sh`.
- **What `runbook.md` missed (verified directly in code and confirmed in `infrastructure/agents/outside_review/noon_one_mod_rule/00_read.md`, `31377dcef3`):**
  1. **Four unlisted LEAKs:**
     - `stop_resume.py` (`classify`, `resume`, `sweep`) — passes `skip_launch_checks` to `DH.launch` with no check on `mod_pipeline.advancing` or `game_work_pause`; resumes fleet-stop-killed non-Ignition runs once holds lift.
     - `testq.py::admit` / `ready` / `cmd_submit` + `pipeline_admit.live_mod` — `admit()` never rechecks pending jobs; `cmd_submit` skips `pause_refusal`, and `live_mod()` falls back to `_discovered()`, admitting direct `testq submit` for any discovered mod.
     - `gemini_worker.py` on `origin/main` (`72aa1b697`, marked `RIGHT` in runbook row 6) — `read_held_mods` ignored `control` switches and advancing lists, and `select_unmarked_checked_tickets` ignored `game_work_pause` and `home: game:*`. *(Partially fixed by `1c7ad6638e..fd98a0b59d` at `11:29:25 AM PST`, though `home: game:*` on unmarked tickets still needs confirmation under `RIMMANDRAKE_CLOSE_ONE_MOD_LEAKS_THE_BLIND_READ_FOUND`.)*
     - `judge_beside.py::main` + `detached_helper.py` / `work_bundle.py` hand doors — check only `control.blocked`, never `mod_pipeline.advancing`.
  2. **Two factual inaccuracies in Section 3:**
     - Row 15 claimed `./tweak` has *"no gate on the mod at all (neither hold nor advancing list)"* — false: `tweak.py::control_read` (L344–350) checks `C.blocking(..., f"mod:{key}")`, honoring holds/OFFs today (lacks only `advancing`).
     - Row 19 marked `-onboard` `RIGHT`, missing that `list_dispatch.py::onboard_facts` (L2304) inherits the exact F2 `game_work` heading/prose leak.
  3. **Stale Check `D8` (`runbook.md:80`):** Lists only `item:RIMMANDRAKE_BUILD_GEMINI_WORKER...`, `mod:Ignition`, `mod:PyrelandsMechanics` as `OFF`, omitting the 6 new active Work Desktop `item:` `OFF` switches (`ct_000514`–`ct_000519`).

### (c.3) Machine, Account, Provider & Pipeline Routing (`2026-12-01` to `2026-12-02`)

| Failure Mode | Measured Evidence (`2026-12-01` – `2026-12-02`) |
|---|---|
| **Left machines / accounts / games idle with work waiting** | **Codex:** sat idle **7 hours** on Dec 1 (`OWNER.jsonl:11009`, `RIMMANDRAKE_BURN_CODEX_LANE_FULL_RATE_IT_SAT_IDLE_SEVEN_HOURS`). **Work Desktop:** left single-threaded (`RIMMANDRAKE_RUN_GEMINI_WORKER_SLOTS_SIDE_BY_SIDE_*` 15.1h open), broken by control migration (`4eba654b75`), then **explicitly told to stand by until noon** (`OWNER.jsonl:11186`). **SteveDesktop:** refused sends via Archmagi's `/` disk free (`11.8 GB` vs `927 GB` actual, `BENCH.jsonl:51126`), then stalled twice on `SettingMissing` (`2:51 AM` & `4:06 AM PST` Dec 2) because Archmagi migrated steps 1 & 2 before snapshot delivery; live games ticket still open `156.4h` (`OWNER.jsonl:10138`). |
| **Unmeasured burn & wasted duplicate launches** | **Pool collapse (`ct_000512`, `ct_000513`):** 2 concurrent `agy` Opus jobs drained `78% → 17%` of the 5-hour pool (`87% → 56%` weekly) in 20 minutes, forcing both to be killed. **Duplicate job (`ct_000510`, `ct_000511`):** launched Archmagi job `rm-gemini-job-c82bc49e` to build `snapshot.json` while Work Desktop was already fixing `read_held_mods` via `acts.jsonl`, killed after 4 minutes. **Dead-host sends (`OWNER.jsonl:11181`):** sent two `--provider gemini --host SteveDesktop` jobs at `10:12 AM PST` to a host without `agy`, stuck permanently because `work_router` has no withdraw command. **FlowWorks loop (`ct_000500`–`504`):** 3 runs in 1 hour (`3:52`, `3:55`, `4:31 AM PST` Dec 2) tripped `mod:FlowWorks` stops before Conductor switched off `SELFTEST_FIX_FLOWWORKS_STOCK_ELFQ_JHJJ`. |
| **Did by hand what the pipeline should do** | **`133` of `140` control-store acts (`95.0%`)** on Dec 1–2 were `BENCH@Archmagi`, including **`58` manual `item:` `OFF` acts** and **`46` `ON` acts** fencing hand-launched runs (`ct_000388`–`390` toggled the same item 3 times in 3 minutes). **`85` single-ticket `detached-bench` runs** vs `41` bundle mentions (violating `conductor.md:156`). Manual SteveDesktop store seeding (`2:56 AM`, `4:06 AM`), manual `control_acts_export.py` at noon, manual polling of router Codex units (`"check the unit by hand"` on `#40`, `#41`), manual Work Desktop branch pickup/tell (`#48`). |
| **Decided / wrote with no evidence** | **`40` future-dated timestamps** and **`164` `"about HH:MM"` estimates** on Dec 1–2 (`conductor.md:323` violation). Told owner Ignition's v1 was waiting on him without checking Nov 30 notes (`OWNER.jsonl:10913`). Promised `mod_pipeline.advancing` confined `maturation_dispatch` before testing on a copy. Wrote `TOLD HIM: repairs complete` **3 times** without diagnosing why `repairs_told.py` never closed `#70`. |

---

## (d) Standing Adversarial Review Plan for the Conductor's Work

The owner's order (`OWNER.jsonl:11189`): *"have it make plans to adversarially review your own work... you aren't an orchestrator, you're a custodian of the whole system."*

An effective audit cannot depend on the Conductor choosing to run it, summarizing it, or editing it. The standing design below splits **deterministic Python checks** from **independent blind-model judgment** and delivers results through a **Conductor-immutable channel**.

### 1. Architecture: Two Layers, Zero Conductor Self-Grading

```mermaid
flowchart LR
  subgraph Sources ["Read-Only Ground Truth (origin/main)"]
    O["OWNER.jsonl & BENCH.jsonl"]
    A["control/acts.jsonl"]
    G["git log & CONDUCTOR_GOALS.md"]
    S["Work starters & STATUS.md / accounts"]
  end
  subgraph Layer1 ["Layer 1: Deterministic Python (0 LLM)"]
    P["src/RimMandrake/Utils/conductor_audit_checks.py"]
  end
  subgraph Layer2 ["Layer 2: Blind Reader (Work Desktop Gemini)"]
    R["Non-Claude outside-reviewer seat (reads raw ownerSaid + code, never Conductor summaries)"]
  end
  subgraph Delivery ["Tamper-Evident Owner Delivery"]
    B["Branch outside-review/conductor-audit-<date> -> infrastructure/agents/outside_review/conductor_audit/"]
    D["Direct Owner Page: synced GDrive / phone dashboard CONDUCTOR_AUDIT_NOW.html"]
    I["Publish gate: selftest_conductor_audit_immutable.py blocks BENCH/CONDUCTOR edits"]
  end
  Sources --> P
  Sources --> R
  P -->|"audit_metrics.json (exit != 0 on P0)"| R
  P --> Delivery
  R --> Delivery
```

### 2. What Is Checked (Deterministic + Blind Reader)

| Check Suite | Executor | Exact Rule & Failure Condition (Red Flag) |
|---|---|---|
| **C1. Owner-Word SLA & Contradiction Check** | Deterministic Python (`conductor_audit_checks.py`) + Blind Reader | Every `ownerSaid`/`byCard` event in trailing 7d: (a) **Red** if open `>24h` with no valid dated future `wait` or owner `block`; (b) **Red (P0)** if an `ownerSaid` item is `dropped` without a matching later `ownerSaid` authorizing the drop; (c) **Red** if `close` timestamp precedes `ownerSaid` by `>10m` (retroactive recording) or uses `uncheckedLifted=True` with empty reason. Blind reader compares verbatim `ownerSaid` against landed diff/acts for semantic contradiction. |
| **C2. Owed-List Rot & Goals Freshness Check** | Deterministic Python | Parses `queue CONDUCTOR --owed --all` + `model.replay()`: (a) flags every item whose `caused_by` is `done`/`dropped` for `>6h` with no Conductor action; (b) flags every expired `wait_until` (`< now`); (c) flags repeated `TOLD HIM` notes (`>=2`) on an open item; (d) flags `CONDUCTOR_GOALS.md` if its newest heading is `>24h` older than any priority/scope `ownerSaid` event; (e) fails if rot rate (`DONE+DEAD+STALE / total`) exceeds **`15%`**. |
| **C3. Timestamp & Evidence Integrity Linter** | Deterministic Python | Scans all `OWNER.jsonl` and `BENCH.jsonl` events since last audit: (a) **Red (P0)** on ANY PST clock string `> 1.5m` AFTER the event's own UTC `ts` (excluding explicit future-schedule contexts like `until`/`reset`/`due`); (b) **Warn/Red** on `>= 3` `"about HH:MM"` Conductor timestamps in 24h (`conductor.md:323`); (c) flags quantitative Conductor claims lacking `MEASURED`/`ESTIMATE`/`UNMEASURED` tags. |
| **C4. Idle-Asset Utilization & Burn-Spike Check** | Deterministic Python | Cross-reads `acts.jsonl`, `outside_reviewer_log.md`, `gemini_worker/STATUS.md`, `accounts.py` history, and `game_lock.py` logs: (a) flags any provider/host (Codex, Work Desktop Gemini, SteveDesktop, ArchSmall/Steve1/Steve2) idle `>60m` while eligible work exists in `list_home.py offer` or `claims`; (b) **Red (P0)** on any pool drop `>= 25%` within `30m` caused by concurrent Conductor-launched jobs (`ct_000512`/`513` pattern). |
| **C5. Manual-Bypass & Pipeline-Chore Check** | Deterministic Python | Counts `BENCH@Archmagi` acts in `acts.jsonl` and single-ticket `detached-bench` launches in `BENCH.jsonl` over trailing 24h: (a) **Red** if `BENCH` executes `>= 5` manual `item:` `OFF`/`ON` acts in 24h without a linked structural fix ticket; (b) **Red** if single-ticket Conductor launches on the same home exceed work-bundle launches (`conductor.md:156`); (c) flags manual polling/seeding notes (`"check the unit by hand"`, `"seed ... by hand"`). |
| **C6. Blind Ruling-to-Code Audit** | Blind Reader (Work Desktop Gemini) | Triggered on every new `RIMMANDRAKE_ENACT_*` item, control-store plan, or runbook: reads ONLY (1) raw `ownerSaid`/`byCard` text from `OWNER.jsonl`, (2) `acts.jsonl` live holds/settings, and (3) actual starter Python files — **never** the Conductor's summary — and outputs a `LEAK` / `CONTRADICTION` / `OMISSION` table before execution (replicating what `00_read.md` just proved works). |

### 3. Cadence & Event Triggers

- **Daily Standing Audit (`06:00 AM PST`):** Work Desktop LaunchAgent `com.mandrake.rimmandrake-conductor-audit` runs `conductor_audit_checks.py --days 7` followed by a fresh Work Desktop Gemini blind session if any Red flag fires (or on a standing 1-page daily summary). Runs entirely on Work Desktop (zero Archmagi Claude spend).
- **Event-Driven Micro-Audits (within `10 min` of `origin/main` push, polled by Work Desktop git watcher):**
  1. New `RIMMANDRAKE_ENACT_*` filing or `design/specs/*/runbook.md` commit → runs **C6 (Blind Ruling-to-Code Audit)** automatically before enactment.
  2. Any `OWNER.jsonl` `ownerSaid` item transitions to `dropped` → runs **C1** immediately and alerts owner if unauthorized.
  3. `acts.jsonl` adds `>= 5` `BENCH@Archmagi` `item:` switches in 2 hours OR any `stop` citing pool exhaustion → runs **C4/C5** immediately.
  4. Any new `OWNER.jsonl`/`BENCH.jsonl` commit fails **C3** (future-dated timestamp) → posts immediate line to `LATEST.md` + owner alert.
- **Weekly Deep Audit (Sunday `07:00 AM PST`):** Full owed-queue classification (all items on `queue CONDUCTOR --owed --all`, matching Section (b) of this report) + 7-day owner-word latency & contradiction review.

### 4. Direct Delivery to the Owner & Anti-Tampering Protections

1. **Direct Owner Channel (bypasses the Conductor window):**
   - Primary artifact committed by Work Desktop on `outside-review/conductor-audit-<YYYY-MM-DD>` and auto-landed by `outside_review_lander.py` (deterministic lander, NOT the Conductor) to `infrastructure/agents/outside_review/conductor_audit/<YYYY-MM-DD>.md` and `LATEST.md`.
   - **Direct mobile/desktop visibility:** Work Desktop LaunchAgent simultaneously renders a 1-screen mobile-friendly HTML/Markdown digest (`CONDUCTOR_AUDIT_NOW.md` / `.html`) into the owner's synced Google Drive folder (`~/GDrive/Sync/` or wherever `MATURATION_NOW` / phone dashboards publish) — written directly by Work Desktop with zero Conductor intermediary.
   - **Exact Owner Digest Format (1 screen, Worst First):**
     - **KPI Strip:** `Owner-word 7d closure % (median / P90)` · `Owed rot % (N/M)` · `Future timestamps (24h)` · `Manual item switches (24h)` · `Idle-asset alerts (24h)`.
     - **Top 5 Red Flags** (1 line each, exact SHA / `OWNER.jsonl` line / `ct_` act ID).
     - **Actionable P0s requiring owner override or Conductor correction**, plus native path to the full report.
2. **Hard Anti-Editing & Anti-Suppression Protections:**
   - **Immutable audit directory (`selftest_conductor_audit_immutable.py` at `./publish`):** Refuses any commit authored/published by `BENCH` or `CONDUCTOR` (or lacking Work Desktop `outside-reviewer` provenance) that modifies, truncates, or deletes any file under `infrastructure/agents/outside_review/conductor_audit/`. The Conductor may only respond in a separate `conductor_response.md` or ledger note — never edit the audit itself.
   - **Tamper-evident input hashes:** Every audit report stamps the exact `HEAD` SHA and SHA-256 digests of `OWNER.jsonl`, `BENCH.jsonl`, and `acts.jsonl` at read time, plus a continuity check asserting that the previous report's SHA-256 on `origin/main` is unchanged.
   - **Deadman visibility:** If `LATEST.md` is older than `26 hours`, `ops_watch.py` (deterministic Python on Archmagi) raises `OPS_CONDUCTOR_AUDIT_STALE` directly on the fleet dashboard so the audit cannot silently die or be switched off.
   - **Model & host independence:** Runs on **Work Desktop (macOS)** using **Gemini** (different machine, different model family, different quota pool from Archmagi's Claude Conductor). Even if Archmagi's Conductor misroutes or stalls, the audit still fires and reaches the owner.

### 5. Concrete Build Path (Next 3 Tickets)
1. **Build `src/RimMandrake/Utils/conductor_audit_checks.py` + `selftest_conductor_audit_checks.py`** (deterministic checks C1–C5, seeded with real regression fixtures from today's measured failures: `OWNER.jsonl:11009` future timestamp, `RIMMANDRAKE_ALERT_HIM_WHEN_PIPELINE_REPAIRS_END_HE_ASKED` 3x `TOLD HIM`, `CONDUCTOR_GOALS.md` staleness, `ct_000512` pool collapse).
2. **Add `src/RimMandrake/Utils/selftest_conductor_audit_immutable.py`** and register it in `./publish` so `BENCH`/`CONDUCTOR` cannot modify `infrastructure/agents/outside_review/conductor_audit/`.
3. **Install Work Desktop LaunchAgent `com.mandrake.rimmandrake-conductor-audit`** + direct owner dashboard render (`CONDUCTOR_AUDIT_NOW.md`) + `ops_watch.py` 26-hour deadman check.
