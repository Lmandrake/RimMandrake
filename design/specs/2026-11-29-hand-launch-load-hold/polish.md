# Polish beside design/specs/2026-11-29-hand-launch-load-hold/boundary.md

- `selftest_detached_load_hold.py` says its loads follow `list_dispatch.json`; that file is gone, and the line in the
  test comes from the frozen settings fixture (`steering_numbers.seed.json`), copied by hand as `PER = 1.0`.
