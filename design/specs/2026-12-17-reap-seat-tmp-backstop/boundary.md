# BOUNDARY: the scratch reap's /tmp backstop also sweeps each seat TMPDIR, Design Version 0.1.0

Code: `SEAT_TMP_IDLE_H`, `seat_tmp_roots`, `seat_tmp_idle_s`, the `root`/`idle_s` arguments of `sweep_tmp`, and its
seat loop in `run` in `src/RimMandrake/Utils/scratch_reap.py`. Line: `RIMMANDRAKE_CENSUS_WHAT_HOLDS_THE_ARCHMAGI_ROOT_DISK_FLAG`,
written Thu 2026-12-17. Each promise has a test of its name in `src/RimMandrake/Utils/selftest_scratch_reap_seat_tmp.py`.

## Why

On 2026-12-17 `~/.seat-tmp/BENCH` held 21 GB of the Archmagi root disk. 58,704 of its top-level dirs, 16.4 GB, held no
repo, and nothing inside them had changed for more than 7 days. They are test and tool temp dirs (`rl_live_*`,
`owner_hold_*`, `tmp.*`, `compose_*`). The scratch reap judged only clones, session dirs and empty entries there.
The `systemd-tmpfiles` rule `claude-seat-tmp.conf` was to age these out after 3 days. It never did, because its age
counts atime, and every walk of the tree (the hourly reap included) keeps atime fresh.

## The design

- Each `~/.seat-tmp/<SEAT>` dir is a root of the same sweep as `/tmp` (`sweep_tmp`), with the same holds: a process
  that uses, names or listens under an entry, a mount, a borrower, a git repo or a save inside, or an unreadable walk
  keeps the entry. `TMP_PROTECTED` keeps `claude-<uid>` (the session tree, which the session judgment owns), and the
  fixture list keeps `selftest_` and runner dirs (the fixture sweep owns them).
- The idle line is `SEAT_TMP_IDLE_H`, 72 h, not the `/tmp` line of 6 h, and disk pressure does not shorten it.
- Nothing is archived. TMPDIR is temp by declaration. A repo or a save in it goes to the clone judgment, bundle first.
- The run records the sweep as `seat_tmp` in `last_run.json`, the rows in `tmp_runs.jsonl` and the manifest, as
  `kind: seat-tmp`. The record counts the roots and does not name each one: the first apply run saw 2,087 seat dirs,
  and their names made `last_run.json` 180 KB. Errors are kept once each, at most 20.

## The danger the limits guard

- **SEAT_TMP_IDLE_H = 72 h.** It guards a paused run's TMPDIR that no process holds while the run is paused. The
  evidence is the 3-day age that `claude-seat-tmp.conf` set for this folder on 2026-10-08. No run of ours is known to
  pause for longer.

## ACCEPTS (the only inputs this is built for)

- **a-reap-root-named-seat-tmp.** A reap root named `.seat-tmp`, or `seat-tmp` (Guardian's `~/rmbig/seat-tmp`, the
  `SEAT_TMP_ROOT` of `testcentre_env.sh`), with seat dirs under it.

## DOES NOT SURVIVE (not promised)

- **notes-left-in-tmpdir.** A file that an agent writes to its TMPDIR, does not change for 72 h and later expects to
  read is removed with no archive.

## PROMISES (each one is owed a test of the same name)

- **the-line-is-72-hours.** The seat idle line is 72 h unless `SCRATCH_REAP_SEAT_TMP_IDLE_HOURS` names another.
- **a-seat-root-is-swept.** `seat_tmp_roots` lists each `<SEAT>` dir under a `.seat-tmp` or `seat-tmp` root, and nothing under
  another root.
- **an-idle-loose-entry-goes.** A loose dir or file in which nothing changed for the line is a `seat-tmp` row, and the
  apply run removes it.
- **the-session-tree-and-fixtures-stay.** `claude-<uid>` and a `selftest_` dir are skipped.
- **work-and-held-entries-stay.** A clone and a save are work, a dir a process works in is held, and a dir with a fresh
  file inside is young. All of them stay.
- **the-run-records-the-seat-sweep.** `last_run.json` counts the roots, names up to 20 roots that lost entries, and
  counts the removals, and the manifest lists them.

## Offline simulation: yes

A fixture `.seat-tmp` root with a short idle line drives the whole sweep, and the reap's `/proc` scan is narrowed to the
test's own processes. No live state is needed.
