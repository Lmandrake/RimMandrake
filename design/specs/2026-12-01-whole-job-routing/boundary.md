# Whole-job routing

Code: `src/RimMandrake/rimflow/work_router.py`, `src/RimMandrake/rimflow/whole_jobs.py`,
`src/RimMandrake/rimflow/codex_lane.py`, `src/RimMandrake/rimflow/gemini_lane.py`,
`src/RimMandrake/Utils/maturation_now.py`,
`src/RimMandrake/Utils/maturation_nonmod.py`, `src/RimMandrake/Utils/maturation_trend.py`.

## Accepts

An open offline ledger item (a bridge item on Archmagi with an `agy` `claude-` model, or a Maturation tick offline mod run with `build_mod` and non-live `needs`), Codex or Gemini, an optional brief file and an optional pinned host.
Archmagi owns the Workshop send lock and records the attempt before transport. Each host measures its
load, clone room and provider tools. The selected host checks admission again. The Codex account gate
stays with the Workshop lane. An explicit Gemini send uses the existing named-job authority and sign-in.
A job finishes by its own published result or the runner's returned work.

The page reads unit starts and job receipts from both machines. An ended job has a time from its
receipt or unit. The graph counts a ticket once per sample and puts the live job's provider and
machine beside the work-in-hand reading.

## Failures outside the boundary

A missing provider login or an unread host may leave no available route. An unread launch receipt
holds its claim until the host reports what happened. If a manually launched legacy job left neither
a receipt nor a current unit, its exact span may be unreadable. The page reports failed host reads.

## PROMISES

- **hand_send_carries_ordered_fix_past_temporary_stop.** `work_router.py send --ordered-fix WHY` uses
  `detached_helper.hand_order_pass` for authority. The order survives preview, the durable queue, pickup,
  transport and control admission for Codex and Gemini. The admitted spec lets the job's fresh reader and
  judge read the same order through `control.gate_order`; the mod's Temporary Stop stays set.
- **hand_send_without_order_still_refuses_temporary_stop.** A send or preview with no order still refuses a stopped mod.
- **hand_send_order_never_passes_standing_or_owner_hold.** An ordered send or preview still refuses a standing hold
  or an OWNER hold. `control.ordered_fix_passes` decides the stop exception for every caller.
- **hand_send_order_requires_conductor_window_or_owner.** A launched run or another seat cannot give
  `send --ordered-fix`; the Conductor window and OWNER can. The order records who gave it and why.

Offline simulation: yes; `selftest_whole_jobs.py` uses a temporary control store and ledger projection,
with transport and provider calls replaced by fixtures. Enforced by: `selftest_whole_jobs.py`.

- **whole_send_uses_measured_room_and_ticket_order.** An open Codex-ordered item with a non-selftest
  check reaches the whole runner. An over-line host, missing tools, a conflicting order, a stop or
  an existing claim keeps it from starting there.
- **whole_job_disk_floor_reads_each_hosts_pool.** A host's disk-floor decision uses its own pool filesystem
  and configured floor. The refusal names that pool path and the source of the floor.
- **an_uncertain_send_keeps_one_claim.** Losing the launch reply leaves the attempt claimed. A definite
  refusal permits a later attempt. Another start cannot replace a possibly live attempt.
- **whole_jobs_appear_in_work_in_hand.** A provider job appears on the Maturation page and in the
  tickets-by-hour reading with the job's item, provider and host. The graph's work count uses each
  measured span once per ticket. A failed host read is visible.
- **routed_unit_and_fleet_folder_have_the_ticket_title.** A routed unit and its fleet-readable job folder
  show the ticket ID and title on one line. Run discovery reads the job path from the unit command.

- **incidental_mod_mentions_do_not_hold_whole_jobs.** The two December evening tickets that mention FlowWorks
  in passing clear the FlowWorks hold check. Its mod home or a path in its mod folders still binds, including on
  a ticket with a pipeline home. An unplaced ticket can name its hold target with a single mod heading, as
  specified on the Workshop Pipeline boundary page.
- **routed_load_wait_survives_until_another_host_has_room.** Send takes a durable claim and says queued while pickup is pending. The applied Workshop tick tries queued tickets again without a second send. It tries any allowed machine with room unless the caller pinned one.
- **routed_load_rise_at_pickup_stays_queued.** The unit reads the load brake again before starting the provider. A load rise waits without spending a job or requiring a second send.
- **routed_ends_wake_the_conductor_once.** For an open ticket, the coordinator tells the Conductor once per ended attempt, for jobs on either machine. The line carries the item, machine, outcome, result location and unit. An unread unit or unwritten log keeps reconciliation pending. The [hand-off boundary](../2026-12-06-pipeline-integration/settled-handoffs/boundary.md) covers closed tickets, and `a_done_mod_build_end_is_quiet` covers done tick-sent mod builds.
- **an_end_reads_the_result_on_the_jobs_host.** `record_end` reads a WSL job's result template on the recorded host,
  through the existing SSH read transport when remote. A file at the same path on the coordinator cannot replace it.
  The hand-off fields, form reading, wake text and Conductor log's `STATUS` and `SUMMARY` come from that host's template.
  `selftest_whole_jobs.py::t_an_end_reads_the_result_on_the_jobs_host` exercises a remote result beside a conflicting
  local file and the `read-result` command. Offline simulation: yes; separate directories stand for the hosts.
- **a_local_or_unread_end_keeps_its_reading.** A local job reads its template without SSH. A missing template or
  failed remote read still records the end, with unread fields and the host and cause for a failed transport.
  The tests `t_a_local_end_reads_without_ssh` and `t_an_unread_remote_end_never_uses_a_local_result` decide these cases.
- **routed_showings_name_the_source_and_return_home.** Outside paths cited in the result carry their source machine. Existing files under showings are copied back to Archmagi and the receipt records the home copy or the transfer failure.
- **outside_citations_name_a_confirmed_machine.** A citation's machine is confirmed by a path read. An unconfirmed path keeps the machine that cited it. Archmagi can confirm its own paths when it settles the route.
- **work_desktop_whole_job_needs_its_own_ready_receipt.** Work Desktop is a Gemini destination. The coordinator publishes a job folder only when the worker advertises fresh load and the ability to recheck admission and report a keyed outcome. A missing worker receipt never frees the claim.
- **routed_claim_and_owned_files_return_together.** The Workshop routing claim excludes another starter. Put exact repository paths under `## Files owned by this job` in a brief or ticket to publish a hands-off block before pickup. End reconciliation removes only that block and returns the claim.
- **remote_pickup_rechecks_archmagi_authority.** SteveDesktop asks the coordinator for current ticket and account permission just before starting a provider. An unreadable answer or a newly closed gate keeps the job queued.
- **unreceived_remote_send_retries_the_same_attempt.** When SteveDesktop answers that it has no receipt, retry the same persisted packet and unit identity on that host. An unreachable host never opens a second attempt.
- **routed_start_regions_preserve_gates.** A sweep of the real send path crosses ticket gates, provider order, host load and Codex allowance. A refused or queued row starts no provider. Simultaneous sends share one durable claim.
- **a_satisfied_route_reaches_no_provider.** Before the provider starts, the worker rechecks an existing offline outcome check. A confirmed pass returns the item for ordinary closure without a provider call.
- **ended_route_retries_a_showing_after_transport_recovers.** A temporary showing transfer failure leaves a keyed copy request on the applied tick. The item and file claim return at the end while the copy waits.
- **codex_deadline_is_a_hang_guard_result.** A Codex deadline carries the hang guard state through the runner's own measured receipt.
- **a_clone_error_returns_a_job_location.** A clone creation failure ends the route with the failure and a readable job location.
- **work_desktop_transport_keeps_its_cause.** An unreadable Work Desktop receipt keeps the claim and shows the cause.
- **blind_lane_reading_names_the_cause_and_keeps_claims.** A failed Workshop Codex read names its exception in the published decision. Queued and sent routed claims stay out of the alternate lane.
- **agy_claude_whole_job_takes_bridge_on_archmagi_only.** A whole job sent through the `agy` lane with a listed `claude-` model is admitted for `needs=bridge` work on Archmagi only, books to the `agy claude+gpt` pool, and stays refused for `bridge` work on other hosts, `gemini-` models, or Codex.
- **a_mod_build_never_goes_to_the_work_desktop.** A Stage 3 build that the Maturation tick sends names its mod (`build_mod`). The route never places it on the Work Desktop, even when that machine has the most room, and a send pinned to the Work Desktop stays queued with the reason.
- **a_work_desktop_hand_back_reads_never_started.** A void Work Desktop receipt with no start time (the worker handed the job back before pickup) settles the route with `never_started`. A void receipt with a start time does not.
- **a_done_mod_build_end_is_quiet.** A tick-sent mod build (`request.build_mod` set) that ends `done` with no copy error writes no `NEEDS CONDUCTOR` line on an open ticket. The end step records one `quiet` row in `run_end_class` with `delivered=False`. A copy error, a non-`done` status, or a `done` open-ticket job without `build_mod` still writes `NEEDS CONDUCTOR` and classes `read`.
- **a_direct_ticket_job_end_reaches_the_conductor.** A job that ends on an open ticket of kind `direct` writes its
  `NEEDS CONDUCTOR` line even when the `whole_jobs` writer is live and its hand-off record goes to nobody: a direct
  line's end is the Conductor's job, as a direct launch's is in `detached_helper.finish`. A ticket whose kind cannot be
  read also writes the line; a `task` ticket under a live writer stays silent. MEASURED 2026-12-10: the Codex job on the
  direct ticket `RIMMANDRAKE_FIX_DIRECTSUN_BAR_SOURCE_NAMES_NO_FILE` landed its fix, wrote no line, and the ticket stood
  open two days (`../2026-12-04-conductor-review/remeasure_week.md`).
- **a_mod_build_offline_fixer_takes_non_live_needs.** A Maturation tick whole job that names its mod (`build_mod`, never placed on the Work Desktop) is admitted when its item has non-live `needs` (`offline`, `deploy`, `harvest`, or `owner`) across `codex_lane.send`, `codex_lane.dispatch_queued`, `whole_jobs.pickup`, `whole_jobs.run`, and `codex_lane.host_start`. Without `build_mod`, `needs=deploy`, `harvest`, and `owner` stay refused, and live-game `needs` (`game-up`, and `bridge` outside the Archmagi `agy` `claude-` rule) stay refused even with `build_mod`.
- **a_whole_job_takes_and_releases_its_ledger_lease.** Before starting Codex or Gemini, `whole_jobs.run` claims a ledger lease under `RM_ROLE_UNIT` (`rm-codex-job-...` or `rm-gemini-job-...`). The close/start guard sees the whole job as the live holder, refuses rival launched runs, and lets the job close cleanly. If another worker holds a live lease at claim, `whole_jobs.run` re-queues without starting a provider and releases any claimed game lock. When the job ends with the ticket open, `whole_jobs.run` releases the lease in `finally`; a closed ticket writes no release. Offline simulation: yes; a redirected test ledger and stub runners decide every branch.

## LIMITS

Use the existing load line and clone pool admission. Load above the line caused false reds and memory
failures on Archmagi at 37 to 50 on 14 cores on November 29. Four large clones filled SteveDesktop's
disk on November 30. The service carries the host's configured pool and check settings. SteveDesktop's
80 GiB work disk needs the local settings named in `infrastructure/stevedesktop/testcentre_env.sh`.
The provider guard is in the Conductor jobs boundary.
