# Work router trust report

Eight distinct production tickets reached published outcomes through the whole-job router on Archmagi and SteveDesktop. Each had a successful runner receipt, one Conductor end notice and a returned clone. The [completed soak](#completed-soak) lists the exact attempts. The Work Desktop route has an offline pickup and return reading. Its live readiness and pickup remain unmeasured.

The offline tests run the router, Workshop send lock, pickup checks and end reconciler with their own clock, load, allowance, transport and outcome records. The December 1 and Round 2 records below describe the work at each checkpoint.

## Round 2 regressions

| Fault | Red before the fix | Green after the fix |
| --- | --- | --- |
| Wrong disk named for SteveDesktop | `whole_job_disk_floor_reads_each_hosts_pool` reproduced `SteveDesktop: disk floor: 11.8 GB free on /` in fake placement. | Each fake machine's own disk and floor decide admission. The refusal identifies the clone pool path and configuration source. Swapping which pool has room swaps which pinned route passes. `b9c74f605f` |
| Hashes on the fleet page | `routed_unit_and_fleet_folder_have_the_ticket_title` saw no ticket description in the submitted unit options. | Both provider units carry the same single-line ticket ID and title as the lane folder's `item.txt`. The unit reader still finds the job folder through `ExecStart`. `9bb09b0c94` |
| A filing had not reached main | `an_unpublished_filing_cannot_queue_a_whole_job` received `codex_live` with `awaiting launch receipt: no open ledger item`. | A local-only filing returns `refused` with “No job started”, the publication step, and a retry instruction, before transport. After the filing reaches main, even a stale local origin ref can refresh and send. `a960715b20` |

Each check also failed when the corresponding fault was planted again in memory. The guarded whole-job suite still runs the original state sweep against the real router and lane code.

The disk landing ran the selected dependency suite and whole-tree checks. It reported 110 green pipeline checks and four same-on-origin reds (MEASURED by the door). The naming and unpublished-send landings used direct scoped suites in place of a second broad pipeline run. Their normal whole-tree door stayed enabled. The two router boundary pages have 22 and 19 covered promises, respectively (MEASURED).

The disk number was local to SteveDesktop. At 23:41 PST `df -B1` measured 994,571,464,704 bytes free on SteveDesktop's `/dev/sdd` at `/` and 11,930,136,576 on `/dev/sde` at `/home/mandrake/rm`. Archmagi's `/` and `~/rm` were on the same `/dev/sdd` filesystem with 457,321,504,768 bytes free (MEASURED). The old message printed `/` unconditionally, although the pool probe already ran on the selected host and measured the filesystem holding its pool. SteveDesktop keeps its configured 12 GB floor there. Four large clones filled its work disk on November 30, so changing the admission drive to `/` would leave the job disk unprotected.

The independent disk read found two further pool faults. A clone named in item state through the old symlink path could look unused, and a malformed `RM_POOL_FLOOR_GB` escaped the named floor refusal. The reader added failing cases and repaired both in `37163ee86b`. The pool-floor suite passes with a real symlink in the temporary clone and with the bad override.

The independent naming read found a gap while the live job was checking its outcome. The launcher folder was present, but work-in-hand looked only for the provider runner's folder, which is made after that check. The new case failed before the fix. `6c028208ca` reads the active unit and its matching launcher packet during that interval. The whole-job suite and the existing Codex-order regression passed. The reader used scoped checks at this landing while the shared broad check slot remained occupied.

The naming read's aggregate receipt also expected a change to `codex_lane.py` for a Codex-order finding. The cited stopped-at-the-void-limit case already passes on the naming commit. The fall-through to the ordered wait was present at `0513dd6254`. The receipt therefore still says it could not certify that second file. No code or flag was manufactured to satisfy it.

The independent unpublished-send read found that a fresh Gemini room result could open the Claude load gate in the shadow plan. A failing fixture put the SteveDesktop Claude gate above its line and Gemini below it. `c83d46753079` keeps the two readings separate. The guarded work-router suite passes with the Gemini route open and the Claude route held.

## Round 2: December 1, 22:00–23:00 PST load series

Archmagi's Augur sample stream retained 60 records in that hour (MEASURED). One record had an unread CPU sample. The 59 paired records span 22:00:50 to 22:59:44 PST, with a largest gap of 97 seconds (MEASURED). The router uses the larger of the 1- and 5-minute load averages. All usable records read 14 cores (MEASURED).

| Group | Samples (MEASURED) | Larger load average, min / median / max (MEASURED) | WSL CPU busy, min / median / max (MEASURED) |
| --- | ---: | --- | --- |
| All usable | 59 | 5.01 / 12.93 / 20.83 | 1.5% / 41.2% / 92.8% |
| At or over the router's line | 16 | 14.05 / 16.24 / 20.83 | 16.6% / 50.1% / 92.8% |
| Below the line | 43 | 5.01 / 12.09 / 13.98 | 1.5% / 39.8% / 83.5% |

Seven above-line samples had CPU busy at or below 35% (MEASURED). The historical stream has no host I/O-wait, blocked-task, or paired Windows CPU series. Augur folds the Linux `iowait` ticks into idle. The difference between the load reading and busy cores cannot be assigned to disk. The load window and the CPU sample span different intervals. The CPU and disk contributions to the historical high load are UNMEASURED.

Keep the launch line at one per core, or 14 on Archmagi (MEASURED configuration and core count). The brake protects concurrent builds and checks from an overloaded host. Archmagi had false reds and memory failures at load 37–50 on 14 cores on November 29, as recorded in the [whole-job boundary](../2026-12-01-whole-job-routing/boundary.md). A CPU-only rule would admit starts during some above-line readings. The retained hour provides no evidence that disk or memory had spare capacity in those samples. Separate CPU and I/O readings would help explain a wait. Replacing the brake needs paired readings and observed job outcomes during sustained high demand so both kinds of saturation stay covered.

The source is `/mnt/d/ClaudeWork/augur/samples/snap-2026-12-01.jsonl` on Archmagi. The timestamp interval is left-inclusive and right-exclusive. The table counts samples, since the intervals varied and an unread sample could not be classified. The Ops Watch disk series held six records for the same hour (MEASURED). Its fields cover free space, disk events, load and pool state. It also lacks an I/O-wait reading.

The follow-up read `/proc/stat`, `/proc/loadavg` and `/proc/pressure/io` on Archmagi every five seconds from 23:49:15 to 23:54:15 PST. Of 60 intervals, 38 ended at or over the brake (MEASURED). In those 38 intervals CPU busy ranged from 20.7% to 99.5%, median 70.8%. CPU time recorded as I/O wait ranged from 0.14% to 14.76%, median 1.40%. Some-task I/O pressure ranged from 0.17% to 23.65% of elapsed time, median 3.18%. The endpoint blocked-task count ranged from 0 to 19 (all MEASURED). I/O stalls and high CPU use both occur with above-line readings. CPU ticks, I/O pressure and endpoint process counts have different denominators. The sample does not identify the device or attribute the old refusals to I/O. The readings are in `/home/mandrake/rm/runs/conductor_jobs/2219e8a647ac45c7aeedece1af40bf84/archmagi_cpu_io.jsonl` on SteveDesktop.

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
| `gemini_room_does_not_reopen_steve_claude_route` | A Gemini room reading leaves the SteveDesktop Claude load gate as measured for Claude. |
| `whole_job_screen_shows_queue_start_and_end_evidence` | The screen gives provider, machine, state, measured time and the cause of the wait. |
| `dec1_replay_shows_four_wrong_provider_starts` | Four SteveDesktop starts (MEASURED from the tracked fixtures) retain both provider fields and today's starter parks them. |
| `replay_counts_reset_room_only_with_evidence` | A reading is available for a measured reset with eligible work. The actual historical reset total is UNMEASURED. |
| `dec1_evening_replay_keeps_source_evidence` | Both observed above-line pickups replay as queued. Missing pickup measurements stay UNMEASURED. |

The [whole-job boundary](../2026-12-01-whole-job-routing/boundary.md) adds the send, claim, unit, end and result promises. The matching tests run in `selftest_whole_jobs.py`. The [runner boundary](../2026-12-01-conductor-jobs/boundary.md) records the hang guard and clone return rules.

The hold repair landed at `442f50800e2c`. On Archmagi the live ledger and control reads returned no FlowWorks hold or refusal for `RIMMANDRAKE_LAUNCH_FRONT_BACK_REDRAW_FIVE_CREATURES_HE_PICKED`. The regression fault closed at `b5e261ac93fe`. The test exercised the route decision without starting another fish run.

The core route landed at `9724a14dc642`, receipt and transfer recovery at `679f38da8368`, the live screen, replay and watcher exclusion check at `e6512b2d76f3`, and the 60-hour guard at `15f47539451e`. The core used the publish door's selected dependency suite. The later code commits kept whole-tree checks and cite their directly run scoped suites in their publication trailers.

The mutation run reinstated the word hold and load void, skipped the queue drain, end line, showing copy and file release, hid the Work Desktop destination, skipped the authority round trip and same-key retry, opened the load brake, removed the screen and replay rows, and restored the old deadline. Each matching check failed through its own assertion.

The first run's original red outputs and mutation runs are in
`/home/mandrake/rm/runs/conductor_jobs/d50db20fc4304c278a57f718b661fce2/events.jsonl`
on SteveDesktop.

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

### Round 2 offer census

At 23:44 PST, Archmagi's offer reader gave 59 ordinary offers and 73 with provider orders included (MEASURED). There were 22 with outcome checks, including the 14 above (MEASURED). The coordinator and fleet agreed that the control migration was running on Archmagi. The restart ticket's previous attempt had returned, and the scratch-dirt ticket was still recorded as landing. Ten ordinary checked offers hit a pause (MEASURED). The Nov 19 leftovers belonged to the existing study. The added checked tickets were:

| Ticket | What blocked the soak |
| --- | --- |
| `RIMMANDRAKE_BUILD_GEMINI_WORKER_ON_WORK_DESKTOP_MARKED_TICKETS` | Item switch `ct_000452`. This is the Work Desktop's build. Its status says its check already held. |
| `RIMMANDRAKE_HUNT_OLD_RULING_CONTRADICTIONS_IN_CODEX_FOR_HIS_CARD` | Item switch `ct_000420`, for the owner-directed Codex job. The ledger shows doing. |
| `RIMMANDRAKE_PROVE_NINE_OFFERED_TICKETS_BELONG_TO_HELD_MODS_BEFORE_PARKING` | The filing assigns it to the Work Desktop. |
| `RIMMANDRAKE_READ_FIX_4BE60860A3_WITH_FRESH_EYES` | Code review pause until the account reset at noon PST on December 2. |
| `RIMMANDRAKE_REPAIR_REFUSED_CLOSE_IN_SAME_RUN_NOT_COLD_CLOSE_FIX` | Assigned to the Work Desktop and covered by its file block. Its separate branch landing also had a live job. |
| `RIMMANDRAKE_RUN_GEMINI_REVIEWER_ON_ARCHMAGI_BY_TIMER_NOT_BY_HAND` | Item switch `ct_000419`. The Work Desktop returned it because the work calls for a systemd unit. |
| `RIMMANDRAKE_RUN_GEMINI_WORKER_SLOTS_SIDE_BY_SIDE_ONE_TICKET_AT_A_TIME_TODAY` | The filing assigns it to the Work Desktop. |
| `RIMMANDRAKE_WIDEN_GEMINI_WORKER_TO_WHOLE_JOBS_AND_UNMARKED_CHECKED_TICKETS` | Work Desktop assignment. This is the worker-side dependency for route receipts. |

The Conductor can review item switches `ct_000419`, `ct_000420` and `ct_000452`, reassign Work Desktop tickets after their claims return, and release the review pause at the ordered reset. The Conductor or owner can lift the game-work pause under its own authority. A pause lift would still leave the two bridge tickets outside this offline router and the active migration in its job's custody. A confirmed return or claim repair can clear an old landing claim. The already-passing restart check and the Nov 19 study remain outside the builder soak because neither supplies a remaining builder act. No switch, pause or active claim was overridden for this run.

The first offer after midnight also listed `RELAPSE_DISK_FIX_DIED_TWICE`. Its open criterion is for the Conductor to pick an alarm limit as a mindful act, so it cannot supply a soak job. SteveDesktop had a second measured disk-floor hold after midnight. The clone disk had 9,911,246,848 bytes free at 00:10 PST and the configured floor is 12 GB. The Antigravity CLI and sign-in marker were both absent on SteveDesktop. No sign-in was attempted.

The 00:20 PST recheck gave 76 offers with provider orders included (MEASURED). `RIMMANDRAKE_BLOCK_HELD_MOD_BUILDS_NAMED_ONLY_IN_TITLE` was already sent. `RIMMANDRAKE_PASS_ART_PAST_GAME_PAUSE_ROUTER_REFUSED_HIS_WORD` and `RIMMANDRAKE_RUN_SLENDER_PROOF_TONIGHT_REDS_FOUND_BEFORE_MORNING` were already queued. None was free for a second send. The Work Desktop close-repair ticket had left the offer after its separate landing, while the whole-job worker ticket was still open.

### Round 2 live queue, name and end proof

At 00:10 PST on December 2, the router accepted `OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY` on the Archmagi Gemini rail and said it was queued. The load reading was 14.8 on 14 cores and no unit existed in the send receipt (MEASURED). The next applied Workshop tick started `rm-gemini-job-9cddfb385f194cf29823d2dbba30c86d` at 00:13:57 PST without a second send.

The live Augur unit reader found the ticket ID and title, “Restart request of BENCH unmatched 3940 s…”. The fleet-page renderer showed the name from that live reading. The unit `Description` and the lane `item.txt` contained the same full line. The scheduled refresh missed the short-lived unit.

At 00:25:58 PST, the scheduled Archmagi `/mnt/d/ClaudeWork/augur/dashboard/FLEET_NOW.md` showed `RIMMANDRAKE_PASS_ART_PAST_GAME_PAUSE_ROUTER_REFUSED_HIS_WORD` with the title beginning “The game work pause refuses art tickets.” It was the real SteveDesktop Codex unit `rm-codex-job-4395017131404231aa56ed4bdcab48bf.service`. The SteveDesktop unit `Description` and the `item.txt` path extracted from its `ExecStart` agreed on the full title (MEASURED). This was an existing Conductor route outside the soak. The two captures are in `/home/mandrake/rm/runs/conductor_jobs/2219e8a647ac45c7aeedece1af40bf84/fleet_title_evidence.txt` on SteveDesktop.

At 00:14:20 PST the unit returned `the outcome check already holds` and the service confirmed `settled: true`. The Archmagi Conductor log has one end line for its exact unit ID (MEASURED), with the job's terminal result path. The router handled the same real ticket on SteveDesktop in round 1 and Archmagi in round 2. Both were check-only returns. There were zero provider calls in these live checks and the eight distinct end-to-end tickets remain unproven.

### Round 2 late soak admission

`RIMMANDRAKE_FIX_CARD_CAPTURE_FIXTURE_ON_STEVEDESKTOP` became a free checked offer after the previous census. Its exact fixture failed on SteveDesktop because it tried to open ArchSmall before the fake bridge. The router took custody of `src/RimMandrake/rimflow/selftest_report_cards.py` in `6fe207937b` and queued the Codex job with no host preference. Archmagi was at 14.2 on 14 cores. SteveDesktop's refusal named 8.63 GB free on the filesystem for `/home/mandrake/rm/runs/clones` against its 12 GB floor (MEASURED at send). This exercised the corrected disk message on a live send. `RIMMANDRAKE_RUN_SCRATCH_REAPER_ON_STEVEDESKTOP_BY_TIMER_DISK_FILLED`, filed at the same time, carried no outcome check and calls for live timer installation.

The 00:43 automatic retry kept the claim. Archmagi was at 18.0 on 14 cores and SteveDesktop had 8.59 GB on its work disk (MEASURED). The applied tick at 00:53 emitted a generic `-codex-lane blind` row without the exception text in its published reading. The original claim survived. A later dry tick read the lane, and the next applied tick placed the original request on SteveDesktop at load 6.1 on 18 cores (MEASURED). Systemd started `rm-codex-job-15952a7f573c4a88bc33ff981dba33a6` at 01:04:18 PST. No second send or hand release was needed to start it. The cause of the single blind tick is UNMEASURED.

`blind_lane_reading_names_the_cause_and_keeps_claims` recreated the failed tick offline. The red decision carried a generic sentence in the field the published page reads, while the exception was only in a separate field. `3da018c1f6ba` puts the exception in the published decision and keeps queued and sent claims in their existing custody. The check passed with the fix, failed again with the generic sentence planted, and passed with the fix restored.

That fix's independent read also exercised a failed Codex-ordered attempt. The normal start check already protected the provider order. The Workshop's own plan skipped the failed record before it could show the ordered wait. `a69a708775` retained the ticket and its failure explanation in the Codex lane. The reader verified that no provider job launches for this stopped path.

The SteveDesktop Codex run published the Cards fixture repair at `ade5abca80`. The second-game name now comes from the fixture's host. The test still requires one bridge connection to instance `b` and verifies the capture's build, tick and bytes. The full fixture passed with both `RM_HOST=stevedesktop` and `RM_HOST=archmagi` after publication. `rm-list-effect.service` closed the Cards ticket through its existing outcome check in `63b7017b9f`.

The runner returned a successful `/home/mandrake/rm/runs/conductor_jobs/15952a7f573c4a88bc33ff981dba33a6/done.json` on SteveDesktop. The Archmagi Conductor log had one notice for the unit, at 01:23:54 PST, and the router published the file-block return in `1844bdd87b` (MEASURED). The worker's SSH acknowledgment timed out after its 60-second read guard while settlement was publishing. The job's local end receipt remained readable. By 01:33:38 PST the coordinator had recorded `whole_returned`, outcome `done`, for the same unit. The file block and attempt claim returned without a hand. This was the first model-backed soak completion (MEASURED).

The Cards receipt exposed another bad host label. It cited the outcome-check evidence `/mnt/d/ClaudeWork/rimmandrake/dispatcher/list_effect/evidence/RIMMANDRAKE_FIX_CARD_CAPTURE_FIXTURE_ON_STEVEDESKTOP-1796203074.txt`. A read found the file on Archmagi and found it absent on SteveDesktop. The old receipt labeled it SteveDesktop because the worker cited it there. `outside_citations_name_a_confirmed_machine` went red with that attribution. In `3b5a0c94a5`, worker-side evidence names a host only after a path read. The coordinator can confirm an Archmagi-only path when it settles. An unconfirmed citation keeps the machine that cited it and leaves the file's host unknown. The regression passed, and the mutation restoring the old label failed. The updated reader replayed the actual receipt on SteveDesktop and left the file's host unknown. Archmagi's filesystem confirmed it independently. `whole_jobs.py` already carried its fresh-read flag from `6c028208ca`.

The end-path audit then found that the citation check reused the Conductor log's path variable. A red check reproduced a missing notice in the Conductor log and an append to an evidence file. `92afb99eca` keeps the two paths separate. The extended test checks one notice on two settlement calls, unchanged closure evidence and no file created for an unresolved citation. It passed in the guarded 22-test suite and failed when the variable was reused again. The Cards notice still appeared exactly once in the live Conductor log at the 01:42 PST recheck.

At 00:55 PST the offer read showed 91 tickets with provider orders included, of which 28 had checks (MEASURED). After `845162e429` allowed recorded art to pass the game pause, the six facing tickets passed that gate. Their checks are `list_shape.py holds` and do not decide whether the chosen art may be replaced. The recorded group card calls for new pictures for the owner's pick and names the kept pictures. The offer also exposed three ongoing art parents. `CREATURE_FACINGS_REDRAW_ONE_PICTURE_ZOO` requires separate drawing, art install and definition wiring across the listed creatures. `EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN` depends on already installed facing sets. `FACING_CAPPED_REDRAW_STUBBORN_NORTHS` includes kept images and owner picks. These parent checks did not supply eight isolated offline jobs with established custody and permission to land. The two world bridge tickets still hit the game pause.

The 01:41 PST census returned 77 ordinary offers (17 with checks) and 90 including provider orders (27 with checks), all MEASURED. `OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL` had already returned. Its existing offline check printed `HOLDS t_a_killed_units_clone_is_freed`. `RIMMANDRAKE_RUN_SLENDER_PROOF_TONIGHT_REDS_FOUND_BEFORE_MORNING` still belonged to SteveDesktop unit `rm-codex-job-e6568ecebcb2469cb4c348fb864e7cc0` (MEASURED).

`RIMMANDRAKE_SKIP_FLAGGED_FILES_IN_SYNCHRONOUS_FRESH_READS` was newly filed, ordered to Codex and free of claims. Its exact filed check failed on Archmagi with `Fresh read complete: unexpected reader start`. The router took its three declared files in `8ce418ccf0` and accepted the request at 01:43 PST, pinned to Archmagi to exercise the second machine. The interactive send queued it with `Codex CLI or Dispatch door is missing`. That SSH shell lacked `~/.local/bin`. The scheduled Workshop service includes it, where both Codex and the Dispatch door were readable (MEASURED). The pending claim stayed in the queue for the scheduled tick.

The 01:53 tick found Codex and kept the same claim queued at 16.1 on 14 cores (MEASURED). At 02:05:12, the normal Workshop tick started unit `rm-codex-job-c2aebb2ead264841b400baaddc72ad19` on Archmagi with a measured 13.1 on 14 cores. Systemd showed the full ticket ID and title. The provider completed at 02:23:48 and filed one Conductor end notice. The router returned its file block in `9e5ce3e8b0`. The attempt's result is `/home/mandrake/rm/runs/conductor_jobs/c2aebb2ead264841b400baaddc72ad19/done.json` on Archmagi. The run's own outside progress file is `/home/mandrake/rm/runs/conductor_jobs/c2aebb2ead264841b400baaddc72ad19/progress.md`.

The brief said to keep the work in the offline fixture. The provider applied that instruction to publication, reporting a commit and close on a test remote. The real `origin/main` did not contain `2d0b40351e`, and the real ticket check remained red after return. This attempt proves Archmagi provider execution and automatic settlement. The soak counts a ticket after its real outcome check passes. A corrected brief required the original production origin and kept the test doubles offline. The second attempt accepted Archmagi at 9.7 on 14 cores and started `rm-codex-job-09fa2f5cdea148d9b89070961f732317` at 02:25:40 (MEASURED).

The corrected attempt published `ae2d238be4` on RimMandrake's real main. Its door reported 25 green tree checks, 134 green pipeline checks and one demonstrably pre-existing red suite, `selftest_art_passes_game_pause.py`. The exact ticket check was run separately against Archmagi's production checkout. It printed `No paths need a fresh read` and returned 0 (MEASURED). The run published its verified close at `0a303e87ed`, with proof tied to the production SHA. Its fresh reader added sealed retry coverage in `e7c49f03eb`. The 02:41 PST census read 90 offers and 26 checked offers, with no additional checked ticket beyond the previous list (MEASURED).

At 02:45:43 PST the corrected job gave one Conductor end notice (MEASURED). The router published its file-block return in `d5ae5ac2fa`, recorded `whole_returned` with outcome `done`, and freed the runner clone. The result and the run's progress are `/home/mandrake/rm/runs/conductor_jobs/09fa2f5cdea148d9b89070961f732317/done.json` and `/home/mandrake/rm/runs/conductor_jobs/09fa2f5cdea148d9b89070961f732317/progress.md` on Archmagi. Its result lists the confirmed fresh-read receipt paths. The two published, checked Codex tickets cover one real job on SteveDesktop and one on Archmagi. Six further completions are owed, including a Gemini provider run.

The 02:12 PST census returned 91 offers including provider orders, 27 with checks (MEASURED). `RIMMANDRAKE_MOVE_TICKET_LANE_STEERING_INTO_STORE` had closed. The added checked ticket, `RIMMANDRAKE_PRESERVE_UNREADABLE_LEDGER_WHEN_FILTERING_CLAIMS`, was available and its filed check returned 1 in the real checkout. Its 02:14 send queued behind another run's unpushed Dispatcher note. That note landed at `a5e9a10b45`. The queue retained the original request, took its declared files in `74dc6a9227`, and tried SteveDesktop. There was a `start.lock` and no receipt or systemd unit. A separate read of the same SteveDesktop `list_dispatch.load_cfg` raised `control_settings.SettingMissing` for `ticket_lane.enabled`. Step 1 had migrated its settings on Archmagi, but SteveDesktop could not read that row. The unresolved attempt is keyed by `bd4c2e20ca754ba6b48419f1ab73f2be`. At 02:46 the coordinator still recorded `sent` with no unit (MEASURED). Its receipt is blocked by the missing read-only control-store projection in `RIMMANDRAKE_PUSH_STORE_SNAPSHOT_TO_STEVEDESKTOP_STALE_STOPS`. The control-store design assigns writes to Archmagi.

## What a hand still did

- The Conductor reads the result. This is his intended job at the end.
- A real `pipe off item:<ID>` from before the router is still the authority of whoever set it. A route uses the Workshop's own claim for its job-owned exclusion. An equivalent control-store switch needs an atomic acquire-if-absent operation and a pickup exemption scoped to the owning attempt. The held `control.py` and starter files are outside this job's edit scope.
- Work Desktop needs to publish `whole_job_room.json` with protocol 1, a fresh epoch, measured load and cores, and readiness. Protocol 1 means the worker can recheck current authority before taking a job, respect the declared file block, and publish `jobs/<attempt>/receipt.json` with the matching attempt and lifecycle state. `DONE.md` carries the result. Its worker has a separate assigned ticket.
- The owner's December 2 order reserves SteveDesktop for Codex. Gemini runs on Archmagi or on Work Desktop when its worker reports room.
- This run returned its own pre-existing hands-off block with the report. Its legacy launch preceded the router's automatic file custody.

### Round 2 custody and worker evidence

- The migration was still running as `rm-gemini-job-2069b97c67f14a579f04f78d010e88f0` on Archmagi. `control.py` and `control_settings.py` are in its hands-off block. The router needs a control-store item switch with an attempt token and acquire-act ID. Acquire in one transaction if the item has no effective stop and no other route owner. Repeat acquisition by the same token returns the same record. All starters observe it. Exempt only the same admitted attempt, item, provider and host in the coordinator and remote pickup checks. An independent operator or owner stop still blocks that attempt. Release with a scope, attempt and acquire-act comparison on confirmed settlement, including normal return, void, error and kill. A lost receipt retains custody, and an old release cannot remove a successor's row. The exact contract is on the ledger ticket.
- Step 1 landed in `b55860318a` with 14 settings migrated on Archmagi in act `ct_000497` (MEASURED from the migration ticket). The migration unit was still active at the 02:08 recheck. The separate SteveDesktop missing-row failure adds a deployment dependency. A fresh read-only snapshot from Archmagi must cover the migrated rows before SteveDesktop's new reader can use them. The ledger note records the live receipt failure and the exact two-host verification needed after that snapshot arrives.
- Archmagi could read the Work Desktop's marked-ticket `STATUS.md`, with a 23:00 PST last pass. Its tracked worker subtree and production room read had no `whole_job_room.json` or whole-job `receipt.json`. This leaves readiness, pickup and end UNMEASURED for whole jobs there. The worker-side ticket is `RIMMANDRAKE_WIDEN_GEMINI_WORKER_TO_WHOLE_JOBS_AND_UNMARKED_CHECKED_TICKETS`. One real protocol 1 job with the worker's matching running and terminal receipts, the end line and `DONE.md` would exercise that path.

## What is not proven

- Live systemd stop delivery, filesystem failure, Work Desktop Git receipts and Gemini usage remain UNMEASURED. The Cards receipt recovery covers the observed SSH acknowledgment timeout. A deliberate live stop or link failure has yet to be exercised.
- The code review pause was in effect in round 1. That round had no blind reader. Round 2 used independent Codex reads of the published fixes under the existing route that spends no Claude allowance.
- A showing outside the repository has to be cited in the result for the router to locate it. Undeclared output is UNMEASURED. A failed transfer or a conflicting destination is on the receipt.
- A transfer that times out stays pending for the applied tick. The offline recovery test saves state between the timeout and resumed transfer and shows that file custody and the item claim have already returned.
- The result reader recovered three ember image paths (MEASURED) from the old SteveDesktop result. The published `fetch_showing` ran from Archmagi, read one of them from SteveDesktop over SSH into a temporary directory, and matched all 54,176 bytes (MEASURED by file length and SHA-256) against the existing Archmagi copy. That is live transport evidence for a historical showing.
- A destination's reported load and a later pickup are different observations. The router retains the machine's original line. The evening trace has no paired CPU readings by job kind.

## Completed soak

The final census includes the Conductor's subsequent production sends after the two dedicated soak jobs.
Each row below is a distinct ticket. The machine named in the end notice held a successful `done.json`
with a freed clone. Archmagi recorded exactly one `slender job ended` notice for that unit and named the
same result file. Each work commit is an ancestor of production `origin/main`. Its ledger close names
that commit or a later commit that contains it.

| Ticket | Host and provider | Unit suffix | Work on main | End, PST |
| --- | --- | --- | --- | --- |
| `RIMMANDRAKE_FIX_CARD_CAPTURE_FIXTURE_ON_STEVEDESKTOP` | SteveDesktop, Codex | `15952a7f573c4a88bc33ff981dba33a6` | `ade5abca8089` | 01:23:54 |
| `RIMMANDRAKE_SKIP_FLAGGED_FILES_IN_SYNCHRONOUS_FRESH_READS` | Archmagi, Codex | `09fa2f5cdea148d9b89070961f732317` | `ae2d238be4e2` | 02:45:43 |
| `RIMMANDRAKE_PRESERVE_UNREADABLE_LEDGER_WHEN_FILTERING_CLAIMS` | SteveDesktop, Codex | `bd4c2e20ca754ba6b48419f1ab73f2be` | `8fb86009d8f9` | 03:11:41 |
| `RIMMANDRAKE_STOP_LAUNCHING_RUNS_THE_MOD_OFF_STOP_ENDS_AT_ONCE` | SteveDesktop, Codex | `38db1449842a421ea47588ae6d515f63` | `1b7d94056c72` | 05:31:01 |
| `RIMMANDRAKE_ADMIT_CLAUDE_MODELS_THROUGH_AGY_LANE_REFUSES_OPUS` | Archmagi, Gemini | `26f3588b769f407ab44086c8c785dab7` | `c10c91066974` | 09:54:14 |
| `RIMMANDRAKE_FIX_BRIDGE_REVIEW_PYTHON_FINDINGS_UNREAD_SINCE_DEC_ONE` | Archmagi, Gemini | `57f39f121da0432492d19703a996a52b` | `8e3831ede2f3` | 11:46:25 |
| `RIMMANDRAKE_LAND_HOLD_READ_DOOR_CLIENT_BRANCH_BY_READER` | SteveDesktop, Codex | `165300b9ee604954a7b79ba963d29518` | `fd98a0b59ddb` | 12:10:06 |
| `RIMMANDRAKE_FIX_CONTROL_STORE_REVIEW_FINDINGS_UNREAD_SINCE_DEC_ONE` | Archmagi, Gemini | `27ce1a80ae614abbb7565381b90d96a4` | `1f79ce434dff` | 12:37:43 |

All three Gemini receipts record `gemini-4-neon-high`. These eight verify the production route on both
WSL hosts. The earlier check-only restarts, the test-remote build, ongoing art parents and the scratch
reaper installation are outside this count. The later SteveDesktop receipt confirms that the
previously unresolved `bd4c2e20` attempt completed on the same identity after the snapshot repair
`d2e37b7721`.

The source records are the `done.json` files under `/home/mandrake/rm/runs/conductor_jobs/<unit suffix>/`
on the named host, the ledger closure events and Archmagi's
`/mnt/d/ClaudeWork/rimmandrake/conductor/log.md`. The cross-host verification is in
`/home/mandrake/rm/runs/conductor_jobs/18e8ba545e734d3d988eea6f7e31d788/soak_evidence.json`
on SteveDesktop.

## December 2 follow-up regressions

| Promise | Red before the repair | Passing reading |
| --- | --- | --- |
| `pinned_provider_unavailable_refuses_before_claim` | An explicit SteveDesktop Gemini send returned `queued` with no attempt and could never start. | The pinned send refuses before a claim. A confirmed missing provider on a permitted pinned WSL host also refuses. Load, disk and unread probes retain the wait. |
| `withdraw_releases_only_an_unstarted_route` | `withdraw --help` exited 2 and the lane had no withdrawal command. | The command on either host goes through the Archmagi Workshop lock. A queued direct route with no outstanding attempt returns its file block and claim. A sent attempt and a failed file release preserve custody. |
| `idle_worker_advertises_whole_job_room` | An ordinary Work Desktop worker pass reported `idle` and the router could read no room file. | The idle pass publishes a protocol 1 load and core reading after sign-in, sync, stop and hold checks. It refreshes the measured notice before it expires. The test reads the landed notice through the router's real reader. |

The December 2 offline rerun covers the original 840 regions. The idle Work Desktop change
landed at `45167a0b8b50`. The worker suite passed 34 checks and the whole-worker suite passed
9, including publication to a local Git origin with a fake load reading. Archmagi could read
the worker status at 12:45 PST and found no published `whole_job_room.json`. A live Work Desktop
pickup requires a fresh notice from its own process. Its user session and launchd state were
unreadable from the allowed direction of the channel.

The two withdrawal regressions passed on the local repair. An independently prepared Work Desktop
branch `5c9090520007` covers the same issue. Its assigned reader is landing that branch, so the local
overlap was held back. The production withdrawal evidence belongs to that landing.

Workshop custody and file-block release are exercised in the regression tests and produced automatic
returns in the soak. The proposed control-store item switch with an attempt token is a further
coordination change. The soak did not exercise that contract.

## December 3 follow-up

| Promise | Red before the repair | Passing reading |
| --- | --- | --- |
| `a_free_slot_advertises_room_while_another_slot_works` | A two-slot pass with one whole job published no `whole_job_room.json`. The worker published room only when a pass found no work at all. From 13:02 to 18:20 PST on December 2 it always had a marked or unmarked ticket to take, so no room notice reached main (MEASURED from the worker's commits on main). | A slot that finds no work publishes the measured room under the same freshness rule while other slots work. `6539cf7cbff5` |

The held-mod scene incident (`RIMMANDRAKE_KEEP_WORKSHOP_FROM_STARTING_HELD_MOD_SCENES`) was already covered by `abf5f90f31`. Its regression runs the real ticket shape through the Workshop decision and the Codex plan. A live Work Desktop pickup is still UNMEASURED. That pickup is `RIMMANDRAKE_PROVE_WORK_DESKTOP_WHOLE_JOB_PICKUP_LIVE`, and its check reads a `done` receipt on main.

The proposed control-store item switch with an attempt token was not built. No failure came from its absence in the soak. The Workshop claim and the file block give the same exclusion, and `routed_claim_and_owned_files_return_together` tests that exclusion.
