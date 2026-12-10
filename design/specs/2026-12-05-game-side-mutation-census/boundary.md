# BOUNDARY: the game-side mutation census on the Offline build card (mutation_census.py; report_cards.py `show`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/mutation_census.py` (new), `src/RimMandrake/rimflow/report_cards.py` (its `main`, the
`show` text only), `src/RimMandrake/rimflow/roles/builder.md` (the block "The census beside the build"). Tests of the
same names: `src/RimMandrake/rimflow/selftest_mutation_census.py`. Item:
`RIMMANDRAKE_NAME_GAME_SIDE_FILES_NO_OFFLINE_TEST_CATCHES_TEN_FAULTS_GREEN`.

The failure (2026-12-04 and 2026-12-05): 10 faults planted in Ignition's `Source/Game/*.cs` left every offline test
green, and one of them (P2) brings back the real smoke fault that reached the owner's look
(`design/specs/2026-12-05-in-game-acceptance-grill/mutation.md`, root.md Part B1). The offline tests of a mod can reach
its kernels and never run its game-side code. Nothing named that seam before the live pass.

The question: which game-side C# files of a mod can hold a fault that no offline test of the mod turns red?

## What the census does

- **Game-side file.** A `.cs` file under the mod's `Source/` (any depth) that names the game: a `using Verse`,
  `using RimWorld`, `using UnityEngine` or `using HarmonyLib` line. Files under a folder named `SelfTest`, `Tests`,
  `Generated`, `bin` or `obj` are not game-side: a test is not the shipped code, and a generated file is checked by
  its generator.
- **The offline commands.** Each distinct `command` of a row of `design/concepts/<Mod>/version/test_table.json` whose
  `kind` is `offline`, and `python3 <file>` for such a row with a `.py` file and no command. A command `C --only X`
  is dropped when `C` itself is in the list: it runs a part of `C`.
- **The copy.** The census never writes the clone. It copies the tracked and untracked (not ignored) files, except
  media, of these roots into one scratch folder under the agent storage root (`scratch/mutation_census`; `--scratch`
  names another): the mod's folder,
  `src/RimMandrake/Utils`, `design/concepts/<Mod>`, the folder of each path that an offline row's `reads`, `file` or
  `command` names, each `--with` root, and the files at the top of the repo. Media is linked to the clone's file.
  The copy is a git repository at the clone's HEAD that reads the clone's objects through an alternates file, so a
  test's `git show <rev>:<path>` and `git rev-parse --show-toplevel` answer as in the clone, and no git write reaches
  the clone. Each command runs there, with `GIT_CEILING_DIRECTORIES` at the copy's parent and `WINBUILD_ROOT` set to
  a folder of the copy, so a run shares no build stage with another run, and winbuild builds in place in the `/mnt/`
  tree (Archmagi 2026-12-10: a FlowWorks stock run took 8-12 s from a copy on D: and about 80 s from an ext4 tree,
  which rsyncs its stage onto D: each run). The census removes the copy when it ends, and when SIGTERM stops it.
- **The baseline.** Each command runs once on the unplanted copy and keeps its exit code and its `FAIL` labels (a line
  that starts with `FAIL` or `ERROR`, up to its first colon that ends a word, with an `(rc=N)` dropped; unittest's
  `FAIL: test_x (mod.Case)` is kept whole).
- **A blind baseline stops the census.** A command whose baseline is red with no `FAIL` label, or did not exit, is
  blind: every plant it would read can only read COULD NOT LOOK, so no file can read UNGUARDED. The census then plants
  nothing and returns COULD NOT LOOK, naming each blind command with its exit and last line, and writes no record.
- **A plant.** By default one plant for each game-side file: up to `--sites` (default 3) operator flips spread evenly
  over the file's code (`==`/`!=`, `<=`/`>`, `>=`/`<`, `&&`/`||`, `true`/`false`; never in a comment, a string, a
  character, a preprocessor line or an `operator` declaration). With `--faults`, each given patch is one plant
  instead (the grill's `mutation_faults/*.diff`).
- **The reading of a plant.** The commands run in order of their baseline time, and stop at the first that reads red.
  A plant timeout reads RED before baseline exit and label comparison. For a run that finishes, a command whose
  baseline is green reads red on a non-zero exit. A command whose baseline is red reads red on a new `FAIL` label.
  With no baseline labels, the finished run is blind. A red whose output holds a C# compile error (`error CS`) on
  the planted file reads INVALID: the plant did not compile, so it is no behaviour catch.
- **The verdict of a file.** UNGUARDED when every plant in it SURVIVED (each command looked, none read red); GUARDED
  when a plant in it read RED; COULD NOT LOOK or INVALID otherwise. The census names the UNGUARDED files.
- **The record.** `run --write` writes `design/concepts/<Mod>/version/mutation_census.json`: the revision, the time,
  the commands with their baselines, each plant with its sites and reading, and the named files.
- **The card.** `report_cards.py show <Mod>` prints one `game-side census:` line under the Offline build card: the
  named files, the counts, the record's revision, and whether the mod's `Source/` or test table changed since. The
  line lists; it refuses nothing and moves no card state.

## Measured on Ignition (SteveDesktop, 2026-12-05, at 548d10e84a)

- `run Ignition --faults` with the grill's P2, P5, P6, W3, W4, W6, F3, F5, H1, H3: all 10 SURVIVED; the census names
  `Game/Air.cs`, `Game/Fire.cs`, `Game/FireWeather.cs`, `Game/HeatAshSky.cs`, `Game/Wind.cs` (about 2 minutes a plant).
- `run Ignition --write` (3 sites a file): 20 of 25 game-side files UNGUARDED; 4 GUARDED (`DunesAdapter.cs`,
  `RM_GameIgnitionMap.cs`, `SmokeReadout.cs`, `RM_IgnitionSettings.cs`, each by a stub compile or the static
  validation of `selftest_ignition.py`); `RM_IgnitionMod.cs` COULD NOT LOOK (no site to flip). Record:
  `design/concepts/Ignition/version/mutation_census.json`.
- Two of the three offline commands were red at the baseline, so the census read them by new labels:
  `selftest_ignition.py` (`tar_mask/the_corner_byte_is_exact_and_cheap`, a wall-time limit that SteveDesktop misses:
  `RIMMANDRAKE_TIME_IGNITION_TAR_CORNER_BYTE_RED_ON_STEVEDESKTOP`) and `selftest_ignition_scenes.py` (5 surface names
  not on `runtime_surface.md`: `RIMMANDRAKE_LIST_IGNITION_PAINT_SURFACE_NAMES_SCENES_SELFTEST_RED`).

## Measured on FlowWorks (2026-12-10)

- The first `run FlowWorks --write` (Archmagi, at 49d0ff8619e) read 7 of its 145 baseline commands blind, so every
  plant could only read COULD NOT LOOK: 4 rows' `reads` missed a file the test opens (since added to
  `test_table.json`), 2 tests ask git (`git show <rev>:<png>`, `git rev-parse --show-toplevel`: the copy is now a git
  repository), and `validation_v2.py --offline` passed the 3600 s guard in the copy on D:. That last was its mock
  selftest hashing the whole mod 61 times (214,624 file opens); it now hashes once a process: 198 s to 45 s on ext4,
  over 3600 s to 171 s in a copy on D: (SteveDesktop), with the same 3,478 row readings.
- The first plant took over 1.5 hours, so a census of FlowWorks' 250 game-side files is a run of days.

## ACCEPTS (the only inputs these parts are built for)

- **a-mod-with-a-source-folder.** `src/<RimMandrake|RimStarWars|RimUtinni>/<Mod>/Source/`, or the folder that
  `--folder` names.
- **a-test-table.** `design/concepts/<Mod>/version/test_table.json` with a `tests` map or list whose rows carry
  `kind`, `command` or `file`, and `reads`.
- **commands-that-run-from-the-repo-root.** Each command runs with the copy as its working folder and finds every file
  it reads under one of the copied roots, or `--with` names the root.

## DOES NOT SURVIVE (not handled)

- **a-plant-that-is-equivalent.** A flip that does not change behaviour (a dead branch, a symmetric test) survives,
  and the file reads UNGUARDED while a test would catch a real fault there. Three spread sites make it rare; the
  record names the sites, so a reader can see it.
- **a-plant-that-does-not-compile-and-that-no-test-compiles.** The census does not build the shipping DLL. A flip that
  would not compile, in a file no offline test compiles, reads SURVIVED. The verdict still holds: no offline test reads
  that file.
- **a-flaky-test.** A test that goes red by chance reads the plant RED.
- **a-root-not-copied.** A command that reads a file outside the copied roots reads red at the baseline; the census
  prints the baseline and names the command blind or the labels it reads against. `--with` adds the root.
- **a-hung-windows-process.** A command past its hang guard is killed from WSL; a Windows child of it may live on.
- **a-file-with-no-site.** A game-side file with none of the flips (Ignition's `RM_IgnitionMod.cs`) gets no plant and
  reads COULD NOT LOOK.

## LIMITS

- **baseline hang guard: 3600 s a command.** Danger: a test that waits for ever holds the census and its scratch copy.
  Evidence: Ignition's whole offline suite took 99 s on SteveDesktop (2026-12-05), so 3600 s is 36 times the longest
  run measured.
- **plant hang guard: 10 times the command's baseline time, at least 600 s.** Danger: a flipped loop condition can
  loop for ever (a mutant that hangs is the commonest hang in mutation testing). A plant past it reads RED (the test
  did not finish), with the guard named.

## UNCHANGED

- No card state, exit, gate or stage record reads the census. The Offline build card completes as before.
- The clone's working tree is never written by `run`; only `--write` writes the one record file.

## PROMISES (each one is owed a test of the same name)

- **game-side-files-name-the-game.** `game_side_files` returns the `.cs` files of `Source/` that name Verse, RimWorld,
  UnityEngine or HarmonyLib, and none under `SelfTest`, `Tests`, `Generated`, `bin` or `obj`.
- **sites-skip-comments-strings-and-operator-declarations.** `sites` finds each flip in code and none in a comment,
  a string (plain, verbatim, interpolated), a character, a preprocessor line or an `operator ==` declaration, and
  never a part of `<<=`, `>>=` or `=>`.
- **a-plant-flips-spread-sites.** `plant` flips up to k sites spread over the file, the same sites on each call, and
  every other byte stays.
- **offline-commands-drop-the-parts-of-a-whole.** `offline_commands` takes each distinct offline command once, adds
  `python3 <file>` for a `.py` row with no command, and drops `C --only X` when `C` is in the list.
- **a-red-baseline-reads-new-labels.** Against a red baseline, a finished run reads red only on a `FAIL` label that
  the baseline lacks. With no baseline labels, the finished run is blind.
  A timed-out run reads red even against a red baseline with no labels.
- **a-compile-error-on-the-plant-is-invalid.** A red run whose output holds `error CS` on the planted file reads
  INVALID, not RED.
- **the-census-names-the-unread-file-and-not-the-read-one.** On a fixture mod with one game-side file that its offline
  test reads and one that no test reads, `run` names the second and not the first, and the clone's files are
  unchanged.
- **given-faults-are-the-plants.** With `--faults`, each patch is one plant; a file is named when every patch that
  touches it survived.
- **the-record-round-trips.** `run --write` writes `mutation_census.json`; `card_line` reads the named files, the
  counts and whether the mod's `Source/` changed since the record.
- **the-copy-answers-git-from-the-clones-objects.** In the copy, `git rev-parse --show-toplevel` and `git show
  <older rev>:<path>` answer, a check that needs them reads green at the baseline, and nothing under the clone's
  `.git` changes (the census's own `git status` passes `--no-optional-locks`).
- **the-copy-and-its-build-stage-are-under-the-storage-root.** By default each command runs in a folder under the
  storage root's `scratch/mutation_census` with `WINBUILD_ROOT` in that folder, and the folder is gone after.
- **a-blind-baseline-stops-the-census-before-any-plant.** A fixture whose second command exits 1 with no `FAIL`
  label reads COULD NOT LOOK naming that command, with no plant read and no copy left.
- **a-stopped-census-leaves-no-copy.** A `run` stopped by SIGTERM exits non-zero and leaves no copy.
- **show-prints-the-census-line.** `report_cards.py show <Mod>` prints the `game-side census:` line under the Offline
  build card, and its exit code does not change for it.
