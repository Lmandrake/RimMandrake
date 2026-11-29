# BOUNDARY: a spent ceiling with a free game is raised to the Conductor, Design Version 0.1.0

Item: `RIMMANDRAKE_RAISE_SPENT_STAGE_CEILING_FREE_GAME_SAT_IDLE`. Written 2026-11-29.

Code: `src/RimMandrake/rimflow/maturation_dispatch.py`: `ceiling_free_game` (called from `decide_ingame` after
`reserve_refused` refuses the visit's driver, and from `decide_share` when the stage ceiling refuses a share), and
`raise_ceilings` (called once per applied tick, after the decisions). Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_ceiling_raise.py`.

## The failure

On 2026-11-28 the FlowWorks Stage 6 ceiling (about 250M weighted tokens, its release spent) held the visit's share run
for hours while ArchSmall sat free. `./pipe why FlowWorks` said so ("share: the stage ceiling: ..."), but nothing told
the Conductor. The Conductor found it and released the ceiling by hand at about midnight PST.

## Words

- **spent ceiling**: `reserve_refused` refuses a run at in-game acceptance (`ceiling_gate`: the stage's spend plus
  the run's cap passes the ceiling, and no unspent release fits).
- **a check is owed**: for the visit's driver, the visit is owed (`owed` is `run`); for a share, the share has its
  undecided checks (`share_checks`).
- **a free game**: `pick_game` names a game (no live driver on it, no hold, its own bridge reading takeable).
- **the ceiling's key**: the mod, the stage, the ceiling in weighted tokens, and the count of release records for that
  mod and stage. A release, or a new ceiling value, makes a new key.

## ACCEPTS (the only inputs this is built for)

- The rows of one tick (`decide`), with `ceiling_raise` set by `ceiling_free_game`.
- The tick's state (`state.json`), which keeps `ceiling_raised` {key: {at, game}}.
- The releases as `read_releases` gives them ((records, malformed count)).

## PROMISES (each one is owed a test of the same name)

- **a-spent-ceiling-with-a-free-game-raises-once.** At in-game acceptance, when the ceiling refuses the visit's driver
  or a share, a check is owed and a game is free, the applied tick writes ONE line to the Conductor log. The line's head
  ends `(RAISE FIRST)`. The line names the mod, the free game, the owed checks and the release command
  (`maturation_dispatch.py release <Mod> --stage in_game --read-tokens .. --tokens ..`). A later tick on the same key
  (a fake clock one minute on) writes no second line.
- **no-free-game-no-raise.** With no free game, no line is written and the row carries no `ceiling_raise`.
- **a-release-opens-a-new-key.** After a release record for that mod and stage, the next spent ceiling with a free
  game writes one new line.
- **a-dry-tick-writes-nothing.** A dry tick (no `--apply`, the forecast) writes no line and keeps no key.
- **the-share-path-raises-too.** When the ceiling refuses a share beside a live driver, and the share's game is free,
  the row carries `ceiling_raise` with that game and the share's checks.

## DOES NOT SURVIVE (not promised)

- **a-line-the-conductor-does-not-read.** The line is written once per key. If nobody reads it, the tick does not write
  it again; `./pipe why <Mod>` still says the ceiling on every tick.
- **the-blind-challenge-and-the-offline-build.** Those stages need no game. Their ceiling pauses stay as before (a
  Needs Conductor line naming the release command).

## Offline simulation: yes

The real `decide_ingame` and `raise_ceilings` run against stand-in facts, a stand-in bridge, a temp conductor log and a
fake clock; the wiring case runs the real `tick` on the in-game fixture of `selftest_maturation.copy_ingame`.

## LIMITS

None. The rule adds no time limit and no count limit.
