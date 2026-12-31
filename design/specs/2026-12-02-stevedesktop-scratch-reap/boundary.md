# SteveDesktop scratch expiry

Code: `infrastructure/stevedesktop/bootstrap_wsl.sh`, `src/RimMandrake/Utils/ops_clocks.py`, and
`src/RimMandrake/Utils/systemd/stevedesktop/rm-scratch-reap.service.d/90-stevedesktop.conf`.

The hourly `rm-scratch-reap.timer` uses the shared timer text. SteveDesktop's service reads the runner checkout,
judges clones on the `~/rm` work disk, and writes archive receipts on the mounted `D:` volume. The 12 GB
pool floor also selects the reaper's largest-first order under pressure. On 2026-12-01 the work disk fell to
9.4 GB free and two jobs queued for 30 minutes. The hand-run reaper found the archive directory absent.

## PROMISES

- **stevedesktop-installs-the-shared-timer-and-its-own-service-settings.** `ops_clocks.py install rm-scratch-reap`
  on SteveDesktop adds the repository's host drop-in. Archmagi uses the base service as before. SteveDesktop's
  WSL bootstrap calls the installer once the runner checkout and user manager are available.
- **the-old-seat-temp-is-swept.** `~/.seat-tmp` is a root beside `~/rmbig/seat-tmp`, so the seat TMPDIR backstop and the
  fixture sweep age it as on Archmagi. Evidence: 17,813 entries stood there on 2026-12-31, the newest of `BENCH` from
  12-23; the borrower walk took 57 minutes of one run, 84% to 96% of samples in that folder, and the runs ran back to back.
- **an-idle-hansolo-clone-expires.** The roots hold `~/rmbig/runs/hansolo_idle_clones`, where a HanSolo clone that nobody works in is
  put, and `~/hansolo` is the last mirror, so a commit is proved pushed against HanSolo's own `main`. A commit on another branch only is
  bundled to `D:` first. Every check stays (24 hours, borrowers, live processes, mentions). `~/rmbig/runs` is no root: `runs/clones` is
  the live pool. Evidence: 51 GB of such clones stood there when `~/rmbig` read 0 MB free on 2026-12-27.
  The lander clones are named in `SCRATCH_REAP_CLONES` by one pattern, `~/rmbig/hansolo/lander-?`, for their folder holds the live runs.
  Evidence: `lander-g` came an hour after `lander-a` to `lander-f` were named one by one; the seven held 71 GB on 2026-12-28.
## Reaper and deadman checks

- `SCRATCH_REAP_CLONES` names single clones that stand beside live work, in a folder that can be no root.
  Each is judged as any clone; one beside it that nobody named is not (`selftest_scratch_reap_named_clone.py`).
  A last part with `*`, `?` or `[` names a family: each clone it matches when the reaper runs is judged so.
- `ops_watch.py` reads the free room of `~/rmbig` in its one ssh to Guardian
  (`steve.work_disk_free_gb`) and tells the Conductor's log under 25 GB: the free room fell 5.7 GB an hour for 9 hours before
  2026-12-27 4:26 AM PST, and 20.9 GB in the worst hour. No number reads UNMEASURED, never 0 (`selftest_ops_watch.py`).
- SteveDesktop's service does not set `SCRATCH_REAP_KEEP_UNLANDED`. An old clone with unique commits, stashes or local
  changes is bundled to `D:` and then deleted, as on Archmagi (`selftest_units_one_folder.py`). Kept, such clones of
  finished Codex jobs filled the work disk on 2026-12-02 (item
  `RIMMANDRAKE_GROW_STEVEDESKTOP_WORK_DISK_POOL_REFUSES_NEW_CLONES`). `selftest_scratch_reap.py` still checks that the
  setting, where a host sets it, keeps such a clone. The existing live-process checks and 24-hour age rule still apply. It also checks that the free-space reading
  uses the filesystem containing SteveDesktop's scratch clones.
- `selftest_scratch_reap_live_reading.py` checks that `last_ok_run.json` preserves the last successful apply
  record. Archmagi's `rm-deadman.timer` checks the host-qualified promise with a three-hour freshness limit.
  `selftest_deadman_check.py` checks that the deadman confirms deployment against SteveDesktop's runner checkout.
