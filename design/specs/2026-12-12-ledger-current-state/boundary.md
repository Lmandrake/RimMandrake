# BOUNDARY: One kept current state of the ledger for every reader on a machine (`ledger_index.current`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/ledger_index.py` (the section "The current state of the ledger": `current`, `share`,
`TreeSource`, `GitSource`, `world_of`, `reap`); the calls into it: `src/RimMandrake/rimflow/model.py` (`read_clone`,
`replay`, `_replay_given`, `replay_clone`, `replay_observer`, `_fold`'s `start`) and
`src/RimMandrake/Utils/ops_core/ops_ledger.py` (`read_ledger`); the readers that opt in with `share()` (§Adopted
readers). Tests: `src/RimMandrake/rimflow/selftest_ledger_state.py`.

Item (direct line): `RIMMANDRAKE_SHARED_CURRENT_STATE_INDEX_OF_THE_LEDGER_GET_IT`. The user, 2026-12-11: "Yup,
definitely want to fix the shared current-state index of the ledger." The design decision is the Conductor's (the
brief of that line): one kept current state, made from the shards and brought up to date from their new tails, that
every reader on a machine shares; the answer equal to today's fold; no reader that blocks on another.

Offline simulation: **yes**. The kept state is a pure function of the ledger files' bytes and the fold's code: a
throwaway ledger (synthetic events, or a frozen copy of a real clone's ledger given with `--ledger`), a throwaway git
repository and a throwaway state folder decide every branch with no live system, unit, game or model. Only the cost on
the running timers (the `Consumed` line of a unit run) needs the live machine.

## Why

One whole read of the ledger (65 MB, about 113,000 events) is 1.4 to 1.9 s CPU and its fold 1.3 to 3.8 s (the higher
figures on a loaded SteveDesktop, 2026-12-11). Every timer, hook and command of a machine read and folded it for
itself, again and again (§The readers, counted). `tick_scope` / `ledger_index.index` (the Dispatch tick's shared reads,
`design/specs/2026-12-11-dispatch-tick-reads/boundary.md`) keep one tick's reads and the shards' slim lines for
`maturation.py`'s questions; they serve one process, and nothing else on the machine.

## The design

**What is kept, per source** (a source is one clone's working-tree ledger, or one git ref of a clone, as
`ops_ledger.read_ledger(origin=root)` reads `refs/remotes/origin/main`), in `state_dir()`
(`~/.local/state/rimmandrake/ledger_state`, ext4; `RM_LEDGER_STATE_DIR` moves it):

- **The base**, two files named by their generation: `<slot>.base.<gen>.events.pickle`, every event before the recent
  window in `model.canonical_order` (the order `model.read()` returns), and `<slot>.base.<gen>.world.pickle`, the World
  of `model.replay` folded from those events. The base is the events older than `RECENT_S` (24 h) before the newest
  event. It is rewritten only when it moves (about once a day) or the record is made again.
- **The recent record**, `<slot>.recent.pickle`: the files it was made from (each one's cheap id, size and hash), the
  base's generation, its count of events and the order key of its last one, and every event after the base. It is
  rewritten on each change (0.8 MB on 2026-12-11).
- `<slot>.src`: which source the slot is for (the reap reads it); `<slot>.lock`: the writer's lock.

A reader of events loads the base's events and adds the recent events. A reader of the World loads the base's World and
folds the recent events onto it (`_fold` at their places in the whole list, then `link_parent_homes`). The per-item
facts are the World's own `Item` slots, all of them, not a chosen subset: state, kind, owner, target, needs, block and
its lift, home, caused-by, claim, lease, runs, history and the rest. A subset would be a second decider of item state.

**Why a base and a recent window.** New ledger lines arrive out of order: of the 780 ledger commits of origin/main in
the 24 h to 2026-12-11 10 PM PST, 197 brought lines that sort before the newest line already there, by a median 173 s
and at most 16,147 s (4.5 h); read in batches of four commits, 95 of 194 did. A fold of only new lines onto the
finished World would be wrong for every one of them. Lines that sort inside the recent window are merged into it and
the window is folded again onto the base (tens of milliseconds); a line that sorts before the base makes the record
again from the whole ledger. `RECENT_S` is not a limit that ends work: a late line costs one whole read and fold.

**How a file is checked.** Each file of the source carries a cheap id (size and modification time; a git blob id)
and, in the record, its size and a hash of its bytes. A file whose id is the same is not read. A file whose id moved
is read: if its old bytes hash the same, only the new lines are parsed; anything else (a file edited in place,
shortened or removed) makes the record again from the whole ledger. A moved base is written under a new generation
before the recent record that names it, so a reader holding the old recent record still finds the old base. Bytes that today's reader would treat in any way
but parsing every line (a line that is not JSON, bytes that are not UTF-8, a last line with no newline) are given to
today's reader, so its answer, its retry and its error stay exactly what they are.

**The fold's code is part of the record.** A record carries a hash of the modules the fold runs (`FOLD_CODE`); a record
made by other code is made again.

**Readers and the writer.** A reader never takes a lock and never waits. A record is written whole to a temporary file
and renamed over the old one, so a reader sees an old record or a new one, never half of one. A reader that made a
new answer writes it only if it takes the slot's writer lock without waiting (`flock LOCK_NB`); when another process
holds the lock, that one writes, and this reader keeps its own answer. Two timers and a hook asking in the same second
each get an equal answer; at most one writes.

**Opt-in per program.** `ledger_index.share()` at a program's start makes `model.read()` / `model.read_clone()`,
`model.replay()` of those events, `model.replay_clone()` and `ops_ledger.read_ledger()` (origin, or one clone) answer
from the kept state. A program that does not call it reads as before. `RM_LEDGER_STATE=off` turns it off for a run.
Each kept answer is a fresh copy (unpickled per call): a reader that changes what it was given changes only its copy.

**An observer that does not need the fold.** `model.replay_observer(events, world, observe)` calls an observer as
`replay(events, observe=)` does, with `ok` and the stripped fields of the finished fold, for an observer that does
not read the World part way through (list_dispatch's `Openings`, marked `world_free`, through `list_effect._world`). The fold itself
comes from the kept state.

**Built on what exists.** The new section lives in `ledger_index.py` beside the tick's slim index, reusing its digest
and its kept-record rules; `model.read_clone`, `replay` and `replay_clone` keep their tick-scope sharing and take the
kept answer underneath it. No second index of the shards is built: the tick's slim lists stay the answer to
`maturation.py`'s line-order questions (first line of an id, file order), which the canonical event list does not hold.

## The readers, counted

Measured on Archmagi with an inotify watch on the frozen head file `events.jsonl` of every clone (one open is one
whole tree read) and a poll of `git archive` of the ledger, each attributed to its process's systemd unit
(`/mnt/d/ClaudeWork/scratch/ledger_readers/watch_opens.py`). First window: 2026-12-11 10:15 to 10:47 PM PST, 269 opens;
a process that ended before the watch's scan of `/proc` is attributed to the one timer unit running at that moment, or
left unattributed (177 of 269 in this window, most of them inside bursts of a certification rerun and a Codex job that
ran selftests and launches in the dispatch clone). Rates are per day at this window's pace.

| program | caller | how often | whole reads in one run | reads a day (this window) |
|---|---|---|---|---|
| `Utils/findings_fold.py run` | `testq-tick.timer` | 60 s after the last | 1 (tree) | about 680 |
| `rimflow/maturation_dispatch.py tick` | `rm-maturation-dispatch.timer` | 60 s | 1 (tree, a tick scope) | about 590 |
| `Utils/ops_watch.py run --family …` | `rm-metronome-sense.timer` | 60 s after the last | 1 to 2: `c_flow` (git `origin/main`, with a fold), `c_roles` (git), `wrapup` (tree, with a fold) | about 450 |
| `Utils/account_plan.py pass` | `account-plan.timer` | 5 min | 1 (tree) | about 140 |
| `rimflow/dispatcher.py tick` | `rm-metronome.timer` | 60 s after the last | 1 (tree) | about 140 |
| `Utils/deadman_check.py run` | `rm-deadman.timer` | 15 min | 2 (tree, bench and dispatch) | about 140 |
| `rimflow/list_effect.py tick` | `rm-list-effect.timer` | 15 min | 1 (tree, with a fold) | about 90 |
| `rimflow/work_router.py page` | `rm-work-router-page.timer` | 5 min | 1 (tree, with a fold) | about 90 |
| `.claude/hooks/queue_lint.py` | every prompt of a window (bench) | each prompt | 1 (tree) | about 90 |
| `Utils/statusline.py` | every status line of a window (bench) | each render | 1 (tree) | about 90 |
| `.claude/hooks/conductor_goodbye.py` | a window's end of turn (bench) | each turn | 1 (tree) | about 90 |
| `rimflow/list_dispatch.py tick` | `rm-list-dispatch.timer` | 10 min | 1 (tree, a tick scope) and a fold with an observer | about 45 |
| `rimflow/idle_assets_check.py tick` | `rm-idle-assets.timer` | 30 min | 1 (tree) | about 45 |
| `Utils/ops_core/streams.py collect` | `rm-streams-collect.timer` | 15 min | 1 (tree, bench, with an observer fold) | about 45 |
| `rimflow/cli.py` and other commands | windows and helpers | each command | 1 (tree) | about 600, with the unattributed bursts |

`git` processes of `testq-tick`, `rm-tip-check` and `testq-steward-watch` also open the head file (a `git status` that
hashes it after a pull moved its time); they are not reads of the ledger by a reader, and nothing here changes them.

## Adopted readers

Each row: one run of the ledger part of the reader, in its own process (imports included), on SteveDesktop,
2026-12-11, before (`RM_LEDGER_STATE=off`) and after (`share()`, the record kept), by
`/mnt/d/ClaudeWork/scratch/ledger_readers/probe/passes.py`. A whole read is one open of the head file or one `git
archive` of the ledger.

| reader (what one run does with the ledger) | whole reads before → after | CPU s before → after |
|---|---|---|
| `ops_watch.py` `c_flow` (git `origin/main`, read and fold) | 1 → 0 | 6.63 → 1.90 |
| `ops_watch.py` `c_roles` (git `origin/main`, read) | 1 → 0 | 2.86 → 1.00 |
| `ops_watch.py` `wrapup` (tree, read and fold) | 1 → 0 | 4.67 → 1.58 |
| `list_dispatch.py tick` (a tick scope: the World with `Openings`, four more reads, the router child's World) | 1 read and 1 observer fold → 0 and 0 | 5.59 → 1.90 |
| `maturation_dispatch.py tick` (a tick scope: `model.read`, `replay_clone`) | 1 → 0 | 3.99 → 0.77 |
| `dispatcher.py tick` (`role_launch.read_ledger`: read and fold) | 1 → 0 | 3.99 → 0.75 |
| `work_router.py page`, `list_effect.py tick` (`model.read`, `replay`) | 1 → 0 | 4.31 → 0.74 |
| `findings_fold.py run` (read, then a fold with an observer that reads the World part way) | 1 → 0; the fold stays | 4.14 → 3.30 |
| `ops_core/streams.py collect` (read, then `owner_rulings`' observer fold) | 1 → 0; the fold stays | 4.82 → 3.10 |
| `deadman_check.py run` (two clones' union, then a fold) | 2 → 0; the union's sort and fold stay | 8.71 → 6.75 (one clone given twice) |

The rows after `ops_watch` were measured by `/mnt/d/ClaudeWork/scratch/ledger_readers/probe/ld_gather.py` and
`readers.py` the same way. Each program opts in with one `share()` at the top of its `main()`.

The first reader after a change pays the tail update (0.88 s CPU for 30 minutes of new lines, against 4.25 s for a
whole read and fold); a record made from nothing costs what a whole read and fold costs today.

## Readers not adopted, and why

- `.claude/hooks/queue_lint.py`, `.claude/hooks/conductor_goodbye.py`, `Utils/statusline.py`: a window's hooks are
  stdlib-only readers of their own (no import of `rimflow`), so a slow or broken rimflow import cannot stop a window's
  prompt; `statusline.py` reads only when its view is stale. About 90 reads a day each, from the bench window.
- `Utils/account_plan.py pass`: it reads ledger lines with a scan of its own (a byte read, not `model.read`); the scan
  is not a fold, and moving it is a change to the account plan's own reader.
- `findings_fold.py` and `streams.py` keep their observer folds: each observer reads the World part way through the
  fold (an item's state at each event), which `replay_observer` does not give. A kept observer state is the next step
  if their cost matters; it was not built here.
- Commands of windows and helpers (`rimflow/cli.py` and the rest): each is one short process with one read; the CLI's
  write path checks an event against a strict fold. Not adopted in this job.

## Seen live (Archmagi, 2026-12-11 to 2026-12-12)

The timers run the code of the last-verified pointer (`src/RimMandrake/Utils/verified_pointer.py show`); the adopted
code reached them when the pointer moved, at 23:35:04 PST (the runner clone's reset to `700867b2bb`).

- Whole-ledger opens per hour, by unit, counted by an inotify watch on each runner clone's head file
  (`/mnt/d/ClaudeWork/scratch/ledger_readers/watch_opens.py`; 0.75 h before the move, 0.44 h after):
  rm-maturation-dispatch 29.4 → 0; rm-metronome (dispatcher.py) 14.7 → 0; rm-deadman 4.0 → 0; rm-list-effect 4.0 → 0;
  testq-tick 33.4 → 4.5 (the rest are its `git reset`); rm-list-dispatch 2 opens in the first window → 0.
- ops_watch's own seconds per collector (`collector_s` in the ops series under `/mnt/d/ClaudeWork/rimmandrake/ops_watch/series/`):
  flow median 3.08 s (n=33) → 1.58 s (n=6); roles 1.97 s (n=17) → 1.37 s (n=2); wrapup 3.84 s (n=17) → 3.22 s (n=2).
- rm-metronome-sense passes that ran flow: median 5.36 s CPU (n=9, 22:35–23:17) → 3.04 s CPU (n=3, 23:46–23:57, no
  rebuild in them).
- rm-list-dispatch, CPU of one run: 20:05–23:34, 22 runs from 10.2 s to 76.6 s (median about 13 s); after the move
  9.0 s, 23.8 s and 27.5 s (00:06, at a load of 18.8 on 14 CPUs, with a launch). The tick's ledger part is a small
  share of its cost: its CPU follows its launches and the machine's load, and no drop is seen in its Consumed line.

## ACCEPTS (the only inputs this is built for)

- **A ledger in a working tree** whose `infrastructure/state/ledger/` holds the frozen `events.jsonl` and the per-seat
  shards under `events/`, as `model.ledger_files()` lists them.
- **A git ref of a clone** whose tree holds the same files (`GitSource`, `refs/remotes/origin/main` by default).
- **A state folder on a local filesystem** that the reader's user may write; one that cannot be written is used for
  nothing, and every answer is then read whole and said so.

## DOES NOT SURVIVE (not promised)

- **A file whose size and modification time stay the same while its bytes change.** Its record is trusted. The shards
  are append-only (`ledger_lint.py` refuses any other edit at landing), and every append moves the size.
- **An old clone with new code.** Records are keyed by the fold's code, so two clones on different code keep two
  records; neither is wrong, and the reap removes the unused one.
- **A reader that changes the events or World it was given and expects the next answer to hold the change.** Each
  answer is a fresh copy, as a fresh read is today.
- **An observer given to `replay_observer` that reads the World part way through the fold.** It is given the finished
  World. Such an observer passes `observe=` to `model.replay`, which still folds.

## LIMITS

- `GitSource.GIT_S` (60 s) ends one `git ls-tree` or `git cat-file --batch` of the ledger. Danger: a git that hangs on
  a lock holds the reader's whole pass (the ops_watch sense pass's hang guard is 1,300 s). Evidence: the git reads of
  the ledger measured under 1 s (SteveDesktop, 2026-12-11), so 60 s is over 10 times that. A git that meets it is an
  error of the read; the reader falls back to today's `git archive` read, which keeps its own 5 s limit.
- `reap(keep_s=7 days)` deletes the record of a source nobody asked for in 7 days, and at once the record of a source
  whose clone is gone. Danger: a record is about 80 MB, and run clones come and go (36 on Archmagi, 2026-12-11); with
  no reap the folder grows with every clone ever read. Evidence: a standing clone is read every minute; a record
  deleted wrongly costs one whole read.
- `RECENT_S` (24 h) is a cost line, not a limit (§Why a base and a recent window).

## LIFE CYCLES

- **A record** is made by the first reader of a source that finds none (a whole read and fold, as today's, and the
  pickles). Each later reader that finds the files unchanged loads it; each that finds appended lines folds them in and,
  holding the writer's lock, replaces the recent record. When more than half of the recent part is older than the
  window, the writer folds that half into a new base. A line before the base, an edit that is not an append, or other
  code makes it again whole. It is deleted by `reap` (run by every writer) when its clone is gone or it was not asked
  for in 7 days; a base that no recent record names is deleted an hour after it was written.
- **A temporary file** of a writer that died lives at most an hour past its last write; `reap` deletes it.
- **The opt-in** lives as long as the process that called `share()`.

## PROMISES (each one is owed a test of the same name, in `selftest_ledger_state.py`)

- **kept-answer-equals-todays-read-and-fold.** For a first answer, unchanged files, lines appended out of order inside
  the recent window, a new shard file, a base moved forward, a line after the moved base, a line that sorts before the
  base, and one event appended in two files, `current()` gives the events of `model.read()` (equal, in order) and a
  World equal to `model.replay`'s in every World field, every item id in order, and every slot of every item. By hand,
  `--ledger <root>`: the same on a frozen copy of a real clone's ledger, cut back by each file's last 0 to 6 hours and
  grown back in three steps (12,929 items, all equal, SteveDesktop, 2026-12-11).
- **a-planted-wrong-fold-is-seen.** The comparator reports a fold given the wrong places and one item's planted state.
  `--plant` with `--ledger`: every grown step of the real ledger goes red (2026-12-11: red on all three, green without).
- **only-appends-are-tailed.** A file edited in place, a shortened file and a removed file are read whole and equal; a
  last line with no newline is read by today's reader, which says why; a line that is not JSON raises today's error,
  word for word.
- **kept-record-of-other-code-is-not-used.** A record of another code hash is made again; fold-code-is-named: a fold in
  a fresh process loads no repository module outside `FOLD_CODE`.
- **a-base-made-under-another-module-name-is-read.** A base folded by `model.py` loaded as `rimflow_model_ro`
  (`role_launch.read_ledger`) is read by a process that knows it as `model`, and answers `kept`, equal.
- **readers-never-wait.** While another process holds the writer's lock, a reader answers at once, equal, and writes
  nothing; the next reader writes the record and the one after reads it.
- **a-record-that-cannot-be-read-is-made-again.** Records that do not unpickle are made again from the whole ledger.
- **cannot-look-is-never-empty.** With a state folder that cannot be made, every answer is the whole ledger, equal, and
  the reader says so on stderr.
- **share-is-opt-in.** Without `share()`, `model.read` and `model.replay` keep nothing and read as before; with it,
  they give the kept answer, equal; `RM_LEDGER_STATE=off` reads as before; a plain list, or a kept list a caller grew,
  is folded by `replay` itself.
- **observer-without-fold.** `replay_observer` calls an observer as `replay(observe=)` does, refusals and stripped
  fields included, and list_dispatch's `Openings` comes out the same; with `share()`, `list_effect._world(observe=Openings)` gives the kept World
  and the same `Openings`.
- **git-source-equals-read-ledger-origin.** On a throwaway git repository, the git source equals
  `ops_ledger.read_ledger(origin=)` for a first answer, the same ref (`kept`), a moved working tree under an unmoved
  ref (`kept`), and a ref moved by appends (`tail`); with `share()`, `read_ledger(origin=)` is the kept answer; a ref
  that is gone raises today's error, and the reader says the kept state was not used.
- **a-union-of-clones-equals-read-ledger.** With `share()`, `ops_ledger.read_ledger` of two clones (deadman_check's
  read) is the canonical order of each clone's kept events, equal to one whole read of both.
- **the-state-folder-is-reaped.** A gone source's record, a base that no record names and an old writer's leftover are
  deleted; the live record and a base younger than an hour stay, and the live record still answers.
- **a-tail-update-writes-only-the-recent-record.** Appended lines leave the base files as they were; a line that moves
  the base writes it under a new name and leaves the old one for a reader of the old record; the moved base answers.
- **a-reader-that-does-not-use-the-kept-state-says-why.** A kept record that cannot answer (a file changed other than by
  an append, the fold code changed) makes the reader print one line on stderr naming the source and the reason; a fall
  back to today's reader prints one line with its reason; a kept answer prints nothing.
