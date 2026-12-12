# Stage host: a Maturation run that needs no game starts on SteveDesktop while Archmagi is at its load line, boundary page

Version 0.1.0.

Code: `src/RimMandrake/rimflow/stage_host.py` (the rule), with its seams in
`src/RimMandrake/rimflow/maturation_dispatch.py` (`placed_kw`, `booked_host`, `execute`, `launch_stage`, `ledger_open`
`remote`), `src/RimMandrake/rimflow/maturation_autonomy.py` (`_execute_one`, `launch_brief` `host`),
`src/RimMandrake/rimflow/maturation.py` (`launch_mod` `host`, `seal_steward` `place`),
`src/RimMandrake/rimflow/run_host.py` (`put_file`, `plan` `by_program`, `record` `env`) and
`src/RimMandrake/rimflow/detached_helper.py` (`launch_on_host`). Tests: `src/RimMandrake/rimflow/selftest_stage_host.py`
(offline: the real tick on a fake clock, with Archmagi's load, its cores and the host's facts stood in). Item:
`RIMMANDRAKE_PLACE_OFFLINE_MOD_STAGES_ON_STEVEDESKTOP_HE_RELEASED`.

Why: from 2026-11-22 to 2026-11-29, SteveDesktop ran under 3 live runs in 160 of 169 hours, 35 of them while Archmagi's
load was at or over its line of 28 (`design/specs/2026-11-29-dispatcher-grill/one_page.md` section 2.3). The load came
mostly from mod work, and the Maturation tick started every mod run on Archmagi. The owner, 2026-11-29 12:09 AM PST:
"SteveDesktop is released from any restrictions on work items. It resumes the same work as Archmagi as possible for its
hardware and config to support". His work switch was lifted the same night (`host_work_switch.json`).

## The rule

A run of the tick that needs no game starts on a host of `list_dispatch.json` `hosts` when two things hold:

- Archmagi's load is at or over its line (`list_dispatch.machine_load`: the larger of the 1 and 5 minute load averages,
  at or over `machine_load_per_core` times the cores; its value is in the control store,
  `./pipe settings ticket_lane.machine_load_per_core`);
- that host has room (`list_dispatch.host_room`: its live Claude units plus those placed this tick under its
  `max_live`, its account over `min_left_pct`, its own account gate open, its disk able to hold a clone), and its work
  switch does not refuse mod work (`list_dispatch.switch_refuses`).

Otherwise the run starts on Archmagi, as before. Archmagi keeps the run while it is under its line, because some tools
are on Archmagi only (lessons of 2026-11-12: no VFE Factory and no DefDump captures on SteveDesktop).

The runs that may go: a Stage 3 builder, a blind judge, a steward, and a fixer whose items need no game. The runs that
stay: an in-game visit on an Archmagi game, a share of a visit, a deploy, a road-back holder, a fixer whose items need
the game, a Test Pilot sitting, and any run that resumes a session (its transcript is on Archmagi). A visit's driver
given a SteveDesktop game (Steve1, Steve2) starts on SteveDesktop by its game, whatever the load (`placed_kw`;
`design/specs/2026-11-23-tick-names-steve-games/boundary.md` 0.2.0). A holder session does not go with it: the driver starts there
fresh from the packet, as a rotate does (`placed_kw` and `maturation.launch_mod`; test
`selftest_drivers_hold_steve_games.py` a-held-session-never-goes-to-steve).

`maturation_dispatch.json` `stage_hosts` false turns the rule off. `stage_hosts_not_for` maps a mod that a host cannot
work to its reason.

Offline simulation: yes. The selftest runs the real `maturation_dispatch.tick` and `maturation_autonomy._execute_one`
against stood-in readings of the load, the cores and the host's facts, and the real `launch_mod` against
`selftest_maturation`'s blind fixture with a fake detached helper.

## ACCEPTS

- `stage_host.where(cfg, mod, game, session, pilot, live, fx)`: the Maturation config; `fx["stage_host"]` a reading
  `{"lane", "load", "cores", "hosts"}` or a callable that makes one; without it, the live reading (`stage_host.reading`).
  A test process with no stand-in reads no machine.
- `stage_host.place(lane_cfg, mod, load, cores, hosts, placed, not_for)`: `hosts` is `list_dispatch.host_facts`' dict, or
  a callable that makes it (called only when Archmagi is at its line: the reading costs ssh calls).
- `maturation.launch_mod(..., host, put_file)`, `maturation_autonomy.launch_brief(..., host)`.
- `detached_helper.launch_on_host(args, brief, env)`.

## DOES NOT SURVIVE (not handled)

- **a-host-without-a-tool-the-mod-needs.** A mod whose build needs a file or tool that SteveDesktop lacks fails there like
  any run that lacks a tool. Name the mod in `stage_hosts_not_for` with the reason.
- **a-pool-clone-path-in-a-brief.** A brief that names a path that exists on Archmagi only (a scratch file under
  `D:\ClaudeWork`) is read on the host as missing.

## PROMISES (each one is owed a test of the same name)

- **an-offline-stage-goes-to-a-host-when-archmagi-is-at-its-line.** On the real tick, with Archmagi at its line and
  SteveDesktop with room, a due Stage 3 build and a due blind cycle each launch with `host` SteveDesktop.
- **a-stage-that-needs-a-game-stays-on-archmagi.** On the real tick at the same load, a due in-game visit launches with
  its game and no host; a run given a game, a live fixer and a Test Pilot sitting read no host.
- **archmagi-under-its-line-keeps-the-run.** Under its line, the tick launches the Stage 3 build with no host, and the
  host's facts are not read.
- **no-room-or-no-reading-keeps-the-run-here.** No host is chosen when the host is full, when the load, the cores, the
  host's facts or its account cannot be read, when the reading raises, when the rule is off, when the mod is named in
  `stage_hosts_not_for`, when the host's work switch is set, or in a test process with no stand-in; each answer says
  why. A run placed this tick counts in the host's room for the next placement.
- **a-resumed-session-stays-here.** A launch that resumes a session never carries `--host`; a placed launch carries
  `--host <host> --by-program maturation`.
- **a-steward-run-goes-to-a-host-too.** At Archmagi's line, a steward run and an offline fixer launch with the host; a
  Test Pilot fixer does not.
- **a-remote-run-keeps-its-mod-and-stage.** `launch_on_host` writes this machine's record with the launch's `env`, so
  `maturation_now.runs_for_mods` places the remote run live on its mod; the host's own launch carries `--by-program`
  and the env.
- **a-remote-holder-brief-asks-for-lease-renewal.** A pilot run's brief placed on a host carries the lease-renewal line
  even while Archmagi's `rm-run-alive.timer` lives (SteveDesktop had no such timer, measured 2026-11-29 4:13 AM PST); a
  run here keeps the timer's word.
- **a-remote-blind-judge-reads-its-sealed-file-on-the-host.** A blind judge placed on a host gets its sealed Steward's
  decisions written on the host (`run_host.put_file`), and its brief names that path; when the write fails, the judge
  starts on Archmagi with the sealed file here, and the launch text says why.
- **a-router-route-places-the-run-with-its-account.** When the row carries the router's route for its mod version
  (one-decider step 3), the route's machine places the run, whatever Archmagi's load; a game, a resumed session,
  `stage_hosts` false or the mod in `stage_hosts_not_for` still keeps it here. `launch_stage` sets `RM_PICKED_ACCOUNT` to the route's account only when the run starts on the route's
  machine; elsewhere the run binds its own machine's login. (FlowWorks 0.2.0, 2026-12-09: the route named SteveDesktop
  on account steven, the run started on Archmagi, and the launcher refused "live account system is not the picked
  account steven".)

## LIMITS

- `run_host.put_file`'s ssh call: 120 s, a hang guard (class `ssh`); one write takes about 1 s.
