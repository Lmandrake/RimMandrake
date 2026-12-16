# Whole waste read: small_list.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 87.
Read all 413 lines (19,559 bytes) at origin/main `01bd22f8b4e72d17b693f9461dc152ce9dab2595` on 2026-12-16
(source unchanged at origin/main `0c6538a796f7f820ecc4c19e49c2ea0deeddd8dd`, rechecked before landing).
Source SHA256: `ed6710e0a08e76329bc13444a1ccd5deb1310fa7bfe7cbdcab119076a977476d`; newest source commit `ff34ace4e1`.
Detached waste worker w3 on the Work Desktop (macOS).

## Before the read

The newest clean records are `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` cleanCount 3 and 4,
dated 2026-12-05, which is before the 2026-12-11 rule date. They do not settle this read. The flag at
`infrastructure/state/code_review/flags/BENCH.jsonl` (2026-12-06, an unknown XML encoding is COULD NOT LOOK)
remains debt. This read neither clears that flag nor declares the file CLEAN.

## Callers

- **Recurring (timer chain, static):** `rm-clone-return.timer` → `detached_helper.py` → `brief_commands.py` →
  `maturation.py`. The only recurring entry into this module is `maturation.walk_small_list_why`
  (`src/RimMandrake/rimflow/maturation.py:6649`), called once per in-game visit's exit check at
  `maturation.py:7205`. That call runs `list_faults` and then `walk_save_why`. Whether the timer reaches that
  branch on each firing was not measured.
- **Launch/build path:** `build_match.py:1080-1104` (`mod_list_relation`, `mod_dir`, `load_spec`) and
  `walk_stage.py:976,1789` (`load_spec`, `spec_path`).
- **Live-test code:** `LeaningScrub/persistence_protocol.py:93` and `LeaningScrub/prior_save_acquisition.py:261`
  (`walk_save_why` with no `installed`, which means one `scan()` per call).
- **By hand:** the CLI (`check`, `show`, `check-joint`), which builder briefs name (`maturation.py:2927,9234`).
  No timer, service or hook runs the CLI: searched `src/RimMandrake/Utils/systemd/`, `infrastructure/*/`,
  `.claude/` and `publish_tree_checks.json` for `small_list.py check|show`, with no hits.

## Measurements (Work Desktop, macOS; `MB.scan` stubbed to `{}`, since the install folders are absent here)

Counted by wrapping `modset_builder.read_about`, `small_list.resolve` and `small_list.load_spec`. There are 136
`src/*/*/About/About.xml` files and 10 mods with a `small_list.json`.

- **Exit path (`list_faults` + `walk_save_why`, the recurring caller):** 136 `read_about` parses
  (one `with_our_names`), 2 `resolve`, 3 `load_spec`. That is 0.11 s. `walk_save_why` received an `installed`
  map from no caller and calls `scan()` again, while `list_faults` had already called `scan()`.
  `modset_builder.scan(keep=True)` returns the kept map within `SCAN_KEEP_S` (1500 s), so the second scan is a
  copy of the map and does not read the files again. On this Mac the real scan is COULD NOT LOOK
  (the `C:\Program Files (x86)\Steam` folders are absent).
- **`check` over all mods (CLI, by hand):** 2,720 `read_about` parses = 136 files × 20 `with_our_names` calls
  (twice per mod: once in `check`, again in `main` to count `tl` for the summary line). There are 20 `resolve`
  and 20 `load_spec` calls for 10 mods. Wall time is 0.35 s. `check-joint` of 2 mods makes 272 parses
  (two `with_our_names`) and re-resolves each mod's tier.
- **`mod_needs` per mod:** 0.004–0.335 s (DirectSun, the slowest). It runs once per mod per run.

## Findings

- **Repeated `with_our_names` and `resolve` in `main` (`wasteful`, polish).** `main` calls
  `with_our_names(installed, REPO)` once per mod, although the answer cannot change within one run. It also
  repeats `check`'s `resolve` only to print the count, so one run parses 20× the repo's About.xml files where 1×
  would answer. The cost is 0.35 s on a by-hand CLI that no timer runs, so this is polish by
  `code_review.md` §Waste and rot ("Waste in a tool that a person runs by hand ... is polish"). Not fixed.
- **Second `scan()` in the exit path (`wasteful`, listed, not significant).** `walk_small_list_why` calls
  `list_faults` (one scan) and then `walk_save_why` with no `installed` (a second scan). The kept scan of
  `modset_builder` serves the second scan from memory as a dict copy, so no file is read twice. The cost of the
  copy on the full workshop map (1,268 About.xml, `modset_builder.py` comment of 2026-11-28) was COULD NOT LOOK
  here, because there is no install folder on macOS. A fix would change `list_faults`'s signature and
  `maturation.py`, which is outside this file. Listed with the smallest change: return the scan from
  `list_faults`, or let `walk_small_list_why` pass `installed=`.
- **Three-try loop in `scan()` (`stale-requirement` candidate, listed, not fixed).** The loop at line 185 was added
  in `1402085ac3` (2026-11-24 09:05 PST) for "a drvfs read [that] can fail once for want of memory". Seven
  minutes later, `340dade85e` (`RIMMANDRAKE_RETRY_ABOUT_READ_ON_ENOMEM_BIOTECH_READ_MISSING`) moved ENOMEM
  handling into `modset_builder._wait_out_enomem`, which waits 0.5–8 s and then raises `AboutUnreadable`.
  `small_list.scan` already maps `AboutUnreadable` to COULD NOT LOOK. So the outer loop now repeats only
  for a "could not parse" line, which is a ParseError or another non-ENOMEM failure. Measured: a stubbed scan
  that always prints "could not parse" is called 3 times before COULD NOT LOOK. On a real install that is up to
  3 full workshop scans, and each one is a fresh read, because a scan that met a parse failure is not kept.
  The loop is still a promise on the page (`design/specs/2026-11-24-full-list-walk-not-per-mod/boundary.md`
  "an-about-that-fails-once-is-read-again") with a passing test, and a fail-once non-ENOMEM read on drvfs is not
  proven absent. Deleting the loop changes a page promise, so it is not a small fix; it is not made here.
  It applies only on a failure path, not ordinary operation.
- **Dead code: none found.** Every function has a caller: the module CLI or another module (counted with grep
  over `src/`; `full_list`, `joint_tier` and `mods_with_lists` are reached through `main`/`check_joint`/`list_faults`).
- **Two deciders: none found.** `walk_save_why` and `check_joint` both call `resolve`/`modset_builder`; neither
  re-derives a tier.
- **Growth with no bound: none.** The module writes no file (grep for writes: 0).

## Tests

Before and after (no code changed): `python3 src/RimMandrake/rimflow/selftest_walk_small_list.py` 0 of 55
checks failed, exit 0; `python3 src/RimMandrake/rimflow/selftest_joint_walk.py` 16 of 16 promises pass, exit 0.

## NOT READ

- The cost of a real `modset_builder.scan` and the cost of copying its kept map: COULD NOT LOOK on macOS (no
  RimWorld Data or Workshop folder; `scan()` refuses at once with "install folder not reachable").
- How often the timer chain actually reaches `walk_small_list_why`: not measured (no systemd here).
- `modset_builder.py`, `biomes_compose.py` and `mod_built.py` internals beyond the functions this file calls.
- Outside waste and rot: About.xml dependencies are read from `modDependenciesByVersion/v1.6` only, while the game
  is 1.7. 0 of the 136 repo About.xml files use `modDependenciesByVersion`, so this has no effect today.
  This is a correctness note and is not judged here.
