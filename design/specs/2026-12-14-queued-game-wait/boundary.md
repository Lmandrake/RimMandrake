# BOUNDARY: one queued wait for a held game, and a take of any free game, Design Version 0.2.0

Line: `RIMMANDRAKE_ADD_ONE_QUEUED_WAIT_AND_A_TAKE_ANY_FREE`, written 2026-12-14, from finding 10 of
`design/RimMandrake/waste_scan_2026-12-14.md` (waits for a held game: at least 272 calls in 89 runs, at least 39 hours
of wall time in one week, MEASURED lower bound). `game_lock.py` had no wait or queue verb, so each run wrote its own poll
loop (`take_first_free.sh`, `wait_game.py`, `until` loops) and a game freed for a moment went to whichever poll woke first.

Code: `src/RimMandrake/rimflow/game_wait.py` (all of it), `src/RimMandrake/rimflow/game_lock.py` (`claim`'s `ticket` and its
queue check, the verbs `claim --any` and `wait`, the waiters line of `query`, `far_verb` and the
`--identity-json` of `claim` and `release`), `src/RimMandrake/rimflow/driver_lock.py`
(`QUEUE_SUFFIX`), `src/RimMandrake/rimflow/report_cards.py` (the `wait` command, which no longer offers `--for game`),
`design/specs/2026-12-14-queued-game-wait/scripts/other_machine_share.py` (the measurement of the last section). Tests: `src/RimMandrake/rimflow/selftest_game_wait.py`, each `t_` function one promise by name. The rest
of `game_lock.py` keeps `design/specs/2026-11-21-one-game-lock/boundary.md`.

Offline simulation: yes. Each promise is a state of files (locks, ticket files) and of processes, so the tests run the real
verbs on throwaway locks with real sleeping holders; the other machine is a second throwaway box behind a stub that
replaces ssh (`RM_FAR_SSH`). Only the live reading below shows ssh and the real other machine.

## The two commands

    python3 src/RimMandrake/rimflow/game_lock.py claim --any [--list full|tier] [--machine archmagi|stevedesktop] --for "<what>"
    python3 src/RimMandrake/rimflow/game_lock.py wait   <Game> | --any [same flags] --for "<what>" [--poll S] [--far-poll S]

`claim --any` takes the first free game that can run the caller's list and says which (`ArchSmall: CLAIMED ...`, or
`Steve1 (on stevedesktop): CLAIMED ...`). Order for a tier-list caller: this machine's games, the other machine's, ArchBig
last, so the one game of the full list stays free for callers that need it. `--list full` offers ArchBig only;
`--machine` keeps one machine's games (a bar that names a machine, as ExplosiveKnockback's `sc_barrage_perf` named
Archmagi). Every game refused: exit 75 and one line per game.

`wait` is `claim --any` or `claim <Game>` that queues. It returns exit 0 the moment a wanted game is free and claimed for
the caller (the claim is the caller's, as `claim` makes it: the nearest `claude`/`codex` ancestor or `RM_DRIVER_PID`), and
prints that line. It has no time limit and no flag for one. The caller writes no loop. Progress lines go to stderr
(on start, when the number ahead changes, and every 10 min).

## How the queue works

Each local game's lock has a directory beside it, `<lock>.queue/`. `wait` writes one ticket file (`<ns clock>-<pid>.json`,
holding its identity, seat, purpose and mod) into the directory of each local game it wants, and removes them when it ends
by a claim, a signal or an error. A ticket is live while its wait process lives (`driver_lock.process_alive`); a dead
waiter's ticket is skipped. A queue directory with no ticket and no kept place is removed.

**The kept place** (0.2.0, 2026-12-22, `RIMMANDRAKE_KEEP_A_WAITING_RUN_S_PLACE_IN_THE_GAME`). HanSolo's waiter
(`~/hansolo/harness/wait_lock.sh`) ends after 50 minutes, to guard the one-hour prompt cache, and a queue of 4 to 6 runs at
40 minutes a turn is longer than that: each new arm stood last, and Miasma had no game in 4.3 hours. So a waiter that ends
without a game, however it ends, leaves its place behind as `<ticket>.kept` (the ticket's record; the file's mtime is when
the waiter left). The next wait of the same job inside `PLACE_GRACE_S` (60 min) takes that ticket's id, and with it the place. (It was 10 min
until 2026-12-22 16:40 PST: HanSolo's lock history on both machines held 57 waits armed again after a 124 or 143 end, 13 of
them after more than 10 min, the longest 3047 s; each of those 13 went to the back.) A job that gets a game drops every
place kept for it in this machine's queues: it has had its turn. A ticket of an earlier boot is kept like any other.
A kept place is no ticket: nobody waits for it, and a free game goes to the first live waiter. The job is `RM_GAME_JOB`
(HanSolo's door passes the run's label), else the launched run's unit, else the claude or codex window; a bare shell has none.
`query` prints the kept places after the live waiters.

**One game per job.** A job that queues on two games runs one wait per game. When one of them claims, the lock says the job
(`job`), and the job's other waits on this machine end with exit 75 and leave their queues. A wait armed while the job already
holds a game is a wait for a second game, and goes on.

**Beside the code of before 2026-12-22.** An old waiter reads `.json` files only and deletes a ticket whose process is gone, so
it neither obeys nor deletes a `.kept` file, and it obeys a re-taken place, which is an ordinary ticket with an old id. A
place that an old waiter leaves is not kept (the old code deletes its own ticket): that run loses its place once more. An old
waiter whose killed neighbour left a ticket deletes it before the new code can keep it.

`game_lock.claim` of a fresh take refuses with `QUEUED` (exit 75) while a live ticket stands before the caller's own, or
when the caller has none. So a freed game goes to the longest waiter, never to a caller that polls at the right second.
Not refused: a re-entrant claim, `--force`, `take-back` (a `for_mod` claim: a given-back game's reservation is the
caller's own), and a claim with `--with-owner` (he is at the desk; it still never breaks a live hold). `query` names the waiters of a held game.

A game of the other machine is reached through that machine's own `game_lock.py` over ssh (one call reads and claims all of
its wanted games, every `--far-poll` seconds, 20 s default; measured 0.34 s per call), so its own queue, its closure of
the machine and its own locks decide there. A far claim holds the lock on the caller's identity, which the far machine
cannot inspect: it lives on its heartbeat (45 min, as `rimflow bridge take --host` does). Its holder refreshes it with
`game_lock.py claim <Game> --for "..."` and releases it with `game_lock.py release <Game>`, both run where the holder
runs: `game_lock.far_verb` runs the verb in the far clone, naming the caller's identity (`--identity-json`). The far clone is `~/rm/runner` on SteveDesktop and `~/rm/bench` on Archmagi
(`RM_FAR_CLONE_<MACHINE>` overrides; `STEVE_WSL` / `ARCHMAGI_WSL` the ssh target).

## ACCEPTS (the only inputs this is built for)

- **a-game-name-of-the-list.** A name of `game_names.GAMES` (`ArchBig`, `ArchSmall`, `Steve1` to `Steve4`) in any letter case, or an old key.
- **a-lock-per-local-game.** This machine's games, each with a driver lock (`game_lock.lock_path`).
- **an-ssh-door-to-the-other-machine.** `ssh mandrake@<machine>-wsl` with a clone that has this `game_lock.py` (the
  `--identity-json` flag of `claim`).

## DOES NOT SURVIVE (not promised)

- **a-queue-across-machines.** The queue is per machine. A waiter on SteveDesktop who takes an Archmagi game goes through
  Archmagi's queue as a plain claimer, so it stands behind Archmagi's own waiters; two machines' waiters for one game are not
  ordered by who came first. A HanSolo run that starves on one machine is moved to the other machine's free game instead: `design/specs/2026-12-22-shared-game-queue/boundary.md`.
- **a-door-that-does-not-ask-the-queue.** `rimflow bridge take`, `host_guard.py take` and `driver_lock.acquire` do not read
  the queue; `game_lock.claim` does, and so do `run`, `claim --any` and `wait`, which call it.
- **a-place-in-the-other-machines-queue.** A far game has no ticket here, so its waiter has no place to keep.
- **two-waiters-of-one-job-that-want-one-place.** The first new wait takes it; the second joins at the back.
- **a-waiter-that-cannot-be-inspected.** A waiter run by Windows `python.exe` reads as not live, so its ticket is skipped.
- **a-live-waiter-that-wants-a-game-for-ever.** A live `wait <Game>` for a game that is held for days keeps its ticket, and a
  plain claim of that game is refused `QUEUED` the whole time it stands free for a moment; that waiter takes it within one poll.
- **a-far-game-seen-through-a-dead-ssh.** It reads COULD NOT LOOK, never free; the wait goes on with the local games.

## PROMISES (each one is owed a test of the same name)

- **claim-any-takes-the-first-free-game-and-says-which.** (`t_claim_any_takes_the_first_free_game_and_says_which`)
- **a-full-list-caller-is-offered-only-the-full-list-game.**
- **claim-any-reaches-a-game-of-the-other-machine.**
- **the-holder-of-a-far-game-refreshes-and-releases-it-from-here.** Another caller's release of it is refused.
- **a-far-machine-that-cannot-be-reached-is-could-not-look-never-free.**
- **wait-returns-the-moment-a-game-is-free.** It claims for the caller, leaves no ticket, has no time limit.
- **the-queue-is-first-come-first-served.** A plain claim in the gap is refused `QUEUED`; the first waiter gets the game.
- **a-waiter-whose-ticket-is-removed-writes-it-again-in-its-place.** A ticket removed from outside (a swept queue folder)
  is written again under the same id on the next poll, so the waiter keeps its place, and "ahead of you" counts the live
  tickets older than its own. Measured 2026-12-14/15 on SteveDesktop: a waiter's tickets were gone within an hour, it
  went on printing "0 ahead of you", and two takes of a freed Steve1 passed it (07:38 and 08:12 PST). What removed the
  tickets is not known.
- **wait-json-prints-one-answer-when-it-claims.** `wait --json` prints one JSON answer naming the claimed game, exit 0.
  Measured 2026-12-15 09:11 PST on SteveDesktop: the answer's `tried` held the answer itself, `--json` raised
  "Circular reference detected" after the claim, the caller never learned its game, and the claim's holder died with it.
- **a-dead-waiter-is-skipped.** Its ticket never blocks a claim and is swept.
- **a-waiter-that-is-stopped-leaves-no-ticket.**
- **a-waiter-that-ends-keeps-its-place-for-the-same-job.** Its last line says `NOT YOURS` and until when the place is kept.
- **an-absent-waiter-never-blocks-the-next-in-line.** Back inside its grace, it is first again.
- **a-place-is-dropped-after-its-grace.**
- **a-place-outlives-the-longest-measured-re-arm-gap.** A job that arms again 52 min after its waiter ended (3047 s, the
  longest gap measured, plus a minute) stands in its old place; one 61 min late joins at the back.
- **a-job-that-gets-a-game-keeps-no-old-place.** After its claim, no place is kept for it in this machine's other queues.
- **a-ticket-of-an-earlier-boot-becomes-a-kept-place.** Guardian rebooted at 15:45 PST on 2026-12-22 with every queue live:
  a ticket whose boot is gone is the job's kept place, and its first wait after the boot stands where it stood.
- **a-kept-place-is-only-its-own-jobs.** Of two new waits of the job, one takes it.
- **a-killed-waiter-keeps-its-place-too.**
- **a-kept-place-that-cannot-be-read-is-not-dropped.** A failed read (Guardian's drive answered `Cannot allocate memory` on
  2026-12-22 15:10 PST) leaves the file; only its grace or its job's return ends it.
- **a-waiter-of-the-old-code-works-beside-the-new-code.**
- **a-job-that-gets-one-game-leaves-the-other-queue.**
- **a-waiter-that-can-claim-nothing-gives-the-front-of-the-line-up.** Every wanted game read COULD NOT LOOK or OLD COMPANION
  for `BLIND_END_S` (60 s): it ends with the cause and keeps its place. (LanternDeeps and TheRot sat so at the front of a free
  game for 35 and 100 minutes on 2026-12-22.)
- **a-waiter-that-may-not-take-a-free-game-lets-the-next-one-take-it.** While the companion of a game is old for a waiter, its ticket there
  says `refused`, and it stands before nobody. It keeps its place, waits for its other games, and is first again once the companion is
  repaired. (Steve1 stood free for 15 minutes on 2026-12-30 with six runs in line: the first wanted any game, its other games were
  held, so it neither took Steve1 nor ended.)
- **a-stopped-wait-never-leaves-a-claim.** A claim that lands as the stop comes is released.
- **a-stopped-wait-with-no-reader-never-exits-0.**
- **the-shared-wsl-relay-is-no-ones-process-tree.** WSL's relay, its session leader and the tmux server are ancestors of every
  run; a hold recorded on one belongs to the job that took it, and no new claim is recorded on one. (Steve1, 2026-12-22 13:19:
  four waiters were told the Abyss run's game was theirs, and one restarted it.)
- **wait-takes-a-game-of-the-other-machine-when-this-machines-are-held.**
- **wait-ends-at-once-when-it-can-look-at-nothing.** Exit 2 by name on the first look; nothing to wait for.
- **wait-takes-a-flyers-flight-like-any-work.** A flight purpose waits for a game and claims it (the user lifted the human-only
  live flight test on 2026-12-19).
- **take-back-passes-the-queue.**
- **a-claim-with-the-owners-words-passes-the-queue.** The waiters keep their places; a live hold still refuses it.
- **the-ticket-names-who-waits.** The ticket holds purpose, seat and the wait process's identity; `query` shows it.
- A query of a game nobody waits for imports and reads nothing more than before (`selftest_game_lock.py`, the query-work case).

## What the other machine's free game would have saved

Question: of the 39 hours that runs spent waiting for a held game in the week 2026-12-07 to 2026-12-14, how many would a free
game on the other machine have ended? Answer: **about 30%, about 12 of the 39 hours (ESTIMATE, from 21 hours of hold history).**

Method (`scripts/other_machine_share.py` over the five games' `DRIVER_LOCK.json.holds.jsonl`, which exist only since
2026-12-13 5:44 PM; the common window is 2026-12-13 7:43 PM to 2026-12-14 4:53 PM, 21.2 h, MEASURED):
- A run waits exactly while every game of its own machine is held. Those hours: SteveDesktop's three games 10.8 h of the
  window, Archmagi's two 13.4 h.
- Within them, the share of time that at least one game of the other machine was free: **21%** for a waiter on SteveDesktop
  (2.3 h of 10.8; 2.0 h when only tier-list games count), **36%** for one on Archmagi (4.8 h of 13.4).
- The scan's waits by machine (calls of 30 s or more that name a held game, `long_S.json` 17.5 h on SteveDesktop, `long_A.json`
  26.9 h on Archmagi) weight the two: (17.5 x 21% + 26.9 x 36%) / 44.4 = 30%. Applied to the scan's 39 hours that is about 12 h.

What this leaves out: the hold history is a lower bound and covers a day, not the week; a run that needs a named game (a bar
that names Archmagi, a full-list check) cannot use the other machine's free game, so 30% is an upper bound for those runs;
the scan's own count of 39 h is a lower bound. The other 70% (about 27 h) is the cost of every game being held: the queue
does not shorten it, but it ends the runs that lost a freed game to a faster poller and the run-by-run hand-written loops.
The live reading `game_lock.py query all` on 2026-12-14 at about 4:50 PM showed Steve1, Steve2 and Steve3 held by the user's sitting
staging, so the Archmagi games were the only other choice then.

## Live reading

`claim --any` and `wait` were run against the real games on 2026-12-14; the result is on the line's close.
