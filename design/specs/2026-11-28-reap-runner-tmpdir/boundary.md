# BOUNDARY: a test runner's TMPDIR under ~/.seat-tmp is the scratch reap's fixture sweep's whole, Design Version 0.1.0

Code: `RUNNER_TMP`, `runner_named`, `in_runner_dir`, `fixture_dirs`, `handed_over` and `candidates` in
`src/RimMandrake/Utils/scratch_reap.py`. Item: `LIVE_RESTORE_RM_SCRATCH_REAP`, written Sat 2026-11-28. Each promise has
a test of its name in `src/RimMandrake/Utils/selftest_scratch_reap_runner_tmp.py`.

## Why

On Archmagi the `rm-scratch-reap.service` run of 10:02 AM PST 2026-11-28 took 5,534 s (apply 4,430 s), and
`last_run.json` was 7,489 s old at 11:18 AM, past the 2 h line of three live promises. The apply time went to 135
ARCHIVE rows. Each row was a 28 KB git repo that `selftest_scene_library.py` left (before cf0f3c91d0) inside a
`store_write_census.py` test TMPDIR (`census_tmp_*`), at up to 295 s a row. 321 more stood under
`~/.seat-tmp/BENCH/census_tmp_*`. The census sets `TMPDIR=census_tmp_*` for the one selftest that it runs, as
`run_selftests.py` sets `selftest_run_*`, so all that is inside is that selftest's scratch. The census removes the dir
when the test ends; a killed census strands it.

## The design

- Under `~/.seat-tmp/<SEAT>/`, a `census_tmp_` dir is a fixture dir, as a `selftest_` dir and a check tree already are.
  The fixture sweep removes it whole when it is a day untouched and nothing uses, mounts or borrows from it.
- A clone inside such a runner-named dir is not a clone row. As a clone row each repo took a re-judgment, a bundle, a
  restore test and two `/proc` scans; the fixture sweep removes the dir in one `rmtree`.
- In `/tmp` the names prove nothing (anyone can pick them), so a repo inside still goes to the clone judgment.

## The danger the limits guard

- **No new limit.** The fixture sweep keeps its 24 h `FIXTURE_TTL_S` and its deadline.

## ACCEPTS (the only inputs this is built for)

- **a-reap-root-named-seat-tmp.** A reap root named `.seat-tmp`, with seat dirs under it.

## DOES NOT SURVIVE (not promised)

- **work-put-in-a-runner-dir-by-hand.** A repo of real work that someone puts in `~/.seat-tmp/<SEAT>/census_tmp_*` or
  `selftest_*` is removed with the dir a day after it was last touched, with no bundle. Nothing of ours does this.

## PROMISES (each one is owed a test of the same name)

- **a-census-tmpdir-is-a-fixture-dir.** A `census_tmp_` dir under `~/.seat-tmp/<SEAT>` is listed by `fixture_dirs`, and
  `handed_over` leaves it and a `selftest_run_` dir to the fixture sweep.
- **a-runner-tmpdir-holds-no-clone-row.** `candidates` lists no clone inside a runner-named dir there.
- **the-fixture-sweep-removes-a-runner-tmpdir.** A day untouched and unused, the sweep removes it whole.
- **a-clone-outside-a-runner-dir-stays-a-clone-row.** A clone beside the runner dirs is still a clone candidate.
- **a-runner-name-in-tmp-proves-nothing.** A `census_tmp_` dir in `/tmp` that holds a repo is handed to the clone
  judgment.
