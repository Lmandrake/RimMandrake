# Publish reads of the temporary control store

Code: `src/RimMandrake/rimflow/control.py`.

## ACCEPTS

Parallel check-slot readers sharing one process in a fresh job sandbox with no explicit `RM_CONTROL_DB`.
The existing control-store boundary covers live databases and stores supplied by callers.

## PROMISES

- **parallel-first-reads-see-seeded-control.** The first reader creates the temporary store and commits its schema and
  fixture settings before any concurrent reader uses it. All readers use the resulting store for the publish load gate.
