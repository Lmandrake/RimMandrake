# BOUNDARY: the publish watchdog, an observer outside every run, Design Version 0.2.0

Code: `src/RimMandrake/rimflow/publish_watchdog.py` (`Ticker.tick`, `read_gate`, `work_on_main`, `Ticker.relay_host`,
`read_verifier`, `reclaim_tree`, `acquire_tree_lease`, `write_fenced`),
`src/RimMandrake/Utils/landed_content.py` (`on_main`), and the units `src/RimMandrake/Utils/systemd/rm-publish-watchdog.service`
and `.timer`. Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_publish_watchdog.py`.

Items `RIMMANDRAKE_END_PUBLISH_WAIT_WHEN_WORK_ALREADY_ON_MAIN` and
`RIMMANDRAKE_WATCH_PUBLISH_LINE_OUTSIDE_RUNS_TWO_MINUTES_NO_PROGRESS`; plan
`design/specs/2026-12-03-publish-gate-cost/03-merged.md` part 1, A5. The owner, 2026-12-03: "this must never happen
again. It's not even CPU bound". Measured that evening on SteveDesktop: publishes held the only check slot for over 60
minutes, and waited up to 105 minutes, with their work already on origin/main; after the count went from 1 to 2 at
8:25 PM PST three waiters kept 1 slot while slot 1 stood free. Nobody outside an agent run read the line: the Conductor
read both machines by hand each half hour.

Offline simulation: yes. The tests stand a gate folder, real flock holders, kept trees with fence files, fake `/proc`
entries, verifier readings, real git clones and a bare origin in a temp folder, and drive `Ticker` with a fixed clock,
a recording killer, an injectable verifier act and a fake ssh. The real code runs; nothing is copied.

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
- **oldest-waiting-ticket-age-is-read-and-acted-on.** Each tick computes `oldest_wait_s` from the oldest live waiting
  ticket in each gate's queue (0 when empty) and records it in `reading.json`. When all wide slots are held and the
  oldest live waiter has waited at least `STUCK_S`, the watchdog inspects the active holders and emits one explicit
  `wait-line-aged` outcome naming the waiter, wait age, queue length, and blocking holders (once per ticket).
- **slot-holder-without-progress-for-two-minutes-raises.** Each tick tracks every live wide-slot holder's progress
  (new lines/bytes in the door-timing log `publish_door.jsonl`, new check output lines on the holder's `fd/1`/`fd/2` or
  configured check log, or changing `.check-slots` activity for that pid, reading `<proc_root>` so tests use a fake
  `/proc`). Progress resets the holder's clock; `NO_PROGRESS_S` (120 s) without a new door-timing or check line
  triggers a reconcile and raises one explicit `holder-no-progress` outcome (once per stall until progress resumes, when
  one recovery line says so).
- **holders-share-one-timing-observation-per-tick.** All live holders in one tick receive one shared door-timing
  byte/line observation. Their exact timing signatures stay the same for fixed input, and the next tick observes
  newly appended timing bytes. A tick with no live holders does no timing-log read.
- **verifier-oldest-uncovered-age-is-read-and-acted-on.** When `<rm_root>/door-reads-refresh` exists (on the real
  machines `/home/mandrake/rm/door-reads-refresh/reading.json`), each tick reads `oldest_uncovered_s` and its timestamp
  `at`. When `oldest_uncovered_s` exceeds `VERIFIER_MAX_UNCOVERED_S` (900 s), or the reading is missing, unreadable,
  unparseable, or older than `VERIFIER_MAX_AGE_S` (3600 s), the watchdog runs its one automatic verifier act (kicking
  `rm-door-reads-refresh.service` on live runs, injectable in tests) and emits one explicit outcome
  (`verifier-uncovered-aged` or `verifier-unknown`, reading `UNKNOWN`, never free/ok); recovery emits one clear line.
- **each-reading-has-explicit-outcome-and-unreachable-reads-unknown.** `reading.json` records a `readings` map covering
  `oldest_wait`, `holder_progress`, `dead_holder`, `verifier`, and (when relaying) `remote`, each with explicit
  `status`, `act`, and `outcome`. An unreachable machine or unreadable gate reads `UNKNOWN` (`"unknown"` in `gates` and
  `relayed`), never free or ok.
- **fenced-tree-reclaim-never-yields-two-writers.** Kept-tree reclamation (`reclaim_tree`) and worker tree leases
  (`acquire_tree_lease`, `write_fenced`) share the tree's inode-preserving `<tree>.lock` (never unlinked) and monotonic
  epoch file `<tree>.fence`. A worker that dies and restarts while the watchdog reclaims its tree never yields two
  concurrent writers: if the restarted worker holds `<tree>.lock` first, reclamation skips cleanly (`skipped-held`);
  while the watchdog holds `<tree>.lock`, it advances the epoch, cleans stale `.git/*.lock` files, blocks concurrent
  leases, and invalidates any stale pre-reclaim lease (`FenceViolation`). Clearing a dead wide-slot holder triggers
  fenced reclamation of its kept tree when present.

## LIMITS

- **`STUCK_S = 600`.** Danger: a waiter beside a free slot waited unseen (SteveDesktop, 2026-12-03, up to 105 min).
  Evidence: a waiter whose reach allows takes a free slot within `POLL_S` (0.2 s); ten minutes is the brief's line, far
  past any take. It ends no work: it only decides when a line is said.
- **`NO_PROGRESS_S = 120`.** Danger: a stalled slot holder holds the publish line silently (`03-merged.md` A5, two
  minutes without progress triggers reconcile). Evidence: SteveDesktop 2026-12-03 stall where holders sat for 60+ min
  without finishing; healthy checks emit check/timing lines well within 2 minutes. Ends no work: reconciles and raises
  an explicit outcome line.
- **`VERIFIER_MAX_UNCOVERED_S = 900`, `VERIFIER_MAX_AGE_S = 3600`.** Danger: stale or stopped tip verifier leaves B1
  coverage blind (`02a-gpt-blind.md` 15 min uncovered threshold; `RIMMANDRAKE_OPEN_GATE_CAPACITY_AND_TIP_VERIFIER_TONIGHT`
  1 h max reading age). Ends no work: triggers verifier kick and raises an explicit outcome line.
- **`CONFIRM_S = 50`.** Ends no work by itself: an act needs two looks this far apart. The fixed `./publish` leaves the
  line by itself at its next wait report (`SAY_S`, 30 s), so the watchdog acts only on a publish that does not (the code
  before, or a holder inside a long check batch).
- **`SSH_S = 60`, `FETCH_S = 120`, `VERIFIER_KICK_S = 30`, `landed_content.GIT_TIMEOUT_S = 120`.** Hang guards on one
  call each (class ssh, git, systemctl). A call that does not end reads unknown or could not look; the tick goes on.
- **The unit's `TimeoutStartSec`.** A hang guard on one tick (its comment names the measured run).

## PROOF

- 2026-12-03, Archmagi: on the parent (`publish_watchdog.py` absent) the selftest could not load its module (red); on the
  fix the seven promises are green, and `--mutants` plants (`record-not-cleared`, `inherited-lock-unsaid`,
  `dead-ticket-kept`, `stuck-said-every-tick`, `killed-at-first-look`, `cherry-decides`, `unknown-reads-free`,
  `relay-repeats`, `unmarked-record-said`) are each caught by the red of their promise, 9 of 9 (see the item's notes for
  the readings).
- 2026-12-09, Archmagi (`RIMMANDRAKE_WATCH_PUBLISH_LINE_OUTSIDE_RUNS_TWO_MINUTES_NO_PROGRESS`): the 5 new offline
  promises (fake clock + fake `/proc`: oldest waiting ticket age, 2-minute no-progress detection on door-timing/check
  lines, verifier `oldest_uncovered_s` in `door-reads-refresh/reading.json`, explicit outcomes with unreachable =
  `UNKNOWN`, and fenced kept-tree reclamation) went red on parent (5 FAIL), green on fix (14/14 promises covered, 0
  red), and `--mutants` caught 25 of 25 plants.
