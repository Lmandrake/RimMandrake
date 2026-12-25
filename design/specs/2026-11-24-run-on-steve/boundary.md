# run_host.py boundary: a detached list run on SteveDesktop

Code: `src/RimMandrake/rimflow/run_host.py`

## ACCEPTS

- A host name in any letter case, an item, a brief path, the facts read from the host, and the call's model, spend cap,
  seat, next-act owner and RM_ variables.
- LOCAL: this machine. REMOTE: the host's own `detached_helper.py launch` in `~/rm/bench`, through the WSL door
  (`mandrake@stevedesktop-wsl`) with `~/.local/bin` on PATH. The host's launcher makes the clone
  (`~/rm/runs/clones/<ITEM>.det`), the footer, the host's run record, the finish note and the publish.
- `read_facts()` gets the remote login from `account_live.read`. Its banner and status fixtures are in
  `src/RimMandrake/Utils/selftest_account_live.py`.

## DOES NOT SURVIVE

- ssh that hangs past its timeout (a fact stays None, and the item stays held while status reports COULD NOT LOOK).
- A `./sync` of the host's seat clone that cannot run (a dirty clone it refuses, git down): the launch stops there (see
  **remote-launch-runs-origin-main**).

## PROMISES

- **refused-by-name.** REFUSED, by name: an unknown host; no spend cap; a login that is not the pick; no push route; no
  launcher in `~/rm/bench`; a test-lane clone (`~/rm/runner`, `~/rm/runner_b`).
- **could-not-look-named.** COULD NOT LOOK, naming the fact: any fact that is None; a host that is down.
- **no-spend-stated.** The plan never states a spend to the run.
- **wsl-door.** Every command goes through the WSL door, never the bare alias, which lands in Windows PowerShell.
- **login-path.** Every fact command runs with `~/.local/bin` on PATH.
- **every-fact-reads.** On a host that answers, every fact reads and the plan is REMOTE.
- **account-from-the-machine.** The account is `live` of the host's `claude-account --json status`; the pick defaults to it.
  The code names no account.
- **launch-argv.** The brief goes over stdin to `~/rm/list_briefs/<ITEM>.md`; the launch carries the call's model and cap.
- **a-remote-launch-carries-its-caller.** A launched run's remote launch sets its `RM_ROLE_UNIT` on the host's launcher
  (`plan(role_unit=)`, given by `detached_helper._launch_on_host`); the Conductor window's sets none. An ssh login
  carries none of this machine's environment, so the host read every `--seat BENCH` launch as the Conductor window's
  and gave a launched run's launch the Conductor's launch order (`detached_helper.launch_order`). With it the host
  decides who launched as this machine does (`principal.who`). Line
  RIMMANDRAKE_THE_CONDUCTOR_S_LAUNCH_ORDER_OF_5A1EF942F55E. Test: `t_a_remote_launch_carries_its_caller`; the whole
  path through the host's launcher and the run's fresh read: `t_a_launch_on_another_host_carries_the_order_of_its_caller`
  in `src/RimMandrake/rimflow/selftest_detached_helper.py`.
- **remote-launch-runs-origin-main.** A remote launch runs the launcher of origin/main, or does not run: the remote
  command is `cd ~/rm/bench && ./sync` and then the launcher (`in_bench`, the one text that `work_bundle.remote_argv`
  also uses). A failed sync runs no launcher, prints `COULD NOT LAUNCH: the host's seat clone could not sync`, exits 75,
  and `launch_on_host` reports it as could not launch (rc 5) and keeps no run record. The brief still reaches the host.
  Test: `t_remote_launch_runs_origin_main`, `t_a_failed_sync_is_could_not_launch`,
  `t_both_remote_launchers_share_the_sync`.
- **record-names-host-unit-item.** The record on this machine names host, unit and item.
- **live-until-the-host-says-ended.** A remote unit holds its item while it is live or the host cannot be read. Status
  reports COULD NOT LOOK when it cannot read the unit. The host's end is copied into this machine's record (`host_end`).
- **one-item-one-live-run-across-machines.** One item has one live run, whichever machine runs it. The pool clone
  `<ITEM>.det` guards one machine (`clone_holders`), but a run on a host takes the host's own clone. So each launch reads
  this machine's run records again under the item's clone lock (`detached_helper.item_held`): `launch --host` is
  refused (rc 2, `ONE LIVE RUN PER ITEM`, the run named, nothing sent over ssh) while any run here or on a host is live
  on the item, and holds the lock until its own record of the run is written; a launch here is refused while a run that
  this machine launched on a host is live on the item. A host that cannot be read counts live; a record folder that
  cannot be listed refuses, saying could not look. The run that a launch runs inside (`RM_DETACHED_UNIT`) is not
  counted. The path to pass: wait for that run's end, or stop it (`./pipe stop <unit>`). Seen 2026-11-30: the
  Conductor's run `rm-detached-bench-rimmandrake-redraw-smelter-pristine-from-1796103086` went live on Archmagi (its
  record landed 28 s after its launch time, once its clone was made), and 63 s later the lane started
  `...-1796103149` on SteveDesktop on the same item, from a tick that had read the records before that record landed;
  6 minutes of duplicate art work (RIMMANDRAKE_STOP_LANE_SECOND_RUN_ON_ITEM_LIVE_ON_OTHER_HOST). Not covered: a run
  that a host launched by itself (no record here). Test: `t_one_item_one_live_run_across_machines`.
- **stop-runs-the-hosts-pipe.** `stop_argv` runs the host's own `./pipe stop <unit> --<mode>`.
- **pipe-stop-routes-a-remote-unit.** `./pipe stop <unit>` on a unit whose record names a host runs that stop, nothing here.
- **a-stop-by-attempt-id-reaches-the-hosts-unit.** `./pipe stop rm-attempt-<key>` (the marker of a launch that was cut off
  here while its ssh ran: status `launching`, `pending_receipt`) reads the host's record of that attempt
  (`run_host.lookup_attempt`) and runs the host's own stop of the unit it names, never of the attempt id. The host answers
  one of four, said apart: STOPPED (`done`); WAS NOT RUNNING (the host's reading found no process in the unit, or holds no
  run of the attempt); COULD NOT LOOK (the lookup or the ssh failed; the unit is not known stopped); NOT DONE (the host's
  stop failed). Red on the base: the host was sent `./pipe stop rm-attempt-<key>`, answered `nothing was running in it`
  with rc 0, and this machine printed `done`, while the run lived (2026-12-09, 9:18 to 9:22 PM PST, Archmagi to
  SteveDesktop). Test: `t_a_stop_by_attempt_id_reaches_the_hosts_unit`.
- **a-kill-by-unit-name-asks-the-hosts-when-nothing-here-held-it.** `./pipe stop <rm-detached unit> --kill` with no
  detached record here and nothing killed here also sends each host with a stop door its own stop of that unit (as for an
  item), so a unit whose launch was cut off here is reached. A unit with a record here, or one that this kill killed, sends
  nothing. Red on the base: the stand-in row read `nothing was running in it` and the hosts were never asked. Test:
  `t_a_kill_by_unit_name_asks_the_hosts_when_nothing_here_held_it`.
- **a-scope-stop-reaches-each-host-run.** `./pipe stop <item or scope>` (and a unit that no run here holds) also sends
  each host with a stop door its own `./pipe stop <target>` (`run_host.scope_stop_argv`, `control.host_stops`), with
  `RM_STOP_HERE=1` so that host sends nothing on. It prints one line per host: what the host's stop reached, `NOT
  DONE` with the host's words, or `COULD NOT LOOK` when delivery is uncertain or no receipt returns. SteveDesktop also sends the stop to
  Archmagi. A retry with the same idempotency key reuses the original scope stop and retries remote delivery while it is still in effect.
  The remote store receives the same key and records the act once.
  Seen 2026-12-01: `pipe stop item:RIMMANDRAKE_HUNT_OLD_RULING_CONTRADICTIONS_IN_CODEX_FOR_HIS_CARD --kill` (ct_000415)
  said "no run live" here while its bundle run lived 19 more minutes on SteveDesktop: a bundle on a host keeps only its
  marker on this machine.
- **host-ends-reach-the-conductor-log.** Each run that ended on the host in the last `RELAY_WINDOW_S` and has no
  `DETACHED RUN ENDED` line in this machine's Conductor log gets one (`relay_ends`), from each `rm-run-alive` beat
  (`run_alive.relay_host_ends`). The text is the host finish's own line (`conductor_text`) or one made from the host
  record. The machine's name stands at the head of the line, before the outcome (`end_line`). A unit with a line gets
  no second one. A host that cannot be read writes nothing and reads COULD NOT LOOK (rc 5). Test: `t_host_ends_reach_the_conductor_log`. Live check:
  `src/RimMandrake/rimflow/acceptance/steve_ends_in_conductor_log_accept.py`.
- **host-end-wakes-the-conductor-here-once.** A new relayed line of a run of the Conductor's seat (BENCH) whose host
  finish found no live window there (its `wake none: no live` or `wake FAILED` step, or a record with no wake step), and
  that ended inside `WAKE_WINDOW_S`, also posts ONE run-end wake on this machine (`relay_wakes`). The wake carries the
  host's whole last message, read on the host by `run_end_wake.report_of` (`host_reports`). The wake is posted
  before the log line is written, so one end makes one wake
  (`design/specs/2026-11-23-wake-carries-result/boundary.md`, one-run-end-makes-one-wake). A report that cannot be read
  still wakes the window once: the wake says COULD NOT LOOK with the host's path and the cause, and holds the short log
  line. A wake that cannot be posted leaves the log line, which wakes the window. A second beat posts none (the log line
  is there).
  A scan run, a run that reports to its launching run, another seat's run, and an end older than `WAKE_WINDOW_S` post
  none; each still gets its log line. A selftest posts to no real window. Four SteveDesktop ends of 2026-11-29 reached
  no window before this. Tests: `t_host_end_wakes_the_conductor_here_once`, `t_one_host_run_end_makes_one_wake`,
  `t_a_host_message_not_fetched_still_wakes_once`.
- **host-room-for-the-lane.** `list_dispatch.py` places an offline lane run on a host first (`host_first`), under the
  host's `max_live`, and while the host's live account has more than `min_left_pct` of the week left. An unread reading is
  no room. Test: `t_host_room_for_the_lane`.
- **host-room-reads-the-hosts-own-account-gate.** The lane gives a host room only while the host's own `./acct can-use`
  (`run_host.host_gate`, the gate that the host's launcher asks) lets a new run start there. A NO (a drain, a stop) is no
  room, and the reading names the host's line. A gate that cannot be read is no room. Measured 2026-11-26 3:38 AM to
  7:11 AM PST: 27 bundle launches on SteveDesktop read `launch_failed`, each refused by the host's own gate ("the account
  steven is draining"), while the lane read 50% left over its 5% line. Test:
  `t_host_room_reads_the_hosts_own_account_gate`.

## LIMITS

- `WAKE_WINDOW_S` 6 h: a trimmed or new Conductor log has every host end of `RELAY_WINDOW_S` relayed again, and each
  wake carries a whole message (240 ends, 607,448 characters in one wake, measured 2026-11-29 on SteveDesktop's real
  records against a log that lacked them). It ends no work: an older end still gets its log line, and the beat runs
  every 5 min, 72 beats inside the window.

Tests: `src/RimMandrake/rimflow/selftest_run_host.py` (one test per promise, by name);
`src/RimMandrake/rimflow/selftest_list_dispatch.py` `t_a_ready_ticket_goes_to_a_host_with_room_first`;
`src/RimMandrake/rimflow/acceptance/list_run_on_steve_accept.py` (12 checks).

## Router launch receipts

- **launchers bind the picked account and stamp the run.** A local worker is refused if its actual login differs from the router's pick. Both sides record the account and attempt key for later attribution.
- **a lost ssh reply is reconciled by attempt.** After a lost reply, read the host's persisted attempt. The same key recovers the started unit. A blind lookup keeps the claim pending.
- **a refused remote launch leaves the item free.** A refusal from the host or its recovered receipt removes the pending
  record and returns the host's reason. A local launch on the same item can proceed. Test:
  `t_a_refused_remote_launch_leaves_the_item_free`.
- **a failed host clone ends launch_failed.** When the host's launcher exits 1 and its records hold no run for the
  attempt (its pool refused the clone before any record), this machine's attempt record reads `launch_failed` at once,
  with the host's line in `why`, and holds the item no longer, inside the launch grace too. A lost ssh reply (exit 255)
  or an unreadable lookup keeps the attempt pending. Measured 7:16 AM PST 2026-12-04: the record stayed `launching` and
  refused the next launch on the item until the Conductor killed it. Test: `t_a_failed_host_clone_ends_launch_failed`.
- **status reconciles an old attempt with no host receipt.** A pending attempt with a readable, empty host lookup
  becomes `launch_failed` after the launch grace period. The record stays terminal if the host later goes down. A
  young attempt or an unreadable lookup still holds the item. Status reports what was read on the host. Test:
  `t_status_reconciles_an_old_attempt_with_no_host_receipt`.
