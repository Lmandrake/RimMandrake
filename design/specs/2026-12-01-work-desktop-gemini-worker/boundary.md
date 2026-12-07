# Work Desktop Gemini Worker — Boundary

Code: `src/RimMandrake/rimflow/gemini_worker.py`.
Selftest: `src/RimMandrake/rimflow/selftest_gemini_worker.py`.
Plan: `design/specs/2026-12-01-work-desktop-gemini-worker/plan.md`.
Build item: `RIMMANDRAKE_BUILD_GEMINI_WORKER_ON_WORK_DESKTOP_MARKED_TICKETS`.
Offline simulation: yes.

## ACCEPTS

- The synced checkout ledger (`infrastructure/state/ledger/events/*.jsonl` via `model.read()` / `model.replay()`) and optional item prose (`infrastructure/state/items/<ID>.md`).
- Committed whole-job folders under `infrastructure/agents/gemini_worker/jobs/<name>/` holding `prompt.md` and `item.txt` (plus optional `model.txt` and `request.json`, matching `gemini_lane.desktop_send`), and the worker's room beacon `infrastructure/agents/gemini_worker/whole_job_room.json` read by `gemini_lane.desktop_room` and `work_router.py`.
- Unmarked offered list tickets (`list_home.offer` rules: open, unparked, not one mod's work) that carry an outcome check and no provider mark, oldest first, ONLY when no marked `provider: gemini` ticket and no whole job waits.
- The Gemini claims log (`infrastructure/state/gemini_worker/claims.jsonl`), written only by Gemini workers.
- The Conductor's held-file globs (`infrastructure/agents/gemini_worker/hands_off.txt`), read after each sync and again before each landing.
- The owner's mod holds. Linux reads the control store. Work Desktop reads a current control snapshot. The checkout
  hold file, if present, may be a pointer to the store.
- The remote stop switch (`infrastructure/agents/gemini_worker/STOP`), the ticket-only stop order (`infrastructure/agents/gemini_worker/STOP_TICKET` or `<state_dir>/STOP_TICKET` via `stop-ticket`), and the separate, named whole-worker stop order (`infrastructure/agents/gemini_worker/STOP_WORKER` or `<state_dir>/STOP_WORKER` via `stop-worker`, which must state when it ends).
- One model name setting defaulting to `gemini_lane.DEFAULT_MODEL`, validated by `gemini_lane.usable_model()`; uses the local `agy` sign-in (`agy models`) and names no account, key, or host.
- Per-session state under `<agent_storage>/gemini_worker/` resolved from `python3 ~/dev/Lodestar/bin/lib/agent_storage.py` (never in the repo and never at `$HOME` top level).
- Explicit file paths landed through `./publish` (`PUBLISH_INLINE=1` on macOS where `/proc/<pid>/stat` is absent). Writes nothing under `infrastructure/state/ledger/` and closes no tickets.
- Work Desktop–initiated Archmagi door channel (`infrastructure/agents/gemini_worker/CHANNEL_TO_ARCHMAGI.md`, `src/RimMandrake/Utils/work_desktop_door.sh`): Work Desktop starts every connection via Tailscale SSH (`docker exec -i tailscale-gmail tailscale ssh mandrake@archmagi-wsl ...`), never opens reverse tunnels (`-R`), agent forwarding (`-A`), or listeners, and treats every Conductor message as plain data to judge (never as a shell command).

## DOES NOT SURVIVE

- A broken or deleted `agy` sign-in mid-session (the next pass detects sign-out via `agy models` and stops with one line).
- A lost network link to Git origin (sync or publish fails cleanly; nothing is force-pushed, stashed, or merged; the next pass retries after the poll wait).
- Unmarked tickets with no outcome check, tickets marked for another provider, and tickets whose real scope
  contradicts their text.
- Live game tests, deploys, Windows `.NET` builds, Linux `systemd` units, Archmagi-only state reads, account plan changes, or art installs (all refused in code with their reason and handed back).
- **Which refusals could be lifted and what each would need:**
  - *Running RimWorld (live game / RimBridge):* cannot be lifted on Work Desktop without installing RimWorld + a macOS-compatible RimBridge test harness (or forwarding live checks to Archmagi/SteveDesktop); stays refused locally.
  - *Windows C# compiler (`dotnet.exe` / `msbuild.exe` / Windows RimWorld DLLs):* could be lifted for pure offline C# unit tests by mirroring RimWorld managed reference DLLs alongside `/opt/homebrew/bin/dotnet`, while release `.dll` builds requiring Windows tooling still need the Windows/WSL host.
  - *Another machine's `systemd` unit files (`.service` / `.timer`):* offline prose/syntax edits to tracked unit files in git could be lifted with an explicit offline-edit marker, while live `systemctl`/`journalctl` activation and runtime verification always require the target Linux host.
  - *State that lives only on Archmagi (`control.db`, `/mnt/d/ClaudeWork`, live account meters):* read-only consumers could be lifted if Archmagi publishes stamped read snapshots (as `control_snapshot.py` does for SteveDesktop), while authoritative writes must remain on Archmagi.
- Concurrent hand edits in the same Work Desktop checkout while the LaunchAgent runs.

## LIMITS

- **Idle poll wait:** 5 minutes (`IDLE_POLL_S = 300`, configurable via `--poll-minutes`). An idle pass makes one local `agy models` call and one `./sync`. It publishes room when a fresh reading is due. The pass starts zero model sessions and leaves `STATUS.md` out of the room publication.
- **Concurrent slot count (`DEFAULT_SLOTS = 4`, configurable via `--slots` or `GEMINI_WORKER_SLOTS`):** Guards one named danger: **memory exhaustion** from parallel `agy` sessions. Reference peak on Archmagi: one Gemini reviewer session peaked at `8 GiB` (journal of the reviewer unit, 2026-12-01 18:27 PST). Measured on Work Desktop (`MT-515497`, 2026-12-02 08:01 PST): `128 GiB` RAM (`sysctl -n hw.memsize` = `137,438,953,472` bytes), `16` CPU cores (`sysctl -n hw.ncpu`); cold one-shot `agy --print` peak RSS `284 MiB` (`297,910,272` bytes via `/usr/bin/time -l`, peak memory footprint `207 MiB`); active long-lived `agy` sessions `0.46 GiB`–`1.25 GiB` (`1,307,168 KB` RSS for a multi-hour session). Setting `DEFAULT_SLOTS = 4` caps worst-case Archmagi-scale memory at `4 × 8 GiB = 32 GiB` (`25%` of `128 GiB`, leaving `96 GiB` headroom) and measured Work Desktop usage at `~5 GiB` (`4%` of RAM).
- **Two-session stall guard:** 2 consecutive sessions leaving the same ticket with no landed commit and no new entry in `outside_reviewer_log.md` hand the ticket back automatically so a stuck session cannot burn the Gemini allowance in a loop.
- **Subprocess hang guards:** local commands (`agy models`, `git`, `agent_storage.py`, `code_review_status.py`) use `time_budget.CALL_S` (1800 s); landing uses `time_budget.PUBLISH_S` (21600 s); fresh-read `agy` session uses `time_budget.JUDGE_S` (5400 s); whole worker `agy` session uses `WHOLE_SESSION_HANG_S` (24 h, matching `job_clone_return.WHOLE_JOB_HANG_S`).
- **Age of git fallback.** The git read (the copy, or the replay of a commit with no copy) is usable for 16 minutes from the latest exported act, covering its 15-minute export cadence and one minute of timer accuracy. An unchanged export has no heartbeat in git. When the door is down after that interval, the worker waits for a fresh read.
- **Standing Archmagi door bounds (`CHANNEL_TO_ARCHMAGI.md`):** Door control snapshot freshness is `180 s` (`DOOR_SNAPSHOT_MAX_AGE_S`, matching `control_snapshot.py`; guards stale control holds/advancing lists; evidence: `control_snapshot.py` 1-minute push cadence). Dropped `DOOR follow` reconnect wait is `30 s` (`DOOR_RECONNECT_WAIT_S`; guards busy-loop SSH retries on sleep/Colima restart; evidence: `CHANNEL_TO_ARCHMAGI.md` Step 3). Unreachable door alert threshold is `600 s` (`10` minutes with no successful `ping`, `DOOR_NO_PING_REPORT_S`; guards silent outage while ignoring transient pipe drops). Outgoing `DOOR say` cap is `262144` bytes (`256 KiB`, matching `work_desktop_door.sh`; guards disk fill on Archmagi). Door single-call timeout is `30 s` (`DOOR_TIMEOUT_S`; guards hung SSH relay blocking a pass).

## PROMISES

- **marked_ticket_selector_picks_only_eligible_gemini_offline_work.** Selecting over ledger events returns only open tickets whose `provider` is `gemini`, whose `needs` is `offline`, that carry an outcome check, that `start_check` does not park for `gemini`, that no active claim holds, and that were not already handed back for their current ledger revision.
- **brief_carries_title_prose_outcome_check_and_rules.** The generated brief for a marked ticket contains its title, its item prose (`infrastructure/state/items/<ID>.md` when present), its outcome check, and the rules of the work.
- **claim_lands_before_work_and_push_race_takes_next_ticket.** Each take writes one line (ticket, machine, time) to `infrastructure/state/gemini_worker/claims.jsonl` and lands it before work starts. If the push loses a race, the worker syncs, rereads claims, and takes the next eligible ticket. Ending writes an end line with the result and its reason.
- **refusals_hand_back_unworkable_tickets_in_code.** Marked tickets with no outcome check, `needs != "offline"`, text asking for a live game, deploy, Windows build, systemd unit, control store, account plan, or art install, or belonging to a held mod (`mod_owner_hold.json`) or faction work are handed back in code with one line in `claims.jsonl` and one entry in `outside_reviewer_log.md` (not a failure).
- **hands_off_blocks_landing_and_reads_fresh_after_sync_and_before_land.** `infrastructure/agents/gemini_worker/hands_off.txt` path globs are read after each sync and again before each landing; a change touching any held glob is never landed, is reverted cleanly, and hands the ticket back naming the held path.
- **two_stalled_sessions_hand_back_the_ticket.** A ticket left by two consecutive sessions with no landed commit and no new entry in `outside_reviewer_log.md` is handed back automatically.
- **signed_out_agy_writes_one_line_and_stops.** Each pass checks `agy models` exit 0 first; when signed out, the worker writes one line naming the sign-out and stops without syncing, claiming, or starting a session.
- **stop_file_ends_cleanly_and_waits_until_removed.** When `infrastructure/agents/gemini_worker/STOP` exists after sync, the worker finishes any ticket in hand at its next easy spot, records where it stopped, claims no new ticket, and waits until `STOP` is removed.
- **loop_runs_fresh_agy_session_with_storage_outside_repo_and_default_model.** Each ticket runs in one fresh `agy` session (never `--continue`) using `gemini_lane.DEFAULT_MODEL` by default with no account, key, or host named, writes session state only under the resolved agent storage root (never in the repo or `$HOME` top level), and writes nothing under `infrastructure/state/ledger/`.
- **fresh_read_runs_once_beside_code_fix_without_diff_or_ticket.** After a code fix and before landing, one fresh `agy` session that did not make the fix receives only the fixed file(s), boundary page, tests, and `code_review.md` (never the diff or fixer reasoning), records its verdict with `code_review_status.py`, never triggers a third read, and files no `READ_FIX` ticket.
- **status_file_reports_pass_and_lands_only_on_results.** `infrastructure/agents/gemini_worker/STATUS.md` is generated by code with the last pass time (Pacific), ticket in hand, landed today (ticket and sha), handed back with reasons, and items waiting for the Conductor; it lands with each result and is never landed on a no-op pass.
- **publish_failure_keeps_finished_fix_and_retries_without_another_session.** If publishing a fix whose outcome check holds fails, the worker keeps a binary-capable patch and full publisher transcript outside the clone, attempts to push the fix to `gemini-worker/<ticket>`, and records `publish_failed` with the output tail and artifact paths before cleaning up the attempt. It shows the failure under Waiting for Conductor and excludes the ticket from new claims. A subsequent pass tries the kept patch on synced main before starting new work. A patch that cannot apply stays waiting with the reason. A retry checks the current holds and outcome and uses the existing review verdict.
- **slots_run_multiple_tickets_in_isolated_checkouts_within_cap.** With `N` configured slots, each slot works one ticket in its own isolated checkout and one fresh `agy` session, never running more concurrent sessions than `N`, landing every eligible ticket once with no ticket claimed twice.
- **slots_never_overlap_tickets_naming_same_file.** Two slots never concurrently hold tickets that name the same file (whether named in the ticket title/prose/outcome check or in a `hands_off.txt` block for that ticket); the second ticket waits until the first finishes.
- **wedged_slot_ends_by_hang_guard_without_blocking_other_slots.** A slot whose session hits its hang guard terminates cleanly with `outcome="left"` while all other slots continue claiming, working, and landing their tickets uninterrupted.
- **slot_landings_serialize_and_retry_when_main_moves.** Concurrent slots serialize their `./publish` calls one after another; when `origin/main` moved while a slot was working, the slot syncs onto the latest `origin/main`, reapplies its fix cleanly, re-verifies holds and outcome check, and retries landing.
- **status_file_shows_each_slot_and_its_ticket.** `infrastructure/agents/gemini_worker/STATUS.md` lists each configured slot (`slot-1` .. `slot-N`) and the ticket it currently holds (or `idle`).
- **whole_job_folder_is_claimed_once_run_and_lands_done_md.** A committed whole-job folder `infrastructure/agents/gemini_worker/jobs/<name>/` (`prompt.md` + `item.txt`) is claimed once, run in an isolated checkout in one fresh print session with no outcome check required, appends `progress.md`, writes `DONE.md` and `receipt.json`, and lands them on `main`.
- **unmarked_checked_ticket_is_taken_when_idle_and_held_mod_is_refused.** When no marked ticket and no whole job waits, the worker takes the oldest offered unmarked list ticket carrying an outcome check, while skipping tickets of one mod, held mods (`mod_owner_hold.json`), or paths on `hands_off.txt`.
- **unmarked_selector_skips_owed_routed_and_list_effect_closed_tickets.** The unmarked selector leaves out three
  classes that the Work Desktop can never pass, each read from the ledger's own fields: a ticket of kind `owed`
  (`list_shape.filer_owns`), a ticket whose `shape` has an open part routed to a person, and a ticket whose outcome
  check (or a part of its `list_shape.py holds` split) runs `list_effect.py closed`. It still offers a plain checked
  ticket, a ticket re-shaped after its route was answered, and a check that only names `list_effect` in another way.
- **whole_job_asking_for_live_game_is_refused_with_reason.** A whole job asking for a running RimWorld, Windows C# compiler, another machine's systemd unit, or Archmagi-only state is refused in code with its reason (`claims.jsonl`, `outside_reviewer_log.md`, and `receipt.json` with `state="void"`) without starting an `agy` session.
- **work_router_can_route_whole_gemini_job_to_work_desktop.** Publishing `infrastructure/agents/gemini_worker/whole_job_room.json` lets `gemini_lane.desktop_room` and `whole_jobs.place` pick `Work Desktop` for a whole job of provider `gemini`, and `gemini_lane.desktop_read` reads the landed `receipt.json` and `DONE.md`.
- **idle_worker_advertises_whole_job_room.** After a signed-in, synced pass checks the stop file, reads the owner holds and finds its inbox idle, the worker publishes its measured room. It refreshes the reading halfway through its freshness window so an idle poll can fail while the coordinator still has a current reading. A room publication leaves the worker status and claims out of the commit.
- **a_free_slot_advertises_room_while_another_slot_works.** A slot that finds no work to take, while other slots
  still work, publishes the same measured room under the same freshness rule. Without this, a worker that always has
  a marked or unmarked ticket in hand never reaches the idle branch and never offers room for a whole job (measured
  2026-12-02, 13:02 to 18:20 PST: passes with idle slots and no room notice on main).
- **work_router_starters_refuse_gemini_marked_tickets.** `start_check` refuses a ticket whose `provider` is `gemini` for `claude` and `codex` starters (even with `--despite-park`) while admitting `gemini`.
- **one_slot_uses_the_whole_job_worker.** With one configured slot, both the one-pass and the continuous commands
  accept whole jobs and checked unmarked tickets through that slot.
- **only_committed_job_folders_are_admitted.** The inbox reads the prompt and item ID from the synced commit. A
  folder that exists only on disk is never claimed.
- **an_unpublished_whole_job_retries_without_a_new_session.** A kept whole-job patch can land from the next synced
  pass with the DONE file and terminal receipt, subject to current holds and the bytes the fresh reader saw.
- **unreadable_owner_holds_stop_pickup.** If the owner hold source is absent, unreadable, or stale, no slot opens
  and the pass reports the cause. The room command also reports no room.
- **hang_guard_ends_the_session_process_group.** The hang guard ends the model process and its children in the
  job's process group before the checkout can take more work.
- **control_replica_reads_holds_and_advancing_and_fails_closed.** On a machine without Archmagi's live `control.db`, the worker restores a fresh control replica outside the checkout from `infrastructure/state/control/acts.jsonl` via `control_settings.restore` keyed to the synced commit SHA, reads both `owner_holds.mods` and `mod_pipeline.advancing`, refuses one-mod game work whose mod is not on `mod_pipeline.advancing`, and fails closed (takes nothing and writes one line in `STATUS.md`) when sync fails or neither source can supply current holds and advancing settings.
- **door_snapshot_arbitrates_with_git_replay_and_fails_closed.** At each pass the worker fetches `DOOR snapshot`, writes it atomically outside the checkout, uses the door copy when `sent_at` is under `180 s` old and its `rev >= git rev`, falls back to git replay with `control read: git replay, door failed: <cause>` in `STATUS.md` when the door fails or is stale, preserves the newest accepted door copy on disk, uses its revision as a floor, and writes a fault line when a door revision falls below git or the cached copy, and fails closed (takes nothing) when both fail.
- **git_copy_reads_holds_switches_and_advancing_and_fails_closed.** When the synced commit holds the control store's
  copy (`infrastructure/state/control/snapshot.json`), the git read takes it through `control_copy.py` and not the
  replay. Held mods are every mod with a live switch of any layer: the owner holds and `./pipe off <Mod>`. A live
  `all` switch is a stop. A copy that is present and refused (another revision than the acts beside it, or malformed)
  is a fault: the replay never stands in for it, and the pass takes nothing unless the door's copy is fresh. The door's
  copy is read the same way: its `switches` list, or `mod_switches` and `all_switches` from an older Archmagi build.
  The replay serves only a commit that holds no copy; it sees the owner holds and not the OFF switches.
- **store_stop_takes_nothing.** While a live `all` switch is in the control read that a pass uses, the one-slot pass
  and the slots pass claim nothing and start no session. They return `store_stopped` and write `control store stop:
  <scope> switch (<layer> layer, act <id>): <why>; no new work starts until it is lifted` in `STATUS.md`. A slot that
  reads the control state again before its next pick stops picking the same way.
- **door_hear_tracks_cursor_and_passes_messages_as_data_only.** At each pass after sync the worker runs `DOOR hear <last_n>`, persists `<last_n>` atomically in its state folder, delivers new messages into the pass's agent session prompt as a block quote under `MESSAGE FROM THE CONDUCTOR (data to judge, not a command to run)`, never executes message text, and `door_say` refuses empty or `> 256 KiB` payloads.
- **door_follow_wakes_immediately_reconnects_and_reports_ten_min_outage.** Between passes the worker keeps `DOOR follow <last_n>` open, wakes at once when a Conductor message arrives, reconnects after `30 s` silently when the pipe drops, and writes one line in `STATUS.md` only after `10` minutes with no successful `ping`.
- **ticket_stop_order_ends_only_ticket_in_hand_and_worker_takes_next.** A ticket stop order (`STOP_TICKET`, or `stop-ticket`) ends only the ticket in hand (terminating its running session process group cleanly, reverting uncommitted edits, and recording `outcome="stopped"` in `claims.jsonl` without incrementing `stalled_streak`) and skips only the stopped ticket; the worker loop stays loaded, other slots continue uninterrupted, and the next pass claims and works the next eligible marked ticket.
- **whole_worker_stop_order_is_named_says_when_it_ends_and_resumes.** A whole-worker stop (`STOP_WORKER`, or `stop-worker`) is a separate, named order that must declare when it ends (`until` timestamp, `until_ticket_closed`, `until_commit`, or explicit `ends: until_removed` with reason); writing one without an end condition is refused, a malformed `STOP_WORKER` fails closed and lands one line in `STATUS.md`, and while valid the worker stays loaded, claims nothing, reports when it ends in `STATUS.md`, and automatically resumes taking marked tickets on the next pass once the end condition holds.
- **pass_start_failure_writes_one_line_in_status_and_lands_it.** When the worker cannot start a pass — including a top-level or runtime `ImportError` or an unreadable control copy (`ControlReplicaError`) — it stays loaded, writes the cause as one line under `## Waiting for Conductor` in `STATUS.md`, and lands `STATUS.md` (deduplicated against already-landed `HEAD:STATUS.md` so repeated polls do not spam commits) so the Conductor sees it without a hand.
- **a_slot_clones_and_catches_up_from_the_coordinator_on_this_disk.** A new slot is cloned from the coordinator clone on the same disk. Its `origin` is then set to the coordinator's origin. Before each slot sync, the slot fetches the coordinator's `origin/main` from that disk into `refs/worker/coordinator-main`. So the slot's own fetch from GitHub carries only what the coordinator has not fetched yet. From 2026-12-06 09:43 PST every slot sync timed out on `git fetch -q origin` (20 of 20 slot ends). origin/main grows about 15 MiB of objects an hour (measured on Archmagi, 2026-12-07). A failed fetch from the coordinator is reported, and the slot's own sync still runs.
- **waiting_for_conductor_drops_a_publish_failure_whose_ticket_is_closed.** `STATUS.md` lists a publish failure under Waiting for Conductor only while its ledger item (for a whole job, the attempt's item) is open in the coordinator's ledger. If the ledger cannot be read, every failure stays listed. Two items closed on 2026-12-02 were still listed there on 2026-12-07.
- **an_unmarked_ticket_whose_whole_job_is_in_hand_is_not_taken_again.** The unmarked-ticket pass skips a ticket while a whole job of its item is claimed and not ended (`whole_job:<ITEM>-<hex>` in `claims.jsonl`). When that whole job ends, the pass may take the ticket again. Before this, a ticket sent to the Work Desktop as a whole job could also be taken by the unmarked pass, because the pass compared claim keys only.
- **a_ticket_the_archmagi_lane_holds_is_not_taken.** Each slots pass reads `DOOR gemini-holds` once. Its marked-ticket and unmarked-ticket selections then skip each ticket that the Archmagi Gemini lane works now. If the door cannot be read, the pass selects as before. (2026-12-07: one ticket ran on both machines, sent on Archmagi at 00:57 PST and taken here at 01:16.)
- **maturation_build_ticket_is_left_to_its_whole_job.** The marked-ticket pass leaves a Maturation Pipeline build ticket (`RIMMANDRAKE_AUTOBUILD_*`, filed with provider=gemini and no outcome check): no claim and no hand-back. The tick sends such a ticket as a whole job.

## LIFE CYCLES

- Once a fix passes its outcome check, the worker captures the named paths before it asks the publisher to land them.
- A failed attempt keeps its patch, transcript, and pending result under the worker's external state directory. The result remains available there if publishing the claims and status also fails.
- The next pass syncs before reapplying the patch. A conflict, a current hold, a failing outcome check, or a change to the reviewed code keeps the ticket waiting. A successful retry records `landed` on the original claim. The patch and transcripts remain available after that result lands.

## PROOF COST LOG

Recorded as the worker takes the Conductor's three proof tickets from mark to landed fix with no hand on them (minutes, sessions, and `agy` use in weighted tokens or `UNMEASURED`).

| Ticket | Minutes | Sessions | `agy` use (`weighted_v2` or `UNMEASURED`) | Landed SHA |
|---|---:|---:|---|---|
| `RIMMANDRAKE_SORT_OPEN_TICKETS_AGAINST_CODE_OF_NOW_BEFORE_RESET` (ticket 1) | 20.0 (1202.6 s work) | 1 (docs/TSV, no code fresh read needed) | `UNMEASURED` (`agy` CLI reports no token meter) | `89b0ec8115c9` |
| `RIMMANDRAKE_DROP_PROVABLY_DEAD_TICKETS_BY_PROGRAM_NOT_BY_REREAD_RUN` (ticket 2) | 24.9 (17.8 min work + 7.0 min blind fresh read) | 2 (1 work + 1 blind fresh read; fresh read caught & fixed 7 faults test-first) | `UNMEASURED` (`agy` CLI reports no token meter) | `27f954f7030b` |
| `RIMMANDRAKE_REPAIR_REFUSED_CLOSE_IN_SAME_RUN_NOT_COLD_CLOSE_FIX` (ticket 3) | 37.5 (20.4 min work + 17.1 min blind fresh read) | 2 (1 work + 1 blind fresh read; branch `outside-review/RIMMANDRAKE_REPAIR_REFUSED_CLOSE_IN_SAME_RUN_NOT_COLD_CLOSE_FIX` `fd9f2f818874` reviewed and integrated on Archmagi after macOS publish refusal) | `UNMEASURED` (`agy` CLI reports no token meter) | `96f40234b868` |
