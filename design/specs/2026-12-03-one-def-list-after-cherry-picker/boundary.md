# BOUNDARY: one def list after Cherry Picker (game_defs.py, def_index_build.py, the swept cut list, Cherry Picker on every list), Design Version 0.1.0

Item: `RIMMANDRAKE_ENACT_CHERRY_PICKER_ON_EVERY_LIST_ONE_DEF_ACCESSOR_SWEEP_RETIRED`. The owner's ruling of about 2:05 PM
PST 2026-12-03 (the item's history holds his words): sweep the cuts of retired mods out of Cherry Picker, load Cherry
Picker on every mod list, and answer "is this in the game" through one accessor with the answer after Cherry Picker.

The failure that caused it: a scene staged a gas mask that Cherry Picker cuts. The def check of the scene library read
a folder of the frozen dump that does not exist on any machine (`observed/inventory/DefDump_OFFICIAL`), so the check
never ran; and the frozen dump holds a cut `ThingDef` in either case (`infrastructure/state/facts/dump-is-pre-cherrypicker.md`).

Code: `src/RimMandrake/Utils/game_defs.py`, `src/RimMandrake/Utils/def_index_build.py` and
`src/RimMandrake/Utils/lint_def_existence.py`, with the parts below.

The parts:

- `src/RimMandrake/Utils/game_defs.py`: the accessor. `in_game(def_type, def_name)` -> an `Answer` (`verdict`, `why`,
  `yes`). `census()` reads each cut key against the def index. CLI: `game_defs.py <Type>/<name>...`, `game_defs.py census`.
- `src/RimMandrake/Utils/def_index_build.py`: builds the def index from the sources that only Archmagi holds.
- `infrastructure/state/dumps/def_index/full_list_defs.tsv.gz`: the def index, committed (about 0.7 MB).
- `src/RimMandrake/Utils/cherrypicker.py`: the one reader of the cut list. The one list is
  `infrastructure/state/cherrypicker/CherryPicker.SHIP.xml`.
- `src/RimMandrake/Utils/cherrypick_build.py`: its three sources (the anchor, `KEYS`, `observed/inventory/decisions_*.json`).
- `src/RimMandrake/Utils/modset_builder.py`, `src/RimMandrake/Utils/small_list.py`: Cherry Picker on every tier and
  every small list.
- `src/RimMandrake/Utils/scene_names.py`: the scene library's two def checks.
- `skills/rimworld-modding/scripts/validate_patch.py`: a patch on a cut def.
- `src/RimMandrake/rimflow/ticket_preflight.py`: check B4 (a ticket's `def:` is defined) fails a def that the dump holds
  and Cherry Picker cuts. Its test is in `src/RimMandrake/rimflow/selftest_ticket_preflight.py` ("B4 bad: a def in the
  dump that Cherry Picker cuts").
- `src/RimMandrake/Utils/lint_def_existence.py` and its baseline `lint_def_existence.baseline.json`.

Tests: `src/RimMandrake/Utils/selftest_game_defs.py` (each promise below has a test of its name).

## Offline simulation: yes

The accessor, the census, the sweep and the lint are pure functions of files. The tests run the real code on small
planted index files, cut lists and source trees, and on the committed index and the real SHIP list.

## ACCEPTS

- **a-typed-def.** A def type (the DefDatabase type: `ThingDef`, `ResearchProjectDef`, ...) and a defName.
- **the-def-index.** A gzip TSV. Lines that start with `# ` carry `key: value` provenance. Each row:
  `type<TAB>defName<TAB>packageId<TAB>sources`, where `sources` holds the letters of what saw the def: `F` the frozen
  official capture, `C` the newest capture taken on the full list, `X` the XML of a full-list mod.
- **the-cut-list.** `infrastructure/state/cherrypicker/CherryPicker.SHIP.xml`, through `cherrypicker.load("ship")`.
- **the-full-list.** `infrastructure/state/modlists/ModsConfig.FULL.LATEST.xml`.
- **our-source.** The `Defs` and `Patches` XML of each mod under `src/<tier>/<Mod>/`. Our defs change every day, so the
  accessor reads them at the call, not from the index. A caller whose asks are one operation passes `reuse_source` and
  reads them once: the scene library in one scene process (one read walks every mod folder, about 25 s from Windows
  python.exe over the WSL share).

## DOES NOT SURVIVE (not handled)

- **a-def-made-at-runtime-after-the-capture.** A def that a full-list mod makes in C# and that the newest full-list
  capture did not hold. The accessor reads ABSENT for it.
- **a-subclass-element-with-another-name.** In mod XML, a def written as a subclass whose name does not start with its
  DefDatabase type (`BMT_GeneDef`) is not matched to `GeneDef` from the `X` rows. The `F` and `C` rows carry the
  DefDatabase type, so this matters only for a def that neither capture holds.
- **a-mod-added-to-the-full-list-after-the-index.** Its defs are not in the index. A def that the index does not hold
  then reads UNMEASURED, with the mod named, until the index is built again.
- **the-machine-live-settings.** A game's own Cherry Picker settings file is not read by the accessor. The one list is
  the SHIP list.

## PROMISES (each one is owed a test of the same name)

- **a-cut-def-is-not-in-the-game.** `in_game("ThingDef", "Apparel_GasMask")` reads CUT, and `yes` is false.
- **a-kept-def-is-in-the-game.** `in_game("ThingDef", "Apparel_VacsuitHelmet")` reads IN_GAME, and `yes` is true.
- **the-answer-is-typed.** A `ResearchProjectDef` and a `ThingDef` of one name read apart: one CUT and one IN_GAME.
- **a-def-of-a-retired-mod-is-not-in-the-game.** A def that only a mod off the full list defines reads RETIRED.
- **a-def-that-no-mod-defines-is-absent.** It reads ABSENT, never IN_GAME.
- **one-scene-process-reads-our-source-once.** The scene library's asks in one process read our source once; two plain
  public calls still read it twice. A re-read per ask held Ignition's dn_calm_air in its first staging for 64 min with
  the game paused (live pass 3, 2026-12-03).
- **our-source-reads-past-the-windows-path-limit.** Under Windows, `read_ours` walks our source through an
  extended-length path (`long_path`), so a def file past 260 characters is read. A clone with a longer name raised
  FileNotFoundError in every Ignition scene's def lookup (visit 1, 2026-12-04).
- **a-def-of-our-source-is-in-the-game.** A def in our source and in no capture reads IN_GAME.
- **an-unreadable-index-is-unmeasured.** A missing or unreadable index, or cut list, reads UNMEASURED with the cause,
  never ABSENT or IN_GAME.
- **a-mod-the-index-has-not-seen-makes-absence-unmeasured.** A full-list mod that is not ours and that the index does
  not cover turns ABSENT into UNMEASURED, with the mod named.
- **the-census-reads-zero-orphans.** `census()` on the real SHIP list and the committed index reads 0 cut keys whose
  def no mod of the full list defines.
- **the-census-counts-a-planted-orphan.** The census counts a planted key of a retired mod's def.
- **the-three-sources-agree.** The anchor of `cherrypick_build.py` is the SHIP list; its `KEYS` and the cut entries of
  the decisions files name no key outside the SHIP list or `OWNER_EXCLUDE`, and no def that no full-list mod defines;
  the v1_freeze copy holds the same keys as the SHIP list.
- **every-tier-loads-cherry-picker.** `modset_builder.resolve_tier` adds Cherry Picker to every tier when it is
  installed. No tier option removes it.
- **a-small-list-without-cherry-picker-fails.** `small_list.py check` and `check-joint` refuse a list without
  `owlchemist.cherrypicker`, with the repair.
- **the-scene-library-asks-the-accessor.** `s.stage` and `s.act.place` refuse CUT_DEF for a def that the accessor reads
  CUT; a `def:` target in a contract is refused UNKNOWN_DEF when the accessor reads ABSENT or RETIRED, and CUT_DEF when
  it reads CUT; an UNMEASURED answer is written in the contract's `looked` list and refuses nothing.
- **validate-patch-names-a-cut-target.** A patch whose xpath names a def that the accessor reads CUT gets a WARN line
  that names the def and Cherry Picker.
- **the-lint-refuses-a-new-direct-lookup.** A Python file that reads the def dump, is not in the baseline and does not
  ask `game_defs` is refused, with the repair.
- **the-lint-ignores-prose-mentions-of-the-dump.** A Python file that mentions `DefDump`, `DEF_DUMP`, or `defs.sqlite`
  only in a comment, docstring, or non-path prose string is not refused as a direct dump reader; a file that constructs
  a `DefDump` or `defs.sqlite` path or imports a dump symbol still is.
- **the-lint-passes-the-tree.** The lint is green on the repository.

## LIMITS

- None. The accessor, the census and the lint end when their files are read.
