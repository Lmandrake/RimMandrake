# BOUNDARY: ./publish's whole-tree checks judge the tree that lands, Design Version 0.1.0

Code: `src/RimMandrake/Utils/publish.py` (`tree_checks`, `landing_rev`, `replay`, `rebase`, `died_on_enomem`).
Item: `RIMMANDRAKE_CHECK_PUBLISH_TREE_ON_REBASED_HEAD_NOT_STALE`, written 2026-11-22. A clone 19 commits behind origin had
`./publish` refused twice by `selftest_modledger_tree.py` for mod-ledger lines that origin had already restored; the
refusal named the ledger, and the real repair was `./sync`. Each promise has a test of its name in
`src/RimMandrake/Utils/selftest_publish_tree_checks.py`. This page covers only the parts named; the rest of the file
has no page.

Publish replays local commits before the polish, whole-tree and pipeline checks. A conflict or local merge
that stops replay refuses the publish with the local commits intact. The ordering is tested by
`src/RimMandrake/Utils/selftest_publish_conflict_first.py`. The same file tests that a publish whose own commit is not
in what landed (no commit in the landed range carries its message, and its named paths do not read as in it) refuses
and prints no PUBLISHED line: on 2026-12-02 a fresh reader switched a clone's branch while its publish waited for
checks, and publish printed PUBLISHED with origin's sha for a commit that never left the clone.

## ACCEPTS (the only inputs this is built for)

- **a-clone-with-a-commit-at-head.** A git work tree whose top is the repo top, with a commit at HEAD. A plain folder
  (a test fixture with no git) is judged where it stands, as before.
- **an-origin-that-may-be-ahead.** `origin/main` may hold commits HEAD lacks. Publish requires a successful fetch
  before the checks. Standalone whole-tree checks use the last tracking ref when a fetch fails.

## DOES NOT SURVIVE (not promised)

- **origin-moving-between-the-door-and-the-push.** The door judges the replay onto the origin it fetched. If origin
  moves again before the push, `land` replays onto the newer tip and nothing re-runs the checks. The window is the
  checks' own wall time (about 15-30 s).
- **the-pipeline-checks.** `pipeline_checks` still judges HEAD and excuses a red its merge base shares
  (`split_pre_existing`). The whole-tree checks have no such excuse, by the owner's card of 2026-11-12 ("refuses on
  red"); this page does not change that.

## PROMISES (each one is owed a test of the same name)

- **the-door-judges-the-tree-that-lands.** When HEAD is behind a fresh `origin/main`, the whole-tree checks run on a
  full checkout of HEAD's local commits replayed onto that origin (the same `replay` that `land` uses), and the
  output says so with origin's sha. When HEAD is on top of origin, they run on HEAD, as before.
- **the-landing-tree-sees-origin-main-as-landed.** In the throwaway checkout of the landing tree, `origin/main` is the
  landing commit, so a check that asks whether a cited sha is on origin/main (`selftest_modledger_tree.py`
  SHA_NOT_ON_BASE) sees every commit origin holds. A sha on no branch is still red.
- **a-red-origin-already-repaired-does-not-refuse.** A clone that branched while origin was red on a whole-tree check,
  and that publishes an unrelated path after origin repaired the check, lands: `publish` prints `PUBLISHED`.
- **a-red-the-commit-makes-is-refused-on-the-landing-tree.** A commit that turns a whole-tree check red is refused on the
  replayed tree, naming the check and its fix, and the commit is undone, whether the clone is behind origin or not.
- **a-red-origin-has-not-repaired-warns.** A comparable red on the landing tree and its origin base warns. A new red
  still refuses. See [Publish door selection boundary](../2026-12-01-publish-door-delta/boundary.md).
- **a-check-that-died-on-enomem-runs-again.** A check whose last output line is an `OSError: [Errno 12]` or `MemoryError`
  traceback measured nothing: it runs once more, alone, and the output says so. The second reading stands, so a red
  one, or a second out of memory, is refused. A check's own FAIL text that names the words is a red and runs once
  (`RIMMANDRAKE_RERUN_DOOR_CHECK_DEAD_ON_ENOMEM_NOT_RED`, a sound landing refused 2026-11-23).
- **the-published-line-names-the-runs-own-commit.** The `PUBLISHED <sha>` line and the `close with` line name the
  commit that landed this run's own commit. When the run's push landed it, that is the pushed replay. When origin held it
  already (another writer's batch landed it while this publish waited, and the replay dropped it), it is the commit in
  the landed range with its message and author, or the upstream twin that replay dropped it for, never origin's later
  tip. Measured failure: 2026-12-03 6:41 PM PST, a run whose commit landed as 0635b6ae77 in a batch was told
  `PUBLISHED a1aea42a60`, another run's ledger close, and `rimflow close` on that sha was refused
  (`RIMMANDRAKE_PRINT_PUBLISHED_SHA_OF_RUN_NOT_LATER_TIP`). Only when the run's commit is proven landed by its blobs
  alone, with no one commit to name, does the line name origin's tip.
- **a-flaky-red-warning-carries-its-reason.** The door's FLAKY, PRE-EXISTING RED and refusal lines name each FAIL line of a
  check's output (the first three) with the lines under it that are indented deeper (at most two, 300 characters each), so
  a red that is green on its re-run leaves its reason to read. `selftest_lease.py` prints `FAIL <case>` and the assertion's
  text on the next line, and the door kept only the first: the red of `t_claim_hides_the_item_and_the_view_shows_it_active`
  at the door of 3d0e552e67 (2026-11-28 11:25 PM PST) has no recorded cause, and 256 runs here under 30-40 CPU burners did not
  reproduce it (`RIMMANDRAKE_STEADY_LEASE_CLAIM_TEST_FLAKED_AT_PUBLISH_DOOR_TONIGHT`). In the pipeline comparison with the
  base, `red_signature` counts failed case names and keeps the full FAIL lines for the report. A new failed case, an extra
  occurrence, a new crash, or a changed exit code still refuses. A crash is compared with its long numbers and clock
  times (`12:27:25`) taken out, so one crash whose message carries the time it ran reads the same on both sides.
  `src/RimMandrake/Utils/selftest_publish_red_case_names.py` covers the comparison with changing load readings and clock
  times.
