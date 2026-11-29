# Polish: the change relation (no ticket; a record)

- `acceptance/guard_judge_certificate_accept.py` run without `--red-seen` reads 14/18 on origin/main before this change too (the pipeline runs it with `--red-seen`: 28/28).
- Pyrelands `P_mapgen_log` may be a whole-mod log check; its table text does not say, so it has no `"*"` declaration.
- build_match.py: "X is not deployed in <Mods>" is also the text when the folder is there and its hash could not be read (measured once in five readings, Pyrelands, 2026-11-24, ArchBig in use). The tick takes no act either way and reads again.
- rerun_relation.py (type-following start set, near `_cs_names` callers): a declared C# folder's `.cs` files join the start set only when they changed. risk: an anchored check that declares a folder would read untouched when a type that an unchanged file of the folder names changes (0 of 8 folder-declared live checks anchor, fresh read 2026-11-28); the fix changes which rows rerun, so it waits for a case.
