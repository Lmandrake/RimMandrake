# BOUNDARY: the publish watchdog, an observer outside every run, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/publish_watchdog.py` (`Ticker.tick`, `read_gate`, `work_on_main`, `Ticker.relay_host`),
`src/RimMandrake/Utils/landed_content.py` (`on_main`), and the units `src/RimMandrake/Utils/systemd/rm-publish-watchdog.service`
and `.timer`. Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_publish_watchdog.py`.

Item `RIMMANDRAKE_END_PUBLISH_WAIT_WHEN_WORK_ALREADY_ON_MAIN`; plan `design/specs/2026-12-03-publish-gate-cost/03-merged.md`
part 1, A5. The owner, 2026-12-03: "this must never happen again. It's not even CPU bound". Measured that evening on
SteveDesktop: publishes held the only check slot for over 60 minutes, and waited up to 105 minutes, with their work
already on origin/main; after the count went from 1 to 2 at 8:25 PM PST three waiters kept 1 slot while slot 1 stood
free. Nobody outside an agent run read the line: the Conductor read both machines by hand each half hour.

Offline simulation: yes. The tests stand a gate folder, real flock holders, real git clones and a bare origin in a temp
folder, and drive `Ticker` with a fixed clock, a recording killer and a fake ssh. The real code runs; nothing is copied.

## ACCEPTS

- **one-machine-its-own-gates.** Each machine runs its own timer and acts only on the gates under its own `RM_ROOT`
  (`/home/mandrake/rm`: `.treecheck-slots`, `.check-slots`, as `publish.py` lays them out).
- **a-main-repo-that-fetches.** The on-main looks read `origin/main` of one clone of the repo (the unit: the machine's
  `/home/mandrake/rm/dispatch`), fetched once per tick, and the publish's own clone (the git top of `/proc/<pid>/cwd`).
  The merge base of the publish's HEAD is read against that freshly fetched main, not the publish clone's own
  `origin/main`, which may be older (fresh read of `b50587ee5656`, repaired in `26d3893877f`).
- **one-conductor-log.** Lines go to the Conductor log of the machine that has one (Archmagi,
  `detached_helper.conductor_log_path`). A machine with no Conductor log (SteveDesktop) keeps its lines in
  `RM_ROOT/.publish-watchdog/outcomes.jsonl`, and Archmagi's tick relays them by ssh (`RELAY_HOSTS`, run_host's door).

## DOES NOT SURVIVE

- **a-publish-whose-cwd-is-not-its-clone.** The work of a publish is read from its working folder. A process whose
  folder cannot be read, or is not in a git clone, is not judged (no act).
- **a-lock-held-by-an-unknown-process.** A slot whose lock is held while its recorded holder is dead is said, never
  ended: the watchdog cannot tell which process holds the inherited lock.
- **a-waiter-stuck-for-another-cause.** A waiter beside a free slot is said with its cause when its ticket shows one (a
  count under the free slot); nothing is ended for it.
- **the-other-machine-down-a-long-time.** Archmagi reads the last `TAIL` lines of SteveDesktop's outcomes; lines past
  them, written while ssh failed for days, are not relayed.
- **a-pid-reused-inside-a-tick.** An act checks the process's start time and its command (it names `publish`) at both
  looks; a pid reused between the check and the signal inside one tick is not guarded.

## PROMISES (each one is owed a test of the same name)

- **a-dead-holders-record-is-cleared-and-said.** A holder of this code ends its slot record with `[drops]`
  (`treecheck_slots.DROPS_MARK`), and `Gate.drop` empties the record of a slot it drops. So a marked record on a free
  slot names a holder that died without dropping it: the record is cleared under the slot's own lock, and one line says
  so. A record with no mark was left by an ordinary drop of a holder of the code before: it is cleared too, counted in
  `reading.json` `records_cleared`, and no line is said (it is no death). A cleared record is not said again. Found by
  the first real tick (Archmagi, 2026-12-03 11:46 PM PST): four unmarked `.check-slots` records were said as deaths; the
  four lines were corrected in the Conductor log.
- **a-held-slot-whose-holder-is-dead-is-said.** A slot whose lock is held while the pid that its record names is dead is
  said in one line (an inherited lock); nothing is killed.
- **a-dead-waiters-ticket-is-removed-and-said.** A ticket in a line with no lock on it is removed, and one line says so.
- **a-waiter-stuck-beside-a-free-slot-is-said-once.** A waiter of the wide line that has waited over `STUCK_S` while a
  slot under the machine's count (`treecheck_slots.slots_n`, the machine's settings file) stood free at two looks at
  least `CONFIRM_S` apart is said in one line, with its cause when its ticket shows one (its count is under the free
  slot: it began under an older count). It is said once.
- **a-publish-whose-work-is-on-main-is-ended-after-two-looks.** A waiter or a holder of the wide line whose clone's work
  is already on origin/main (`landed_content.on_main`: the content of the paths that its own commits change, not `git
  cherry`; a commit that landed beside an unrelated change counts) at two looks at least `CONFIRM_S` apart gets SIGTERM:
  its own handler kills its checks and every `finally` runs, so its slot or its ticket frees. One line names the pid, its
  role, its clone, the commit on main and the act. A waiter whose change origin does not hold is left alone.
- **a-gate-that-cannot-be-read-reads-unknown.** A gate folder that cannot be read reads `unknown` in `reading.json`, never
  free; one line says so when it turns unknown, and one when it can be read again. An origin/main that cannot be
  fetched is said the same way, and no publish is judged on main in that tick.
- **the-relay-carries-each-host-line-once.** On a machine with a Conductor log, each tick reads the other machine's
  outcome lines and its `reading.json` by ssh, and writes each line it has not relayed once (head `PUBLISH WATCHDOG`,
  `<host> (relayed): ...`). A host that cannot be read, or whose reading is older than 10 minutes, reads unknown: said
  once when it turns unknown, and once when it reads again.

- **a-stale-relay-reading-is-unknown.** A host whose `reading.json` is missing, cannot be parsed, or is older than 10
  minutes reads `unknown` in this machine's `reading.json` (`relayed.<host>`), while the outcome lines it holds are
  still relayed. Found by the fresh read of `b50587ee5656` (it read "0 new line(s)"); repaired in `26d3893877f`.
- **the-service-runs-a-watchdog-tick.** The shipped `rm-publish-watchdog.service` runs `publish_watchdog.py tick` with
  the machine's `dispatch` clone as `--main-repo`. A unit that ran `show` would exit 0 and read nothing.

## LIMITS

- **`STUCK_S = 600`.** Danger: a waiter beside a free slot waited unseen (SteveDesktop, 2026-12-03, up to 105 min).
  Evidence: a waiter whose reach allows takes a free slot within `POLL_S` (0.2 s); ten minutes is the brief's line, far
  past any take. It ends no work: it only decides when a line is said.
- **`CONFIRM_S = 50`.** Ends no work by itself: an act needs two looks this far apart. The fixed `./publish` leaves the
  line by itself at its next wait report (`SAY_S`, 30 s), so the watchdog acts only on a publish that does not (the code
  before, or a holder inside a long check batch).
- **`SSH_S = 60`, `FETCH_S = 120`, `landed_content.GIT_TIMEOUT_S = 120`.** Hang guards on one call each (class ssh,
  git). A call that does not end reads unknown or could not look; the tick goes on.
- **The unit's `TimeoutStartSec`.** A hang guard on one tick (its comment names the measured run).

## PROOF

- 2026-12-03, Archmagi: on the parent (`publish_watchdog.py` absent) the selftest could not load its module (red); on the
  fix the seven promises are green, and `--mutants` plants (`record-not-cleared`, `inherited-lock-unsaid`,
  `dead-ticket-kept`, `stuck-said-every-tick`, `killed-at-first-look`, `cherry-decides`, `unknown-reads-free`,
  `relay-repeats`, `unmarked-record-said`) are each caught by the red of their promise, 9 of 9 (see the item's notes for
  the readings).
