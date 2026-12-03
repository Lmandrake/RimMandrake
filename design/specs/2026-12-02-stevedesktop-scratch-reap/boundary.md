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
## Reaper and deadman checks

- SteveDesktop's service does not set `SCRATCH_REAP_KEEP_UNLANDED`. An old clone with unique commits, stashes or local
  changes is bundled to `D:` and then deleted, as on Archmagi (`selftest_units_one_folder.py`). Kept, such clones of
  finished Codex jobs filled the work disk on 2026-12-02 (item
  `RIMMANDRAKE_GROW_STEVEDESKTOP_WORK_DISK_POOL_REFUSES_NEW_CLONES`). `selftest_scratch_reap.py` still checks that the
  setting, where a host sets it, keeps such a clone. The existing live-process checks and 24-hour age rule still apply. It also checks that the free-space reading
  uses the filesystem containing SteveDesktop's scratch clones.
- `selftest_scratch_reap_live_reading.py` checks that `last_ok_run.json` preserves the last successful apply
  record. Archmagi's `rm-deadman.timer` checks the host-qualified promise with a three-hour freshness limit.
  `selftest_deadman_check.py` checks that the deadman confirms deployment against SteveDesktop's runner checkout.
