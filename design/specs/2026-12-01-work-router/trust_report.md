# Work router trust report

The offline tests run the router, Workshop send lock, pickup checks and end reconciler. They supply their own clock, load, allowance, transport and outcome records. The live acceptance condition is a clean eight-ticket soak through both machines and both providers. The soak section gives the observed reading.

## December 1 evening

The replay preserves eleven recoverable sends (MEASURED from nine routed packet records and two reported refusals). The Archmagi packet and journal both show attempt `273c480b470a421d9f0f02522f363f4a` placed at 13.4 and picked up at 17.1 on 14 cores (MEASURED). Attempt `9fdacb5f50c040e78d0de878015a7e34` went from 13.9 to 15.0 on the same 14 cores (MEASURED). The further load void in the brief has no readable unit or packet in the recovered interval. The SteveDesktop Gemini refusal is in the Conductor's report and has no recoverable send time. [Evening replay](dec1_replay.json)

| Fault | Red reading before the fix | Change and green reading |
| --- | --- | --- |
| FlowWorks hold refused fish art and the router repair | `owner_hold_requires_mod_home_or_path` saw `HELD BY OWNER: FlowWorks` on the fish title. A separate run against a temporary control DB reproduced `OFF (mod:FlowWorks)` through the switch path. | Both word mentions pass the hold check. An actual FlowWorks home and a path under its folder still refuse, including the path on a ticket with a pipeline home. |
| A send looked successful before pickup, and neither full machine could queue it | `routed_load_wait_survives_until_another_host_has_room` read refused at the line. `routed_load_rise_at_pickup_stays_queued` read void on the higher pickup load. | The send receipt records acceptance into the queue. The applied Workshop tick tries eligible destinations. Pickup measures the line again before the provider call. Both cases are green offline. |
| End notices missing on both machines | `routed_ends_wake_the_conductor_once` got an empty Conductor log after an end on Archmagi. | The service end hook and the Workshop reconciler use the same attempt identity. The test sees one watcher-shaped line with the item, host, outcome, unit and result path for each provider-run disposition on each host. |
| A hand returned the item and the file block | `routed_claim_and_owned_files_return_together` observed no take for the declared file. | A Workshop claim excludes competing lane starters throughout the queue and run. A named file block is taken before pickup and returned by attempt settlement. An item may close itself or return to the ledger still open. |
| SteveDesktop showings stayed on SteveDesktop | `routed_showings_name_the_source_and_return_home` found no source machine on a result just like the ember job's. | Cited outside paths are recorded with their source. A declared showing is copied to its relative path on Archmagi. A different pre-existing file or transfer failure is visible on the route receipt. |
| One Gemini destination | `work_desktop_whole_job_needs_its_own_ready_receipt` got `choose Archmagi or SteveDesktop` for Work Desktop. | Work Desktop is a Gemini destination when its worker publishes fresh protocol and load evidence. The router publishes an attempt's prompt, item and request in the worker inbox and waits for the matching receipt. No sign-in was performed. |
| Plan omitted the machine for assigned Gemini work | `shadow_names_the_gemini_whole_job_destination` returned no machine for a Gemini-ordered offline build on a signed-in host with room. | The order gives the work access to the whole-job route. If all destinations are blocked, the plan names each cause. |
| Job guard below the measured floor | `whole_jobs_get_the_hang_guard` read 86,400 seconds (MEASURED old argument). Archmagi's `report_cards_gemini/rounds.jsonl` gives 21,288 seconds (MEASURED). | Both runners now allow 60 hours (MEASURED configured argument). The test rounds the run up to 5 h 55 min and uses a 59 h 10 min floor (MEASURED calculation). Gemini rounds share one job deadline. |

## Promises on the router page

Each row is exercised by the same-named test in `src/RimMandrake/rimflow/selftest_work_router.py`. The test reads are offline.

| Promise | Passing reading |
| --- | --- |
| `stale_readings_are_labeled` | An expired sample displays its last reading and age while its usable allowance is unknown. |
| `unread_sources_keep_their_reasons` | An I/O error identifies the unread source and keeps the count unknown. |
| `unread_inputs_do_not_look_empty_on_the_page` | Failed meter, host and lane reads stay visible beside the readable work. |
| `missing_gemini_marker_is_an_empty_read` | A missing marker yields no sign-in evidence. A refused stat retains its cause. |
| `allowance_names_unread_inputs` | Missing plan inputs and a plan with no applicable step have distinct readings. |
| `daily_allowance_keeps_the_weekly_pool` | Pacific midnight and dated changes preserve the weekly pool and require a fresh reading after reset. |
| `codex_orders_never_fall_back_to_claude` | A Codex order waits through an unread meter and takes Codex when the gate opens. |
| `structured_provider_orders_bind_shadow` | Codex, Claude and Gemini orders survive offer projection and keep their provider. |
| `shadow_routes_use_ready_work_and_reported_room` | The expected Codex, Gemini, Claude and wait rows cite the measured snapshot. |
| `dec1_morning_shows_why_codex_is_idle` | The stale allowance and absence of ready work are both shown. |
| `routes_use_recorded_evidence_and_weighted_spend` | The recorded destination survives, and reported spend uses weighted tokens. |
| `commands_only_read_and_render` | The three screen commands read the supplied snapshot and make no claim or launch. A missing record source stays visible. |
| `shadow_names_the_gemini_whole_job_destination` | An ordered offline build names Archmagi or the ready Work Desktop. Full or signed-out destinations give their reasons. |
| `whole_job_screen_shows_queue_start_and_end_evidence` | The screen gives provider, machine, state, measured time and the cause of the wait. |
| `dec1_replay_shows_four_wrong_provider_starts` | Four SteveDesktop starts (MEASURED from the tracked fixtures) retain both provider fields and today's starter parks them. |
| `replay_counts_reset_room_only_with_evidence` | A reading is available for a measured reset with eligible work. The actual historical reset total is UNMEASURED. |
| `dec1_evening_replay_keeps_source_evidence` | Both observed above-line pickups replay as queued. Missing pickup measurements stay UNMEASURED. |

The [whole-job boundary](../2026-12-01-whole-job-routing/boundary.md) adds the send, claim, unit, end and result promises. The matching tests run in `selftest_whole_jobs.py`. The [runner boundary](../2026-12-01-conductor-jobs/boundary.md) records the hang guard and clone return rules.

The hold repair landed at `442f50800e2c`. On Archmagi the live ledger and control reads returned no FlowWorks hold or refusal for `RIMMANDRAKE_LAUNCH_FRONT_BACK_REDRAW_FIVE_CREATURES_HE_PICKED`. The regression fault closed at `b5e261ac93fe`. The test exercised the route decision without starting another fish run.

The core route landed at `9724a14dc642`, receipt and transfer recovery at `679f38da8368`, the live screen, replay and watcher exclusion check at `e6512b2d76f3`, and the 60-hour guard at `15f47539451e`. The core used the publish door's selected dependency suite. The later code commits kept whole-tree checks and cite their directly run scoped suites in their publication trailers.

The mutation run reinstated the word hold and load void, skipped the queue drain, end line, showing copy and file release, hid the Work Desktop destination, skipped the authority round trip and same-key retry, opened the load brake, removed the screen and replay rows, and restored the old deadline. Each matching check failed through its own assertion.

## Offline state sweep

Offline simulation is **yes**. The send sweep calls the real `codex_lane.send` with the real lock and a temporary state file. It crosses 840 regions (MEASURED by the test's distinct input tuples). The dimensions are ticket state, pinned machine, provider, Codex meter, load and whether the provider order matches. The separate tests call the real pickup, attempt reconciliation, renderer and runner paths with fake outer services. The earlier [hardening report](hardening_report.md) has the shared starter and account-plan sweeps.

| Region | Reading |
| --- | --- |
| Open, held, switched off, parked, leased, another job live, closed | The open matching order may queue or place. The other ticket gates refuse. An order for another provider refuses. |
| Both WSL machines, below, at and above the line, unread or unreachable | A measured reading below the line can place. At the line, over it or unread, the host is unavailable. The queue tries another eligible host unless pinned. The remote transport error survives in the wait. |
| Codex over its line, at it, or unread | Only the open Codex gate admits a Codex pickup. The existing explicit Gemini authority uses the Gemini route and its sign-in evidence. A Gemini usage meter was unavailable. |
| Queued through a Conductor restart | The send writes the claim and request before transport. A later tick reads the stored bytes and picks up the same ticket. No Conductor process owns the pending job. |
| Ambiguous sent attempt, followed by an unread host or a missing receipt | An unread host keeps the attempt, even when the control store has issued a kill. A confirmed missing receipt permits retransmitting the same attempt to the same host. The host lock, unit name and keyed receipt keep retries on that attempt. |
| Two explicit sends at the same moment | One claim wins the Workshop lock. The test measures one launch from two callers. |
| SteveDesktop sees an older control reading | The remote pickup waits when Archmagi reports a newer item stop. |
| Worker ends normally, errs, stalls, is killed, or hits its guard | An ended attempt returns through the service callback or a later tick. The log writer is idempotent for the unit identity. |
| A worker closes its ticket | It can publish its close. Reconciliation returns its claim and file block without changing the ticket's ledger state. |
| A worker leaves the ticket open | Reconciliation records the result and returns its claim and file block. The run receipt alone makes no ledger close. |
| An offline outcome check already holds at pickup | The worker would have called the provider before the fix. The red test now sees an ordinary return with a record of the passed check and zero provider calls (MEASURED). |
| Clone cannot be made | The provider wrapper can end without a clone. The end receipt names the runner error and job directory. |
| Live game work | The whole-job route admits only offline work. The brief carries the owner's five acts, and the live soak census excludes them. |
| Work Desktop runner | The router transport is covered with a fake readiness and worker reply. Live worker pickup and end receipts are still owed from that side. |

## Soak

The earlier first-evening runs are fault evidence. The Archmagi offer census at about 22:56 PST returned 14 checked tickets (MEASURED by parsing offer rows). Ten failed live pickup eligibility (MEASURED against both provider variants). The game-work pause covered the six creature rows, salvage winch and both bridge checks. The review pause covered the router review. The remaining four are the maximum available in this census, before checking file conflicts and whether a remaining act exists. No pause was lifted.

Archmagi's Gemini room command from the service PATH gave 6.09 on 14 cores at 22:58 PST (MEASURED). The first remote interactive reading used a PATH without the CLI and was discarded. A reading at about 22:37 PST gave 22.29 on 14 (MEASURED from the 1-minute load and core count). The latter was an observation during development, outside the acceptance soak.

| Checked ticket from the offer | Admission or remaining work |
| --- | --- |
| `DONOR_MUTATORS_MIGRATE_TWENTY_TWO_CAME_HOME` | Bridge work and game-work pause. |
| `OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY` | Routed on the SteveDesktop Codex rail without a provider call. At pickup the recorded offline check already held. |
| `OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ` | Archmagi Gemini send returned `the lane already holds this item (landing)`. The unit is an earlier Codex lane result waiting to land. |
| `RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_824A12E448_BLIND` | Code review pause. |
| `RIMMANDRAKE_FINISH_SALVAGE_WINCH_ART_AND_KEELHOIST_PAIR_STILL_A_CAPSTAN` | Game-work pause on work that names TheSump's files. |
| `RIMMANDRAKE_MOVE_TICKET_LANE_STEERING_INTO_STORE` | Separate store migration already in doing state. Its launch paths include the held control and shared lane code. |
| `RIMMANDRAKE_RESEAT_HEEMIN_FACINGS_DROPS_WHEN_IT_TURNS` | Game-work pause on its art home. |
| `RIMMANDRAKE_RESEAT_MIRRIK_NORTH_RISES_WHEN_IT_TURNS` | Game-work pause on its art home. |
| `RIMMANDRAKE_RESEAT_MURRIN_FACINGS_BATCH_ACCEPT_DROPPED_IT` | Game-work pause on its art home. |
| `RIMMANDRAKE_RESEAT_TARRUQ_NORTH_TEN_PERCENT_DROP` | Game-work pause on its art home. |
| `RIMMANDRAKE_RESEAT_VHAKK_NORTH_SMALLEST_OF_SIXTEEN_HOPS` | Game-work pause on its art home. |
| `RIMMANDRAKE_RESEAT_VIZHIK_FACINGS_SINKS_WHEN_FACING_YOU` | Game-work pause on its art home. |
| `RIMMANDRAKE_SETTLE_LANE_LEFTOVERS_OF_NOV_19_SITTING` | The remaining check fails. The ledger says the open dependency belongs to the study, the outcome timer closes the parent, and nothing remains for a helper. |
| `WORLD_STARS_REPAIR_STILL_SPINNING_FOR_NOBODY` | Bridge work and game-work pause. |

The SteveDesktop send said queued and reported 4.1 on 18 cores (MEASURED). Unit `rm-codex-job-b98661bc6bba41d38b5fc3e7059b1850` ran the existing check and returned `the outcome check already holds`. The unit journal recorded `settled: true` and ended normally. The Archmagi Conductor log has one matching watcher line at 23:27:22 PST (MEASURED by exact unit identity), with the ticket, SteveDesktop, state and result path. The route's claim returned without a hand. The other proposed live route hit a genuine landing claim.

Live acceptance remains open. This measured one live returned ticket and no provider calls from the soak. The pause, already-passing checks, active claim and ledger disposition leave no qualifying builder work in this census. The five acts, paused work and another writer's files stay out of the soak.

The multi-provider projection from the same offer reader added eight checked tickets with provider orders (MEASURED). Four were switched off or under the review pause. The other four were assigned specifically to the Work Desktop worker. Their marks and worker queue stay in place.

The live `work_router.py page` on Archmagi at 23:30 PST showed the returned SteveDesktop job and its result path. It also showed Gemini waiting with Archmagi at 18.1 on 14 cores (MEASURED), no SteveDesktop sign-in, and no Work Desktop whole-job notice. An unordered picture ticket can still need a provider decision. The sign-in reading alone gives no evidence that its requested image tool is available.

## What a hand still did

- The Conductor reads the result. This is his intended job at the end.
- A real `pipe off item:<ID>` from before the router is still the authority of whoever set it. A route uses the Workshop's own claim for its job-owned exclusion. An equivalent control-store switch needs an atomic acquire-if-absent operation and a pickup exemption scoped to the owning attempt. The held `control.py` and starter files are outside this job's edit scope.
- Work Desktop needs to publish `whole_job_room.json` with protocol 1, a fresh epoch, measured load and cores, and readiness. Protocol 1 means the worker can recheck current authority before taking a job, respect the declared file block, and publish `jobs/<attempt>/receipt.json` with the matching attempt and lifecycle state. `DONE.md` carries the result. Its worker has a separate assigned ticket.
- SteveDesktop needs the Antigravity CLI installed on its user PATH and its operator to complete Antigravity CLI sign-in in that WSL user session so the sign-in marker exists.
- This run returned its own pre-existing hands-off block with the report. Its legacy launch preceded the router's automatic file custody.

## What is not proven

- The offline tests do not measure real systemd stop delivery, SSH disconnect timing, filesystem failure, the actual worker's Git receipts or Gemini usage. A two-host run with measured service end records and an observed reconnect would decide those points.
- The code review pause is in effect. No additional model did a blind read of this change.
- A showing outside the repository has to be cited in the result for the router to locate it. Undeclared output is UNMEASURED. A failed transfer or a conflicting destination is on the receipt.
- A transfer that times out stays pending for the applied tick. The offline recovery test saves state between the timeout and resumed transfer and shows that file custody and the item claim have already returned.
- The result reader recovered three ember image paths (MEASURED) from the old SteveDesktop result. The published `fetch_showing` ran from Archmagi, read one of them from SteveDesktop over SSH into a temporary directory, and matched all 54,176 bytes (MEASURED by file length and SHA-256) against the existing Archmagi copy. That is live transport evidence for a historical showing.
- A destination's reported load and a later pickup are different observations. The router retains the machine's original line. The evening trace has no paired CPU readings by job kind.
