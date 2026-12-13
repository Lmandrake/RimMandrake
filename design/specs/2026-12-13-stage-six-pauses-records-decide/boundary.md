# BOUNDARY: a Stage 6 pause that the records decide does not wait for the Conductor, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/maturation_dispatch.py` (the `hand_run_seen` branch of `decide_ingame`, the
`ingame_runs` and `hand_reads` facts of `add_ingame`, `hand_place`), `src/RimMandrake/rimflow/maturation.py`
(`ledger_hand_runs`, the `launch` command's game), `src/RimMandrake/rimflow/ledger_index.py` (the `bridge` and
`verify` fields), `src/RimMandrake/rimflow/report_cards.py` (`pipe_off`) and `src/RimMandrake/rimflow/control.py`
(`_switches_of_copy`, the owner row's `design_allowed`).
Line: `RIMMANDRAKE_LET_TICK_RESOLVE_STAGE_SIX_PAUSES_RECORDS_DECIDE`. Tests: each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_stage_six_pauses.py`.

## Why

The Conductor asked at 10:50 AM PST 2026-12-13: "Why is the pipeline requiring conductor delays be small to launch
something?" Two pause states of the tick ended only when the Conductor read them, so the Conductor's answer time was in
the cycle time of each mod. Three cases from that day:

- **Pyrelands visit 2, `hand_run_seen`, 40 min and more.** Runs `...1797134987` and `...1797181473` worked under
  `RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_RUN_TWO` and wrote no `visit_2/SUMMARY.md`. The ledger held every fact
  that the Conductor read: `...1797134987` took ArchBig's bridge at 04:20Z and released it at 06:21Z; `...1797181473`
  took no bridge; the item has a `verify` pass at 17:59:42Z and a `close` at 17:59:50Z (sha `9fe5b1797b3e`), whose
  `noRemainder` says that the next live pass owes the UNRUN rows.
- **LeaningScrub visit 1, `visit_unfinished`.** Its driver `...1797158619` on SteveDesktop was ended by the write-now
  stop `ct_000084` (SteveDesktop's store) under the account end `ct_000990` (Archmagi's store). Its continuation was
  planned (`continue_plan.act` `continue`, the stop carried) and parked "on switch" by a hold that did not exist:
  `report_cards.pipe_off` read SteveDesktop's own store, whose 2026-12-02 mirror of his hold (`ct_000031`) was never
  lifted there, while Archmagi lifted the hold on 2026-12-09 (`ct_000887`). Every other gate on SteveDesktop reads
  Archmagi's copy since 2026-12-05 (`control.blocking`, `on_copy`); `pipe_off` was the one reader left on the local
  store.
- **The hand launch.** `maturation.py launch Pyrelands ...` read only ArchBig and refused "not takeable", while the
  tick's placement (`pick_game` over `game_instances` and `host_games`) knows ArchBig, ArchSmall, Steve1 and Steve2.

Offline simulation: no. Each promise is a pure decision on records (ledger events, a store copy, a lock reading), and
the tests give those records as fixtures built from the events of 2026-12-13.

## Promises

- **a-settled-hand-run-launches-the-owed-pass.** At in-game acceptance with nothing live, a hand run of the visit (an
  in-game run started since the visit opened, not the tick's own, not killed) is *settled* when the ledger shows both:
  its item's newest end is a `close` at or after the run's start, with a `verify` of result `pass` at or after the run's
  start; and every `bridge` `taken` event of the run (its `role_unit`) has a later `released` event of the same run. A
  visit whose hand runs are all settled does not pause at `hand_run_seen`: the tick goes on to the visit's other gates
  (the certificate, `ingame_enabled`, the cap, the account, a free game) and launches the owed driver when they pass. The
  row names the settled runs (`hand_settled`).
- **a-hand-run-that-kept-a-game-pauses.** A hand run with a `bridge` `taken` event and no later `released` event of the
  same run keeps the `hand_run_seen` pause and its Needs Conductor line. Danger: a game left open or held by a run that
  left no record; a new driver on it would start from an unknown game state. The line names the run and says that it
  took a bridge and left no release.
- **a-hand-run-whose-item-is-open-pauses.** A hand run whose item has no `close` since the run began, or no `verify`
  pass since the run began, or whose newest end is a `drop`, `supersede` or a reopen, keeps the pause. Danger: the
  run's work is not concluded, so the visit's state is not known to any record. The line names the run and its item.
- **an-unread-ledger-pauses.** When the ledger cannot be read (the folder is missing, a shard cannot be decoded), no
  hand run is settled: the pause stands as before. Could not look is never "settled".
- **one-driver-stays.** A settled hand run is an ended run: the live check comes first, so a live hand run still reads
  `live` and nothing launches beside it but a share (the share page). The visit's one automatic run per visit is
  unchanged.
- **the-ledger-reader-reads-bridge-and-verify.** `maturation.ledger_hand_runs(root, {unit: {item, at}})` gives
  `{unit: {"settled": bool, "why": str}}`, or None when the ledger cannot be read. Inside a tick scope it reads the one
  ledger index, which keeps a `bridge` event's `state` and `role_unit` and a `verify` event's `result`; outside one it
  scans the shards. The two give the same answer.
- **pipe-off-reads-the-copy-on-steve.** On a machine whose switches are Archmagi's copy (`control.on_copy`),
  `report_cards.pipe_off` reads the same rows as every other gate (`control.blocking`): the copy's switches, and the
  local store's own non-owner `item:` and `unit:` rows. A hold or an off kept only in the local store blocks nothing; a
  hold in the copy blocks, with his `design_allowed` words when the copy has them; a copy that cannot be read is
  could-not-look, never "no switch". On Archmagi the answer is the store's, as before.
- **a-hand-launch-places-like-the-tick.** `maturation.py launch <Mod>` at in-game acceptance with no `--game` places the
  driver with `maturation_dispatch.hand_place`: the games of `game_instances` and then `host_games`, each read with the
  tick's `pick_game` (his game holds, the host work switch and the machine close as `only`, his full-list-only visits on
  game a only, then each game's own bridge reading). The first free game is the run's; when no game is free the
  launch refuses with the wait mark and names every game's reason. `--game <name>` names one game and reads only that
  one.

## What still waits for the Conductor

- **`visit_unfinished` with a host continuation.** The tick on Archmagi reads a remote run's record as relayed by its
  host (`host_end`), which does not carry the host's `continue_plan` or `continued_by`. The tick therefore cannot tell
  "the host carries the stopped driver on" from "nobody carries it on", and a driver launched by the tick beside a
  continuation started by the host would be two drivers on one visit. The pause stays. Choice for the Conductor (not
  decided by the records): relay the continuation state of the visit's last driver to the tick (one read of the host
  record per tick while the pause lasts), or let the tick's own launch be the continuation (`left_open_continue` run
  for that unit through `run_host`, whose `continued_by` fence stops a second start).
