# Stage host: a Maturation run that needs no game starts on SteveDesktop while Archmagi is at its load line, boundary page

Version 0.2.1.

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
stay: an in-game visit on an Archmagi game, a share of a visit, a deploy, a road-back holder, a Test Pilot sitting, and
any run that resumes a session (its transcript is on Archmagi). A fixer whose items need the game stays on Archmagi
while Archmagi can take it (0.2.0 below). A visit's driver
given a SteveDesktop game (Steve1, Steve2) starts on SteveDesktop by its game, whatever the load (`placed_kw`;
`design/specs/2026-11-23-tick-names-steve-games/boundary.md` 0.2.0). A holder session does not go with it: the driver starts there
fresh from the packet, as a rotate does (`placed_kw` and `maturation.launch_mod`; test
`selftest_drivers_hold_steve_games.py` a-held-session-never-goes-to-steve).

`maturation_dispatch.json` `stage_hosts` false turns the rule off. `stage_hosts_not_for` maps a mod that a host cannot
work to its reason.

Offline simulation: yes. The selftest runs the real `maturation_dispatch.tick` and `maturation_autonomy._execute_one`
against stood-in readings of the load, the cores and the host's facts, and the real `launch_mod` against
`selftest_maturation`'s blind fixture with a fake detached helper.

## A live fixer on a SteveDesktop game (0.2.0)

- **Measured 2026-12-13, 6:10 AM PST.** Pyrelands' road-back fixer (items `RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_RUN_TWO`,
  needs `game-up`, and `RIMMANDRAKE_WORD_FIRE_START_MARK_SHOWS_RAW_CAUSE_IDS`; not a Test Pilot sitting, no session)
  read `launch_wait` for 315 minutes: "pinned machine Archmagi is closed: Archmagi: no free Claude slots" (both of
  Archmagi's slots held by drivers that run for hours), while SteveDesktop read 3 free slots, 0.06 load per CPU and
  Steve2 free from 5:50 AM. Two pins held it there: `_execute_one` gave a live fixer no host, and the launcher pinned game
  ArchBig by the item's name (`detached_helper.run_game`: IN_GAME_VISIT), which the router resolves to Archmagi.
- **The rule it lifts.** "A fixer whose items need the game stays on Archmagi" rested on "some tools are on Archmagi
  only, and the games were on Archmagi". Checked on SteveDesktop 2026-12-13: Claude, git, python3, `./publish`, the
  game locks over the WSL door, a Steve game's deploy (`maturation.py game-repair`, how every visit driver there starts)
  and a C# build of a net472 mod (`winbuild.py` on `FireEcologyHook.csproj`: BUILT in 6 s, .NET SDK 8.0.428) all work.
  Not there: the .NET 10 SDK (the companion DLL comes from the lane's staged copy, as for a driver) and, per the lessons
  of 2026-11-12, VFE Factory and DefDump captures (`stage_hosts_not_for` names a mod that needs them).
- **The rule.** A live fixer that is not a Test Pilot sitting starts on a SteveDesktop game (a game of `host_games`, free
  by its lock read on SteveDesktop, its machine not closed or switched) when Archmagi cannot take it: the work router
  refuses it a Claude slot with a wait (`maturation_autonomy.WAIT_REFUSAL`), or no game of Archmagi is free. The router
  is asked once more for the host with the game's letter there; its refusal keeps the fixer on Archmagi. The run gets
  `RM_GAME_INSTANCE=<letter>`, `--host`, a `## Your game` section and the `game-repair` it runs before its first live act.
  The launcher's router reads a game letter beside `--host` as that host's game (`route_hand_launch`).
- **Still not here.** A Test Pilot sitting and any run that resumes a session. A reading that cannot be made keeps the
  fixer on Archmagi, with its cause in the row's `host_why`.
- Offline simulation: yes (`selftest_stage_host.py`; `--mutants` plants eight faults and each must go red).

- **Measured 2026-12-16, 20:34Z (0.2.1).** The tick gave DirectSun's road-back item
  `RIMMANDRAKE_REBUILD_DIRECTSUN_WALK_SAVE_AND_VERIFY_LOOK_READY` (filed needs `game-up`, Stage 6) one fixer run. DirectSun
  has no pilot ledger, so `_execute_one` wrote the offline brief, which bars live tests. Archmagi kept the run, but
  `_execute_one` gave it no host and its item name pins no game, so the work router read it as offline work and started
  it on SteveDesktop (unit `rm-detached-bench-rimmandrake-rebuild-directsun-walk-save-1797453220`). It could only set the
  item down: LEFT OPEN after 311 s. From 0.2.1 a fixer whose items need the game gets the live brief for every mod, and
  a run on a game that Archmagi keeps starts with `--host local`, which pins the router to Archmagi. Item
  `RIMMANDRAKE_FIX_LAUNCHER_SENDS_GAME_UP_ITEM_TO_OFFLINE_BRIEF`.

## PROMISES (0.2.0)

- **a-live-fixer-goes-to-a-free-steve-game-when-archmagi-cannot-take-it.** With the router's wait for Archmagi (no Claude
  slot), or no free Archmagi game, and a free Steve game, the fixer launches with `host` stevedesktop,
  `RM_GAME_INSTANCE` that game's letter, and a brief that names its game and its `game-repair`.
- **a-live-fixer-stays-on-archmagi-while-it-has-a-slot-and-a-game.** With a slot and a free game on Archmagi, or with no
  router reading, the fixer starts there with no game variable, pinned to Archmagi (`host` `local`). Without that pin the
  work router read the run as offline work and started it on SteveDesktop with no game (0.2.1, below).
- **a-live-fixer-waits-when-no-steve-game-or-route-is-open.** With both Steve games held, SteveDesktop's route refused, the
  rule off, the mod in `stage_hosts_not_for`, no Steve game named, or a refusal that is no wait for room (a hold on the
  mod), the fixer is launched pinned to Archmagi (`host` `local`) and the refusal stands.
- **a-live-fixer-of-a-mod-with-no-pilot-ledger-goes-too.** A fixer whose items need the game (`fixer_needs_game`) is
  placed by the live rule whether or not its mod has a pilot ledger: with the router's wait for Archmagi it launches with
  `host` SteveDesktop and the game's letter, and with a slot and a free game on Archmagi it stays. (Pyrelands, no pilot
  ledger, read "Archmagi keeps it: it drives a, a game of Archmagi" and was never offered a SteveDesktop game.) From
  0.2.1 its brief is the live brief too (`fixer_brief` `live`), with a pilot ledger or without
  (`selftest_offline_stage_road_back.py`, "dispatcher fixer on a game-up item of a mod with no pilot ledger").
- **a-waiting-live-fixer-says-why-it-was-not-placed.** A fixer launch that waits prints the placement's reason at the
  end of its line (`; placement: ...`), and the refusal's own text stays in the line.
- **a-test-pilot-sitting-stays-on-archmagi.** A Test Pilot sitting is never placed and asks no router; it starts pinned
  to Archmagi (`host` `local`).
- **a-hand-route-names-the-steve-game-of-its-host.** `route_hand_launch` with `--host stevedesktop` and
  `RM_GAME_INSTANCE=b` pins Steve2 (letter `a`: Steve1); with no host the letter is unchanged.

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
