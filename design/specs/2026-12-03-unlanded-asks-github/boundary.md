# BOUNDARY: a clone's commit on GitHub's main is landed while the mirror lags, Design Version 0.1.0

Code: `clone_unlanded` in `src/RimMandrake/Utils/scratch_clone.py`, and `true_tip` and `_ask_true_tip` in
`src/RimMandrake/Utils/scratch_reap.py`. Readers of `clone_unlanded`: the restart tidy (`seat_clones` in
`src/RimMandrake/rimflow/seat_restart.py`, alarm `restart:<seat>:clone_unlanded`) and the stranded-clone watch
(`scratch_stranded`). Item: `RIMMANDRAKE_TRUST_LANDED_TIP_MIRROR_LAG_CRIES_UNLANDED`, written 2026-12-03. The promise has
a test of its name in `src/RimMandrake/Utils/selftest_scratch_clone.py`.

## The failure

`clone_unlanded` proved a push only by the mirror (`/home/mandrake/rm/mirror.git`), which `mirror.py` syncs from GitHub
some minutes late. On 2026-12-03 the clone `slender-watch-1796177107` sat at a commit that GitHub's main held, past the
mirror's tip. That clone read "14", then "3 commit(s) on no remote" as the mirror caught up, and each reading rang a seats
incident to a paid Conductor run (incident `seats-20261203134730`). A clone's own `refs/remotes/origin/main` is not
trusted, and stays untrusted: a clone's origin can be another local clone (`local_remote_clone` in
`selftest_scratch_reap.py`), and a `--shared` clone's ref is days stale.

## The design

- When the mirror's tips leave commits that the clone alone seems to hold, and the clone is of this repo, `true_tip`
  asks GitHub's main through the MIRROR's own `origin` (`git ls-remote origin refs/heads/main`), never through the
  clone's remote.
- When the mirror lacks that commit's objects, a fetch brings them into the mirror with no destination ref, no refmap
  (`--refmap=`) and no `FETCH_HEAD`, so no ref of the mirror moves: `mirror.py` still owns the sync. The clone reads the
  objects through `read_objects()`.
- The answer is asked once a process (a lock guards it for the watch's threads). The commits that GitHub's main reaches
  are then landed; the rest are still counted.
- Could not look (no origin, unreachable, a timeout, objects still missing): the mirror's word stands, so the commits
  are held as before.

## ACCEPTS (the only inputs this is built for)

- **a-mirror-whose-origin-is-github.** The first of `origin_mirrors()`, a fetch-only bare repo with remote `origin` at
  GitHub, never force-pushed.

## DOES NOT SURVIVE (not promised)

- **a-main-that-moves-during-a-long-process.** The tip is asked once a process. A process that runs for hours judges
  later commits by the mirror alone, as before this change: they are held, never cleared.

## PROMISES (each one is owed a test of the same name)

- **github-main-past-a-lagging-mirror-is-landed.** A clone whose commit GitHub's main holds, past the mirror's tip,
  reads no commit on no remote. A commit on no ref of GitHub is still held, also when the clone's own tracking ref
  points at it. With no origin on the mirror, or an origin that cannot be reached, the commit is held. Asking GitHub
  moves no ref of the mirror.
- **a-published-twin-whose-shard-context-moved-is-landed.** A clone's commit whose same-subject twin on main has the same
  patch outside the noise `.jsonl` shards (`POOL_NOISE`), and whose shard lines at that commit main's tip all holds, reads
  no commit on no remote. A twin whose shard line main lacks, or whose code differs, is still held. Commit
  `736f1cb7c00`: on 2026-12-06 (UTC) `./publish` re-made two
  direct-line commits on a newer main; each appended a line to `infrastructure/state/code_review/flags/BENCH.jsonl` that
  landed in another context, so the whole patch-id differed and the restart rang `restart:BENCH:clone_unlanded`
  (incident `seats-20261206003720`).
- **clone-unlanded-batches-mirror-blob-checks.** `clone_unlanded` compares dirty files against the mirror's main in at
  most two `git cat-file` subprocesses (`--batch-check` plus `--batch` for differing `POOL_NOISE` `.jsonl` shards), never
  one subprocess per dirty file. Mirror-identical files and mirror-held `POOL_NOISE` shards are excused; local edits,
  deletions, symlinks and unlanded shard lines stay held. Item `OPS_SEATS_READING_RESTORE_IMJA_SQKP`: on
  2026-12-09T23:43:49Z, `noise_on_mirror` spawned one `git cat-file blob` per file across ~48k files, blocking
  `rm-metronome` `dispatch` for 950.4 s and freezing `dispatcher/state.json` past the 10 min `SEATS_BLIND` limit.
- **clone-unlanded-skips-unchecked-and-creating-clones.** `clone_unlanded` returns no dirty files while
  `scratch_clone.clone()` holds an exclusive `flock` on `.git/scratch_clone.creating.lock`, and skips `git status` on a
  `--no-checkout` clone that has no `.git/index` and no entry outside `.git`. A stale lock file after a process death,
  any unpushed commit on a `--no-checkout` clone, any file outside `.git`, and real deletions in a checked-out clone
  (`.git/index` present) still stay held. Item `OPS_SEATS_READING_RESTORE_IMJA_SQKP`.

## LIMITS

- The 300 s deadline on each `git` call of `_ask_true_tip` is a hang guard; its danger and measurement are written
  beside `TRUE_TIP_S` in `scratch_reap.py`.

## PROOF

- 2026-12-03, the selftest: red on the base (the landed commit read "1 commit(s) on no remote"); red with the fetch
  lacking `--refmap=` (the mirror's ref moved); green on the fix.
- The real host, 2026-12-03 12:19 PM PST: this run's own clone against the real mirror (25 min behind GitHub) read "51
  commit(s) on no remote" by the mirror alone and none with `true_tip` (15.7 s, the fetch included); its three
  uncommitted files were still held, and the mirror's ref did not move.
- 2026-12-05 (PST), the shard twin: red on the base (the twin read "1 commit(s) on no remote"); red with the shard-line
  check planted away (the twin whose line main lacks read landed); green on the fix. The real host: the clone
  `/home/mandrake/rm/scratch/BENCH/direct-line` read "2 commit(s) on no remote" before and none after (8 s).
