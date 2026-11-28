# Polish beside the red_dispatch rerun and live-build page

One line per finding. Nothing here is a ticket or owed. The next Work Bundle that changes the named file takes the line.

- `boundary.md` DOES NOT SURVIVE: not handled: a single run record that cannot be parsed. `detached_helper.all_records`
  skips it (no `unreadable` callback in `red_dispatch.mod_runs`), so a live mod run whose record is corrupt is not seen
  and its mod's red gets a fixer. The promise `unreadable-run-records-launch-nothing` holds for a folder (or the concept
  folders) that cannot be listed. Records are written by `os.replace`, so a corrupt one needs a disk or crash fault.
