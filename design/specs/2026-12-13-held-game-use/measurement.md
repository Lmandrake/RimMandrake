# How the four games were used while held, 2026-12-10 17:00 to 2026-12-13 17:00 PST

Item: `RIMMANDRAKE_ADD_STEVE3_AND_MEASURE_HELD_GAME_USE`. The owner, about 4:45 PM PST 2026-12-13: "We should make more
efficient use of the game, not just kludge it by giving everyone their own game."

## Sources, and why the held hours are a lower bound

Nothing recorded who held a game over time: `game_lock.py` and `driver_lock.py` kept only the current holder. From this
item on, each hold and release leaves a line in `<lock>.holds.jsonl` (`driver_lock.HISTORY_SUFFIX`; page
`design/specs/2026-11-21-one-game-lock/boundary.md`, promise each-hold-leaves-a-history-line), so the next reading of
this table can read holds directly.

For these three days the holds were rebuilt from: the ledger's `bridge` take and release events (a hold ends at its
release, its run's end, or the next holder's take); the 174 SteveDesktop test-lane jobs in
`/mnt/d/ClaudeWork/rimmandrake/testq/done/` (start to finish); and in-game runs bound to a game with no ledger take.
Between 1.5 h and 13.7 h of bridge work per game fell outside every rebuilt hold, so the real held hours are higher.

- **Bridge work:** a minute with 2 or more bridge calls, the status poll `rimbridge/get_bridge_status` not counted
  (VictoriaMetrics, `sum by (game,tool)(increase(rm_bridge_calls[1m]))`).
- **Reading:** work minutes in the stretch of calls (up to 45 min) before a verdict row (PASS or FAIL) in
  `design/concepts/*/version/in_game/*/rows.jsonl` or `early_rows.jsonl`, or a lane job whose counts hold PASS or FAIL.
- **Busy, no reading:** bridge work with no such row after it (rows reading UNMEASURED, COULD NOT LOOK or APPARATUS
  FAULT, rehearsals that stopped at a staging fault).
- **Idle while held:** held minutes with no bridge work.

## The table

| Game | Held h | Bridge work in held h | Reading h | Busy, no reading h | Idle while held h | Idle share | Reading share | Work outside any rebuilt hold h |
|---|---|---|---|---|---|---|---|---|
| ArchBig | 24.6 | 15.6 | 6.8 | 8.8 | 9.0 | 37% | 28% | 13.7 |
| ArchSmall | 33.2 | 26.4 | 0.9 | 25.5 | 6.8 | 20% | 3% | 11.2 |
| Steve1 | 42.9 (lane 15.2, runs 27.7) | 22.6 | 6.5 (15.2 counting whole lane-job spans) | 16.1 | 20.4 (lane 9.2, runs 11.1) | 47% | 15% to 35% | 5.4 |
| Steve2 | 40.1 (lane 15.8, runs 24.3) | 18.0 | 12.1 (20.1 counting whole lane-job spans) | 5.9 | 22.2 (lane 8.8, runs 13.3) | 55% | 30% to 50% | 1.5 |

- ArchBig: 2.1 h of Pyrelands run …1796937741 were removed; its run record says game `a`, the ledger shows it took
  ArchSmall. (`scripts/join_out.txt` is the table before this correction.)
- Lane idle is mostly the job's own phases, not a holder waiting: over the lane jobs, deploy 5.0 h, load 2.8 h, attest
  3.4 h, run 17.4 h (job `phase_s`).
- UNMEASURED: what a holder did inside each silent stretch (no record keeps it; inferred below from commit times only);
  exact reading starts (rows carry the time they were written); Player.log times were not used.

## The largest idle-while-held cause: offline repair done inside the hold

Run holds (not lane jobs) were idle 40.4 h across the four games; 21.9 h of it (54%) lies in silent stretches of 10 min
or more, the repair, tip-check and fresh-read cycle of a run that keeps its game while it changes code. The other 18.5 h
are gaps under 10 min (reading results between calls).

- LeaningScrub on Steve1, run …1797186343, held from 10:27 AM to 5:00 PM 2026-12-13 and still running then: 6.5 h held,
  1.9 h bridge work, 0 readings, 4.0 h in silent stretches. First bridge call 64 min after the take. 11:32 AM to 1:25 PM
  (113 min) no call, while the commits were fresh-read repairs (11:41, 11:53, 12:09), a tip-check eject (0243879c97,
  12:29 PM), a restore (1:13 PM) and a repair (1:17 PM).
- The same shape: ArchBig WreckedMachines 2:19 to 9:30 AM 2026-12-13 (7.2 h held, 2.8 h idle); Steve2 GimmeSomeSlack
  5:43 to 9:33 AM 2026-12-12 (3.9 h, 2.4 h); ArchSmall FlowWorks 11:07 AM to 2:21 PM 2026-12-11 (3.2 h, 2.4 h).
- Busy with no reading, the second waste: ArchSmall's 25.5 h, most of it the DirectSun Test Pilot sitting's `run_until`
  loops (held since 5:02 PM 2026-12-12); LeaningScrub's earlier run …1797158619 (Steve1, 2:45 to 10:06 AM 2026-12-13),
  6.6 h of bridge work and 0 readings, re-staging after each staging fault
  (`design/concepts/LeaningScrub/version/in_game/visit_1/SUMMARY.md`).

Why a hold lasts through a repair: `driver_lock.owner_pid()` makes the holder the run's process (`RM_DRIVER_PID`, set to
the service's pid by `detached_helper.run_card_unit`), so a take lasts the run's life; `game_lock.claim` is re-entrant
for the same tree (each rehearsal's re-take only renews the heartbeat); the briefs tell the driver to repair in the
sitting (`maturation.FIX_IN_SITTING_RULE`, the Stage 6 brief), and no rule or brief says to give the game back while it
repairs.

## What would end it

1. The in-game driver's brief: release the game (`rimflow bridge release`) before an offline repair batch and take it
   again for the rerun, with a reservation (`driver_lock.reserve`, `RESERVE_S` 1800 s) so the repairing run gets it back
   first and a waiting run may use it when the reservation lapses.
2. A program check that makes that true: a holder whose game made no bridge calls for N minutes, with no scene staged
   for a judge (`judge_beside.py`), is read as idle-while-held and its hold is ended or alarmed; telemetry already has
   the per-game call rate, and the new hold history gives the holder.
3. For busy-no-reading: the existing rule "the pass comes first ... make the fixes below as one batch"
   (`FIX_IN_SITTING_RULE`) was not followed by the LeaningScrub run; a staging rehearsal that records every staging
   fault in one pass instead of stopping at the first.

Scripts and their outputs: `scripts/` (rebuilt holds `holds.py`, the join `join.py` → `join_out.txt` and
`hold_detail.json`, silent stretches `gaps.py`, VictoriaMetrics query `vmq.py`).

## Memory of the SteveDesktop games, and whether a fourth fits

Readings on SteveDesktop (Windows `Win32_OperatingSystem`, `Get-Process` private bytes), 2026-12-13:

| time (PST) [measured] | Steve1 | Steve2 | Steve3 | WSL VM (vmmem) | Windows free of 128 GB |
|---|---|---|---|---|---|
| 4:50 PM (the Conductor's read) | up | up | none | not read | 35 GB |
| 5:07 PM | 11.3 GB (LeaningScrub run, long session) | 3.4 GB (just started) | none | not read | 37.4 GB |
| 7:58 PM | 20.9 GB (same run, after about 2 h more) | 2.9 GB (just started) | loading | not read | 30.0 GB |
| 8:14 PM | 2.1 GB (restarted at 8:12 PM) | 3.4 GB (35-mod tier list) | 3.8 GB (37-mod tier list, after its first job) | 59.2 GB (cap 62 GB) | 43.6 GB |

A game on a tier list holds about 3 to 4 GB just after a job; a long live session on one game reached 20.9 GB. A
fourth game on a tier list fits: with the WSL VM at its 62 GB cap, three tier-list games at 4 GB and one long
session at 21 GB, about 128 - 62 - 33 = 33 GB stays free [guess ~80%: Windows' own use and a fourth game's long
session are not measured]. Two long sessions of 21 GB at once leave about 16 GB. A full list on any Steve game is not
measured. A fourth game needs one more row in `game_names.GAMES` and `testq.EXTRA_GAMES`, `game_instance.py prepare d`,
a runner clone on `~/rmbig` and a `.on` switch (RUNBOOK); its install is about 3.2 GB on D: and its runner clone about
6.7 GB on `~/rmbig`.
