# Whole waste read: def_index_build.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 139.
Read all 231 lines (9,377 bytes) at origin/main `672a8507ce8bdf3fdcf9906618ed33981b2bf836` on 2026-12-16.
Source SHA256 before the change: `c88afd53e1600bbee5d7c3cef55a6dbc7f2b48cb85e9b3eac8c82ab26a05d0aa`; after the
docstring change: `2fb239324c60b1998bdf90a53eb818153cd917ac4d9e4bf293870dada0bae501`.

## Before the read

The older review records are `infrastructure/state/code_review/flags/BENCH.jsonl` (flag 2026-12-04, the queue's
`old_read`) and a clean record in `OUTSIDE_REVIEWER.jsonl` dated 2026-12-05 on this file's pipeline_files entry.
Both dates are before 2026-12-11, and no reads/ report covers this file, so the read was owed. The newest source
commit is `f0fe6e01b7` (2026-12-04, the loader version follows RimWorldReferenceVersion).

## Callers

- **Recurring path (timer and launch):** the queue's chain is `rm-clone-return.timer` -> `detached_helper.py` ->
  `ticket_preflight.py` -> `game_defs.py` -> this file. Only `file_defs` is reached on that path:
  `game_defs.read_ours` imports this module and calls `file_defs` once per Defs/Patches XML file of `src/`.
- **By hand only:** `build`, `main`, `capture_rows`, `stream_defs`, `mod_folders`, `load_folders`, `xml_rows`. These
  build the committed index `infrastructure/state/dumps/def_index/full_list_defs.tsv.gz` on Archmagi from the captures
  and the mod folders. No timer, hook or script calls `main` or `build` (a repo grep found only `selftest_game_defs.py`).
- Tests: `selftest_game_defs.py` (`t_index_keeps_capture_package_ids` runs `build`),
  `selftest_loader_version_follows_reference.py` (reads `GAME_VERSION`).

## Measured findings

All timings are from this Mac's clone with the real `src/` tree.

- **`file_defs` on the recurring path: no waste.** One `game_defs.read_ours(SRC)` took 2.23 s and made 2,944 calls to
  `file_defs`, one for each XML file (a call count, monkeypatched). cProfile: `file_defs` is 1.30 s of 1.68 s, and of
  that, `ElementTree.parse` is 1.14 s (0.76 s in the C parser, 0.27 s in file opens). Each file is opened and parsed
  once. The regex fallback (a second read of the file) runs only on a ParseError, and 0 of the 2,944 files fail to parse
  today. The per-element `findtext` walk is 0.12 s self time. The repeated walks of the source are a caller choice
  in `game_defs.ask` / `ticket_preflight`, already listed at position 20 and in
  `reads/src__RimMandrake__Utils__game_defs.py.md`; they are not this file's work.
- **The docstring promises a run route that fails. Stale requirement, fixed (text only).** Line 3 said "Stdlib only, one
  file, so it runs where the sources are (Archmagi) by `ssh ... python3 - < it`". Commit `f0fe6e01b7` added
  `import game_version` (line 29), which reads `src/Directory.Build.props`. Measured: `python3 - < def_index_build.py`
  from `/tmp` stops with `ModuleNotFoundError: No module named 'game_version'` at line 29. No caller in the repo uses
  the stdin route (grep for `def_index_build` in `.md`, `.sh` and `.py` found none), so the code is right and the
  promise is wrong. The docstring now says: run it from a clone on Archmagi; it imports game_version.py, so the stdin
  route fails. No behaviour changed.

## Checked and found no finding

- `stream_defs` reads each capture JSON once in 4 MiB chunks and trims the buffer after each chunk's worth of records.
  It holds one chunk plus one record, not the whole 330 MB ThingDef.json. It is hand-run only, so even a cost here is polish.
- `build` reads each capture once (`capture_rows`, then `capture_mods` reads only `manifest.json`), and each wanted
  mod folder once. `norm` duplicates `game_defs._norm` byte for byte. Both are three-line pure functions that give the
  same answer for every input, so they are not two deciders that can disagree. Importing one from the other would
  couple the hand-run builder to the accessor, so this is polish only.
- Dead code: every function is reached from `build`/`main` or from `game_defs.read_ours`. `list_sha` writes the
  header line `full_list_sha`, and `game_defs` reads the header. The import of `re` and the `NAME` regex serve the
  ParseError fallback.
- Growth: the file appends to nothing. `--out` is rewritten whole.

## Tests

Before and after the change: `python3 src/RimMandrake/Utils/selftest_game_defs.py` PASS 49 checks, 0 failures;
`python3 src/RimMandrake/Utils/selftest_loader_version_follows_reference.py` PASS, 0 failed. The change is a docstring
fix, so it has no new test.

## NOT READ

- The cost of a real `build` on Archmagi (the 330 MB captures and the full-list mod folders are not on this Mac): COULD NOT LOOK.
  It is hand-run, so any finding there would be polish.
- How often the timer path runs each day (enabled timers, launches with a `def:` line): NOT MEASURED; this Mac has no systemd.
- The Windows python.exe cost over the WSL share (game_defs says about 25 s per walk): COULD NOT LOOK here.
