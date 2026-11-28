# Polish: the change relation (no ticket; a record)

- `acceptance/guard_judge_certificate_accept.py` run without `--red-seen` reads 14/18 on origin/main before this change too (the pipeline runs it with `--red-seen`: 28/28).
- Pyrelands `P_mapgen_log` may be a whole-mod log check; its table text does not say, so it has no `"*"` declaration.
- build_match.py: "X is not deployed in <Mods>" is also the text when the folder is there and its hash could not be read (measured once in five readings, Pyrelands, 2026-11-24, ArchBig in use). The tick takes no act either way and reads again.
- `boundary.md` DOES NOT SURVIVE: not handled: a `.srchash` with no `# project:` line; `_cs_own` then counts every `.cs` file as shipped (all 74 `.srchash` files had the line on 2026-11-28).
- rerun_relation.py (type-following start set, near `_cs_names` callers): a declared C# folder's `.cs` files join the start set only when they changed, so an anchored check that declares a folder does not follow the types its unchanged files name. 0 of 8 folder-declared live checks anchor (fresh read, 2026-11-28).
- rerun_relation.py: `listed` reads false for a declared C# folder, while ACCEPTS says a folder covers its files; the page does not say whether a folder "lists C# files" for declared-exercises-bound-the-types-named. No case found where the answer differs.
- `boundary.md` DOES NOT SURVIVE: not handled: a declared C# file that does not read makes `_cs_names` return anchored=False, so a listed check skips a changed file it reaches by type name (0 of 2484 mod `.cs` files failed to read, 2026-11-28).
- rerun_relation.py `_declared_exercises`: `NONE in` matches the raw string while `declared()` cleans first, so `"none (prose)"` would read two ways. Nothing produces one (the only `none` in any `exercises.json` is bare).
- rerun_relation.py: a read served from the per-blob cache is not put in the shared store, so a second relation that reads the same content at another commit reads git again (speed only).
