# A free game takes a share of an open visit's undecided checks

Code: `src/RimMandrake/rimflow/maturation_dispatch.py` (`add_share_facts`, `decide_share`, `share_launch`), and
`src/RimMandrake/rimflow/maturation.py` (`share_lines`, the `share` argument of `launch_mod`, the driver's skip rule).

Item `RIMMANDRAKE_SPREAD_VISIT_CHECKS_THREE_GAMES_IDLE_ONE_DRIVES_FORTY`. Tests: `src/RimMandrake/rimflow/selftest_visit_share.py`.

## The failure

Measured 2026-11-28, 5:46 to 8:11 PM PST: FlowWorks in-game visit 14 ran its checks one after another on ArchBig. ArchSmall
was FREE (`game_lock.py query all`). The Dispatch tick read decision `live` ("rm-detached-...-1795922373 is live on it
(in-game visit 14)"), so it launched nothing more. One visit had one driver. The test lane (Steve1, Steve2) had no
check of the visit that a program can run and read: `testq.py visit-feed --dry` read `quiet`. The ArchBig driver also
ran again the 20 checks that Steve1 had already PASSED in that visit, because `to_run` subtracts rows of earlier visits
only.

## ACCEPTS (the only inputs this is built for)

- The tick's facts of a mod at in-game acceptance (`maturation_dispatch.add_ingame`, `add_share_facts`):
  `visit_decided` (checks with a PASS or FAIL row of the open visit that is not spoiled), `lane_scripts` (checks that the
  test lane takes by their own script), `share_live` (live share runs), `to_run`, `full_list`, `owed`.
- The settings: `ingame_share` (true turns shares on), `ingame_enabled`, `ingame_cap_tokens`, `max_live`,
  `game_instances`.

## PROMISES (each one is owed a test of the same name)

- **a-free-game-takes-undecided-checks.** while the visit's own driver is live and its record is open (owed `exit not
  met` or `no exit block`), a free game (pick_game) gets one share run. The share holds the last half of the visit's
  undecided checks that the game can run.
- **no-free-game-no-share.** with no free game, the row stays `live` and its why says why no share.
- **decided-checks-never-shared.** a share never holds a check with a PASS or FAIL row of this visit, a check that the
  test lane takes by its own script, or a full-list check on a game other than ArchBig. With fewer than two such
  checks, the driver keeps them (a share would run the same check twice).
- **range-visits-share-only-on-the-range-game.** a check whose command visits the mod's saved range
  (`range_live.py visit`) goes to a share only on the game named by the range's COMPLETE rehearsal
  (`version/range_rehearsal.json`): the visit reads that game's original save bytes and refuses on any other game before
  a live call. Measured 2026-12-13: LeaningScrub visit 1's range was INCOMPLETE on Steve1; a share was deployed and
  launched on ArchBig for two such checks and wrote two COULD NOT LOOK rows.
- **one-share-per-game-per-visit.** an automatic share runs at most once per game per visit, so a share that dies does
  not relaunch on every tick. A voided share leaves the book (`run_void`), so a system failure spends nothing.
- **off-switch-and-writers.** no share when `ingame_share` is not true, when a run that is not an in-game driver is live
  on the mod, when only shares are live (the driver ended: the steward reads the visit), when the visit has no record
  yet, or when its rows could not be read (said in the why).
- **the-share-launches-with-its-checks.** the share is filed as `RIMMANDRAKE_DRIVE_<MOD>_IN_GAME_VISIT_<N>_SHARE`
  (`..._SHARE_<K>` when that name is in the ledger, as for a share launched again after a void), launched on its game
  with its checks, and booked in `ingame_share`. The visit's own book (`ingame_auto`) is not touched.
- **the-share-deploys-its-game-first.** With `_deploy_unit` (the live tick), the share's game copy is deployed first,
  in its own unit, booked kind `share` with key `<visit id>@<game>`; the unit runs a deploy that `maturation.py
  game-repair` accepts (kind `visit`: the mod's copy and the companion).
- **launch-mod-runs-the-share-beside-its-driver.** `maturation.launch_mod(share=)` launches on an open visit only; the
  driver beside it is no twin; a twin with the share's own item refuses; the brief opens with the share block.
- **the-share-brief-bounds-the-run.** the share brief names its checks and its game, and forbids `SUMMARY.md`, the exit
  block and every other visit file except the rows.
- **the-driver-skips-what-another-game-decided.** the visit brief tells the driver to skip a check that already has a
  PASS or FAIL row of this visit from another game or run, and to read `rows.jsonl` again before the exit block.
- **a-share-is-no-hand-run.** a live share is an in-game driver (it holds its game). It is not a hand run of the visit.
  Its item name passes the RUNNER in-game spawn guard.

## DOES NOT SURVIVE (not promised)

- A driver launched before this change does not read the skip rule. That driver and a share can run the same check;
  the later row decides (`live_kinds.later`). This costs one run of that check, never a wrong verdict.
- The driver writes its exit block from the rows it read then. A share row recorded after that block is not in the
  block. The steward reads the visit; the next visit carries the share's rows (`carried_rows`), so the check does not
  run again.

## Offline simulation: yes

The selftest runs the real `decide_ingame`, `execute` and `launch_mod` against stand-in facts, a stand-in bridge, a
stand-in launcher and a temp dispatch state. A live share run is the live showing.

## LIMITS

- `SHARE_MIN_CHECKS = 2`: danger: a share of one check runs the check that the driver also runs; ends no work (the
  driver keeps the check).
- One automatic share per game per visit: danger: a share that dies relaunches on every tick (the filler brake's
  evidence: 20 h of lane lost 2026-10-25); ends no work (the driver keeps the checks; a hand launch is still open).
