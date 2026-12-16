# waste read 300 (light): src/RimMandrake/rimflow/selftest_kind_bundles.py

- source sha256: `09251d4b217a5721cf89f7b7ddf4c795222de026f57a8901d32824ef87ea97db`
- origin/main sha at read: `a5df4492aa94bff616dc3a3a37dd673985daa720`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: grepped the whole repo (`.py/.md/.json/.yaml/.yml/.sh`) for `selftest_kind_bundles`, and separately `src/RimMandrake/Utils/systemd` and `infrastructure/*/`. Every hit is a test-registration record (`pipeline_tests.d/tests/...json`, `pipeline_tests.d/pipeline_files/...json`, `boundary_pages.d/2026-12-02-bundle-options.boundary.md.json`, `door_tests.json`, `nightly.json`, `observed/kind_bundles_2026-12-02.md`, `outside_reviewer_log.md`), not a Python `import`. This is the normal pattern for `selftest_*.py`: the pipeline test runner execs it as a subprocess via the registration files; no module imports it.

## Findings

- No dead code found. Checked every import (`argparse`, `json`, `os`, `SimpleNamespace`, `TemporaryDirectory`, `patch`, `bundle_replay`, `kind_bundles`, `list_dispatch`, `work_bundle`, `control`, `control_settings`) — all used.
- Checked every helper's parameters (`art`, `installs`, `tweak`, `config`, `bundles`, `sizes`, `planted_config`) and every local in the 8 test functions and `main()` — all read somewhere in their own function.
- `--plant-wrong-cap` CLI flag: used by `observed/kind_bundles_2026-12-02.md`'s documented command; not dead.
- Polish, not fixed: none noted — file is small and already tight.

## Tests

`python3 src/RimMandrake/rimflow/selftest_kind_bundles.py`: 8 PASS, 0 FAIL, rc 0. Unchanged (no code changed).

NOT READ: deeper cross-check of `kind_tick`/`art_class`/`load_cfg`/`Openings`/`kind_facts`/`sample_kind`/`sample_totals`/`record_sample`/`control.init`/`control_settings.seed_fixture_store` bodies in their home modules (confirmed signatures only, not full logic) — out of scope for a light waste-and-rot pass on this file alone.
