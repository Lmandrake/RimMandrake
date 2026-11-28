# Polish beside `design/specs/2026-11-27-check-tree-owner/boundary.md`

- `src/RimMandrake/Utils/scratch_reap.py`: the comment on `CHECK_TREE` says these are the prefixes used "before 2026-11-27"; the regex also matches trees that `own_dir` makes today (harmless: a marked tree is held by `owner_alive` before any age rule).
- `src/RimMandrake/Utils/selftest_own_dirs.py` `own_dir_for_run` cleans up with `atexit`; a child made by `os.fork` that exits normally would remove its parent's live tree. not handled: no importer forks (searched 2026-11-28).
