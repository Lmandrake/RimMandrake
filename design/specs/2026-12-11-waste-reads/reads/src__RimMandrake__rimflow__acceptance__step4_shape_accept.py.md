# waste read 346 (light): src/RimMandrake/rimflow/acceptance/step4_shape_accept.py

- source sha256: `f7559435b364f8f43370ca4b8d4cda34a3dc1810ff06ed45592eb5c8ea2f08eb`
- origin/main sha at read: `2d79e081d63622c6833adf92da38f00e160a0ce6`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller:
  checked `.claude/settings.json` (no hook), `src/RimMandrake/Utils/systemd`
  (no reference), and `infrastructure/*/` for a timer/service entry — none
  found. The only callers are offline: `selftest_list_shape.py` (writes this
  path into a generated boundary doc, does not invoke it), `list_shape_mutants.py`
  (runs it as a subprocess for the mutation-testing offline check), and the
  pipeline_tests.d door/nightly registration files. Each of these is itself an
  acceptance/selftest script, not a timer, landing, or launch path.

## findings

- No dead code. All 12 checks in the file exercise distinct branches of
  `list_shape.py` (`needs_shape_run`, `shaped`, `ROUTES`); `part()`'s default
  args are each overridden by at least one call site; `R_OK` is used by two
  checks. `H.load`/`H.check`/`H.done` are the harness contract, all used.
  Nothing to fix.

## tests

- Ran the file directly: `PASS 12/12`, rc 0 (unchanged — no edit made).

NOT READ: nothing else; this file's only job is this acceptance test.
