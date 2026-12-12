# Polish: publish-sparse-paths

- `design/specs/2026-12-12-publish-sparse-paths/boundary.md`: split the prose paragraph under `## PROMISES` into explicit `## ACCEPTS`, `## DOES NOT SURVIVE`, and `## LIMITS` sections.
- `src/RimMandrake/Utils/selftest_publish_sparse_paths.py`: remove unused `import os` (line 3) and use the default temp root instead of creating `~/.cache/publish-selftest`.
