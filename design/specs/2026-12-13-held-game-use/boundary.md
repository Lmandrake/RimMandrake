# BOUNDARY: a run gives its game back while it repairs, and a reading names the hold that does no game work, Design Version 0.1.0

Line: `RIMMANDRAKE_A_RUN_GIVES_ITS_GAME_BACK_WHILE_IT_REPAIRS`, written 2026-12-13. The owner, about 4:45 PM PST
2026-12-13: *"We should make more efficient use of the game, not just kludge it by giving everyone their own game."*
The measurement this page acts on is `measurement.md` beside it: over three days run holds were idle 40.4 h, and
21.9 h of that lay in silent stretches of 10 min or more while a run kept its game through an offline repair, a tip
check or a fresh read. This page builds points 1 and 2 of its section "What would end it".

Code: `src/RimMandrake/rimflow/game_lock.py` (`give_back`, `take_back`, the verbs `give-back` and `take-back`, and the
line of `query all` that names the other machine's games), `src/RimMandrake/rimflow/driver_lock.py` (`look_mark`,
`look_reading`, `LOOK_SUFFIX`), `src/RimMandrake/rimflow/held_idle.py` (all of it), the `held games` reader of
`src/RimMandrake/rimflow/now.py`, the `held` source and its line in `src/RimMandrake/rimflow/idle_assets_check.py`, the
look marker around `judge_beside.live_look`, and the give-back text of `maturation.FIX_IN_SITTING_RULE` and
`src/RimMandrake/rimflow/roles/builder.md` §The live pass. Tests: `src/RimMandrake/rimflow/selftest_held_game_use.py`
(each `t_` function is one promise, by name). The rest of `game_lock.py` keeps its page,
`design/specs/2026-11-21-one-game-lock/boundary.md`.

Offline simulation: yes. Each promise is a state change of files (the lock, its reservation, its look marker, the
bridge call journal) and of text, so the tests run the real commands on throwaway locks and journals with real
sleeping processes as holders. Only the live reading of `./now` on SteveDesktop shows it on real holds.

## The two commands

    python3 src/RimMandrake/rimflow/game_lock.py give-back <Game> --mod <Mod> --why "<the offline batch>"
    python3 src/RimMandrake/rimflow/game_lock.py take-back <Game> --mod <Mod> --for "<the rerun>"

`give-back` keeps the game for the run's mod (`driver_lock.reserve`, `RESERVE_S`), then releases this run's hold.
While the reservation stands, a take by a run of another mod is refused (`driver_lock.reserved_against`), the
dispatcher's deploy does not pick the game (`maturation_dispatch.game_reservations`) and `report_cards.py wait --for
game` does not read it free. `take-back` is a claim for that mod: it passes the reservation and ends it. When the
reservation lapses (`until`), or the tick frees it because the mod no longer advances, any run may take the game; the
repairing run then takes another free game, or records its checks UNRUN.

## The held reading

    python3 src/RimMandrake/rimflow/held_idle.py read [--json]

For each game of this machine that a run holds, the reading measures the silence: the minutes since the newest bridge
call to that game (the status poll `rimbridge/get_bridge_status` not counted), or since the take when no call came after
it. It decides with `two_readings.decide` between two readings from `measurement.md` (`hold_detail.json`):

- **When a hold works:** 10 min. The twelve holds whose bridge work was 70% or more of their held time had a longest
  silence of 2 to 27 min, median 9.5 (DirectSun and UtilityCreatures on ArchSmall, LeaningScrub on Steve1 2:45 AM,
  Pyrelands on ArchBig 7:21 PM 2026-12-10, and others); the page's own split calls a gap under 10 min "reading results
  between calls".
- **When a hold idles:** 36 min. The four repair holds the page names had a longest silence of 36 min (FlowWorks,
  ArchSmall), 40 min (WreckedMachines, ArchBig), 61 min (GimmeSomeSlack, Steve2) and 113 min (LeaningScrub, Steve1).

With the third of `two_readings.CLEAR_SIDE`, a silence of 18.7 min or less reads WORKING, one of 27.3 min or more
reads IDLE, and one between reads UNDECIDED (the look that decides it: the hold's run record and its last commits). So N,
the silence at which a hold reads idle, is 27.3 min. Of the twelve working holds none reads IDLE (the two worst, 22 and
27 min, read UNDECIDED); all four repair holds read IDLE.

The first version reads and reports only. It ends no hold, alarms nothing and posts no finding.

## ACCEPTS (the only inputs this is built for)

- **a-run-that-holds-its-game.** A detached run or window whose process tree holds the game's driver lock
  (`game_lock.in_my_tree`), with its mod from `--mod` or `RM_CONTROL_MOD`.
- **the-bridge-call-journal.** `<data root>/scratch/bridge_calls.jsonl` and its one rotated copy `.1`, one JSON row per
  call start (`ev: start`, `endpoint` `127.0.0.1:<port>`, `tool`, `sent_after` epoch or `t` ISO), as
  `rimbridge_client.py` writes it on this machine. A game's port is `game_instance.BASE_PORT` plus its letter's place.
- **this-machines-locks.** `game_lock.query_all()`: the games of this machine and their holders.
- **a-look-marker.** `<lock>.look`, written by `driver_lock.look_mark` for the life of a live judge look.

## DOES NOT SURVIVE (not promised)

- **the-other-machines-games.** The reading reads this machine's games only; the other machine's `./now` and
  idle-assets record read its own.
- **a-load-longer-than-the-idle-line.** A game load inside a run hold makes no counted call. A load under 18.7 min reads
  WORKING or UNDECIDED; a longer one (a full mod list) reads IDLE although the run waits on the game.
- **a-repair-without-give-back.** The reading names the hold; nothing makes the run give the game back.
- **a-run-that-gives-back-a-game-staged-for-a-judge-before-the-look-starts.** The marker exists only while
  `judge_beside.py look` runs; the brief, not the program, keeps a staged scene for its judge before that.
- **a-call-written-more-than-a-minute-out-of-order.** The scan stops `DISORDER_S` (60 s) past the oldest time it needs;
  a call appended later than that after newer calls is missed, and its hold reads more silent than it is.
- **a-reservation-that-lapses-mid-repair.** A batch longer than `RESERVE_S` can lose the game to a waiting run; that is
  the intent. `take-back` then refuses as a held game does.

## PROMISES (each one is owed a test of the same name)

- **give-back-releases-and-keeps-the-game-for-its-mod.** `give-back <g> --mod M --why W` by the run that holds g exits 0,
  removes the lock, writes the reservation for M (purpose `give-back: W`, until `RESERVE_S` from now) before the release,
  and the history gets the release line. `query <g>` reads FREE, kept for M.
- **the-same-run-takes-it-back-first-and-another-mod-waits.** While the reservation stands, a claim by a run of another
  mod exits 75 and names the mod it is kept for; `take-back <g> --mod M --for F` exits 0, holds the lock and ends the
  reservation.
- **a-waiting-run-takes-the-game-when-the-reservation-lapses.** Once the reservation's `until` has passed, a claim by a
  run of another mod exits 0; a later `take-back` by the first run exits 75 and names `game_lock.py query all` for a free
  game.
- **a-staged-judge-look-is-not-given-back.** While a live process holds the game's look marker, `give-back` exits 75,
  names the look, and leaves the lock and the reservation as they were. A marker whose process is gone does not refuse.
- **give-back-touches-only-this-runs-hold.** `give-back` of a game another live process holds exits 75 and changes
  nothing; of a free game it exits 0 and reserves nothing; with no mod (no `--mod`, no `RM_CONTROL_MOD`) it exits 2 and
  changes nothing.
- **a-live-look-marks-its-game.** `judge_beside.live_look` holds the look marker of its game from before its first
  bridge call to its end, error included, and removes it after.
- **the-held-reading-tells-working-idle-and-undecided-holds.** A run hold silent 2 min reads WORKING, 23 min UNDECIDED,
  40 min IDLE; a hold taken 40 min ago with no call since reads IDLE; status polls do not count as calls; another game's
  port does not count for this game; a call before a rotation (`.1`) is found; of calls appended out of order the
  newest time counts; the backward scan stops at a row older than the oldest take, or than every game's found call, by
  more than `DISORDER_S`.
- **job-phases-judge-looks-and-his-holds-are-never-idle.** A test-lane job's hold (seat RUNNER or purpose `testq ...`)
  and a deploy's hold (purpose `deploy ...`) read as a job phase, a hold with a live look marker reads JUDGE LOOK, and
  his OWNER hold reads as his: none reads IDLE however long it is silent.
- **the-held-reading-could-not-look-is-its-own-answer.** With no journal readable, each held game reads COULD NOT LOOK
  with the cause and the command exits 2; a game whose lock cannot be read reads COULD NOT LOOK. Neither reads WORKING or
  IDLE. With no game held the reading is empty and exits 0.
- **the-held-reading-ends-no-hold.** After a reading, every lock and reservation is byte for byte as before.
- **now-and-the-idle-assets-record-carry-the-held-reading.** `./now` has the reader `held games`; the idle-assets
  `read` and `tick` print one `held games:` line before the verdict line and keep it in the record's `lines`; a reading
  without the `held` source prints no such line.
- **the-briefs-carry-give-back-and-take-back.** `maturation.FIX_IN_SITTING_RULE`, the rendered in-game driver's brief
  and `roles/builder.md` name both commands and that a scene staged for a judge is not given back.
- **query-all-names-the-other-machines-games.** `query all` on SteveDesktop names ArchBig and ArchSmall as the games not
  read from here; on Archmagi it names Steve1, Steve2 and Steve3.

## LIMITS

- `RESERVE_S` 1800 s (driver_lock.py): how long a given-back game is kept for its run. Danger: a run that never takes it
  back keeps a game from every other mod. Evidence: `driver_lock.py` above the constant. It ends no work.
- `held_idle.WORKS_MIN` 10 and `IDLE_MIN` 36: the two readings above, not limits; nothing ends on them.
- `held_idle.CHUNK` 1 MiB: the backward read of the journal; it ends no work.
- `held_idle.DISORDER_S` 60 s: how far out of time order the scan allows a row. Danger: a scan of both whole journals
  cost 6.2 s per reading (0.19 s with the stop, SteveDesktop 2026-12-13). Evidence: the worst disorder measured was 0.1 s
  over 102,762 call rows on SteveDesktop and Archmagi. It ends no work.

Later lists beside this page: `polish.md` (none yet).
