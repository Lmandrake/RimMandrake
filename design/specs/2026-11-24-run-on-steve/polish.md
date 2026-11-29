# Polish beside design/specs/2026-11-24-run-on-steve/boundary.md

- `src/RimMandrake/rimflow/run_host.py` `relay_ends`: not handled: it matches a seen unit by substring (`u in ln`), so a unit name that is a prefix of another unit name in the log is skipped. One line for DOES NOT SURVIVE (fresh read of 2026-11-29).
