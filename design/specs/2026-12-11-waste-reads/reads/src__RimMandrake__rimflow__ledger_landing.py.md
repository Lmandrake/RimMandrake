# Whole waste read: ledger_landing.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 155.
Read all 139 lines (6,894 bytes) at origin/main `45967501b7d234519993e3042cb6673afb41229c` on
2026-12-16 by detached waste worker w2 (Work Desktop, macOS). Source SHA256:
`248111f8517f250e80e4b3bba5a24993bc7099e7942cb96c4411756fe1da1444`.

## Before the read

The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1227` (2026-12-03),
before the rule date, so this read is owed. The later flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:759` (2026-12-12, a failed index lookup dropped a move
source) remains debt; this waste read neither clears that flag nor declares the file CLEAN. The source's
newest commit is `c68d6d0756` (2026-12-11).

## Recurring callers

- Timer chain (queue.json): `rm-clone-return.timer` (SteveDesktop, hourly) → `rm-clone-return.service` →
  `detached_helper.py return --all` → this module. On that path `detached_helper.py:1569-1595` and `:4168`
  call only `publish_argv`, a pure list build: no git call, no file read, no subprocess from this module.
- Other `publish_argv` callers (pure, same cost): `detached_helper.py:497`, `seat_restart.py:3422`,
  `ruling_fast.py:280`, `role_clones.py:344`.
- `land`/`repo_paths` (the only code here that runs subprocesses) run once per `rimflow <verb> --publish`
  call (`cli.py:6593-6600`), and `wrote` runs once per shard append (`model.py:1572`) and per prose move
  (`cli.py:419, 2672-2673, 4132-4133`). These are launch/landing paths reached by detached workers and
  dispatchers (`list_dispatch`, `list_effect`, `whole_jobs`, `red_dispatch`), not loops inside a timer.

## Findings

- **One `git rev-parse --show-toplevel` per recorded path, polish, not fixed.** Measured in this clone with
  a counting runner on `repo_paths`: a `note` (one shard) makes 1 git call, 0.025 s; a `close` shape (shard,
  live item, closed item, both item files absent) makes 3 `rev-parse` + 2 `ls-files` = 5 calls, 0.208 s.
  A cache of the toplevel by directory would save at most 1 call per close (the live and closed item are in
  different directories). The publish that follows takes seconds, so this is under 1 % of a landing, on no
  timer path. Not significant.
- **The exit code 4 is decided in five places, rot, listed.** `LANDING_FAILED = 4` here; literal copies
  `WRITTEN_NOT_LANDED = 4` in `list_dispatch.py:140` and `list_effect.py:431`, and bare `4` in
  `whole_jobs.py:795-876` (3 sites) and `red_dispatch.py:744-767` (3 sites). Each copy carries a comment
  naming this module, and they agree today. A change to the code here would not reach them. This is a duplicate
  decider, but the fix touches four other files outside this read's one file, so it is listed and not made.
- **`_written` membership is a list scan, not waste.** `wrote` checks `p not in _written` (O(n) per call).
  One verb records at most 3 paths (measured shapes above), and `cli.main` resets the list per verb. There
  is no growth with no bound in a timer process: the timer path never calls `wrote`.
- **`PUBLISH_TIMEOUT_S = 21600` (6 h), not a waste finding.** It carries a `budget: class=publish` mark and
  is a hang guard, not a wait; no waiting happens unless publish itself hangs. Not changed.

No dead code: each of the eight functions has a live caller (grep of `src/`). No retired requirement found:
the boundary page `design/specs/2026-11-22-ledger-write-lands-its-shard/boundary.md` still names the behaviour.

## Tests

`env -u RIMFLOW_SEAT -u AGENT_SEAT python3 src/RimMandrake/rimflow/selftest_ledger_landing.py`: PASS,
0 failed (rc 0), before the read. No code changed, so no after-run is owed.

## NOT READ

- The rate of `--publish` calls a day on the Desktop and SteveDesktop: COULD NOT LOOK (macOS here has no
  systemd journal of the SteveDesktop timer or the Linux dispatchers). The per-call costs above are measured;
  a daily total is not.
- `publish.py`'s own cost after `land` hands over (a separate file in the queue).
- The behaviour of the hourly timer on SteveDesktop itself: not run here.
