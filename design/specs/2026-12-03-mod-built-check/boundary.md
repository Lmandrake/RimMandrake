# BOUNDARY: a mod is built before its Offline build card completes, before a blind or live look, and before a live run (mod_built.py; report_cards.py `reread_met`, `read_states`, `live_gate`; maturation.py the Stage 3 exit clause `mod_built`; judge_beside.py `look`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/mod_built.py` (new), `src/RimMandrake/rimflow/report_cards.py`,
`src/RimMandrake/rimflow/maturation.py`, `src/RimMandrake/rimflow/judge_beside.py` (`main`, `run_card_remediation`, `dry_room_faults`, `dry_room_or_refuse`),
`src/RimMandrake/rimflow/maturation_dispatch.py` (`launch_card_look`), `src/RimMandrake/rimflow/roles/builder.md` (the
block "The census beside the build"). Tests of the
same names: `src/RimMandrake/rimflow/selftest_mod_built.py`. Item:
`RIMMANDRAKE_GATE_LOOKS_AND_LIVE_ON_MOD_BUILT_CARD_PASSED_UNBUILT`.

The failure (2026-12-02 and 2026-12-03): the Offline build card of Ignition 0.1.0 completed by program on 88a1be1b80,
because every exit test passed. Those tests read simulated state. No program compared the sentences of `plan.md` with
the code. The census of the next morning found 13 plan rows not built and 34 partial (smoke simulated but never
drawn, no fire sound, ash burial absent). Blind looks and eight live batches had already run on that mod. The owner
(about 1:00 PM PST 2026-12-03): *"there was no deterministic check that a MOD EXISTS before it went into testing?!"*

The question: what must a program read before it says that a mod version is built?

## The build state page

`design/concepts/<Mod>/version/build_state.md`, written by a run that did not write the code (a census of the mod's
`plan.md` and `contracts.md` against its Source and Defs). The part that the program reads is the first Markdown table
whose header holds the columns `row id`, `state` and `where` (other columns, such as `source` and `effect`, are read
when present):

```
| row id | source | effect | state | where |
|---|---|---|---|---|
| <id> | bar <bar name> | <the effect, one sentence> | built | Game/Fire.cs:TickFire,WetCell; Kernel/RM_FireEdgeKernel.cs |
| <id> | contract <Contract> | ... | partial: <what is missing> | ... |
| <id> | plan <section> | ... | UNREAD: <why only the live game decides> | ... |
| <id> | plan <section> | ... | not built | ... |
```

- **row id**: unique on the page. A row covers a locked bar when its id is the bar's id or `bar_<bar id>`, or when its
  source is `bar <bar name>` (the bar's `name` in `version/test_table.json`, case and spacing ignored).
- **source**: `bar <bar name>`, `contract <Contract>` (a contract of `contracts.md`, the bold name in its table) or
  `plan <section>`.
- **state**: the first word or words are one of `built`, `partial`, `not built`, `UNREAD`. Text may follow after a
  colon, a space or a parenthesis. `partial` names what is missing after its colon.
- **where**: free text. The program reads two parts of it. A file path (a word that ends in `.cs`, `.py`, `.xml`,
  `.json` or `.md`) must resolve: under the mod's `Source/`, under the mod's folder, from the repo root, or as the one
  file of that name in the mod's folder. Symbols written straight after a path and a colon (`Game/Fire.cs:TickFire,
  WetCell`) must each appear as a word in that file (a dotted symbol: each part); a symbol that is not in that file
  but is a word in the mod's Source or Defs is a `NOTE`, not a fault (the code exists; the pointer is loose). A word that starts with `RM_` must
  appear as a word in the mod's Source or Defs, or in some `.cs` or `.xml` file under `src/`.

Prose anywhere else on the page is for people; the program does not read it.

The form repairs that the program makes itself, with a `NOTE form:` line (`mod_built.py repair <Mod>` writes them back
into the working file; the check reads the repaired form either way): header cells in another case or with extra
spaces; a state word in another case or with `_` or `-` for the space (`Built`, `NOT_BUILT`, `not-built`); the state
`unbuilt` or `missing` read as `not built`.

## ACCEPTS (the only inputs these parts are built for)

- **a-git-revision.** The check reads git objects at one revision (default `HEAD` of the clone; `--rev` names
  another), never the working tree: a file that is not committed is not built.
- **a-mod-folder.** `src/<RimMandrake|RimStarWars|RimUtinni>/<Mod>/` with `About/About.xml`, and `Source/`,
  `Defs/`, `Patches/` and `Assemblies/` where the mod has them. Or, for a mod built inside other mods'
  folders (DirectSun in Creature Behaviors and four more), the folders that `design/concepts/<Mod>/code_home.json`
  names: `{"homes": [{"folder": "src/<tier>/<Name>", "only": ["<path under it>", ...]}]}`. Each home is read as a mod
  folder (its About, Defs, Patches and DLL); `only`, when given, names the whole files or folders of that home that are
  this mod's, and only a change to them makes the census stale.
- **a-version-folder.** `design/concepts/<Mod>/version/` with `locked_bars.json`, `test_table.json`, `build_state.md`
  and, where the mod has one, `runtime_surface.md`; `design/concepts/<Mod>/contracts.md` where the mod has one.

## DOES NOT SURVIVE (not handled)

- **a-page-by-the-builder.** The program cannot see which run wrote `build_state.md`. A builder that writes its own
  census reads built. The census brief and the blind judges read that.
- **a-plan-effect-left-out.** `plan.md` has no form that lists its effects, so the program cannot see a plan effect
  with no row. It reads the locked bars and the contracts of `contracts.md`.
- **a-where-that-lies.** A `where` whose file and symbols exist but do not do the effect reads built. The blind
  challenge and the live pass read the play.
- **a-loose-symbol.** A symbol in prose that does not start with `RM_` and is not written after `path:` is not read.
- **an-unfetched-revision.** The check reads the revision as the clone holds it; nothing fetches.

## UNCHANGED

- A fast add's live row does not wait for the cards; it does not wait for the mod-built reading either (its own rules:
  `fast_add.py`, item `RIMMANDRAKE_BUILD_FAST_ADD_LANE_ONE_IDEA_NOT_WHOLE_PIPELINE`).
- Looks of kinds `code_fix`, `repaired_check`, `art` and `walk_brief` (the validation of a fix inside a sitting, and
  art) do not read the mod-built reading; a fix always postdates the page. The `blind_round` and `live_game` looks
  read it at their start.
- The Stage 3 exit clause `game_side_build` (a game can load the mod) stays; `mod_built` stands beside it.
- A Tweak runs no live test and does not read the page.

## PROMISES (each one is owed a test of the same name)

- **check-exits-by-state.** `mod_built.py check <Mod>` prints one line per fault, each with its path to pass, and
  exits 0 BUILT, 1 NOT BUILT, 2 COULD NOT LOOK. An unknown mod, an unreadable revision or a git that fails is COULD NOT
  LOOK, never BUILT and never NOT BUILT.
- **a-page-is-owed.** The reading is NOT BUILT when `build_state.md` is absent at the revision, or holds no table with
  the columns `row id`, `state` and `where`.
- **a-page-older-than-the-code-is-stale.** The reading is NOT BUILT when a commit that changes the mod's `Source/`,
  `Defs/` or `Patches/` is not an ancestor of (or equal to) the last commit that changed `build_state.md`; the fault names that
  commit. A commit that changes only `Source/SelfTest/` (the mod's offline test project) changes no effect's built state
  and leaves the census fresh (selftest `t_a_change_to_the_offline_tests_leaves_the_page_fresh`).
  So does a commit that changes only a `Source/<dir>` whose own `.csproj` builds an `Exe` (FlowWorks' `Source/Replay`
  and `Source/SelfTestTrench`, each `SelfTestFuzz`): the shipped mod is a library, and a library project under
  `Source/<dir>` stays production (selftest `t_a_change_to_a_sibling_test_project_leaves_the_page_fresh`).
- **a-not-built-row-is-red.** A row whose state is `not built` makes the reading NOT BUILT and names the row. A
  `partial` row with no named missing part, or a state the form does not know, is a fault.
- **every-locked-bar-has-a-row.** A locked bar of `locked_bars.json` that no row covers is a fault, named.
- **every-contract-has-a-row.** A contract of `contracts.md` that no row with source `contract <Contract>` covers is a
  fault, named.
- **a-where-resolves.** A `where` path that resolves to no file, a symbol after `path:` that is a word neither in
  that file nor in the mod's Source or Defs, and an `RM_` word found nowhere are faults, each with its row; a row
  whose state is `not built` is not read for this (its fault is already named).
- **about-and-package-id.** `About/About.xml` absent, unparsable, or without a non-empty `packageId` is a fault.
- **the-dll-matches-its-source.** A mod with a C# project and no DLL in `Assemblies/`, a DLL with no `.srchash`, or a
  `.srchash` that `dll_source_stamp.recompute_stamp` reads as anything but MATCH at the revision is a fault.
- **defs-parse.** Each `.xml` under the mod's `Defs/` and `Patches/` that does not parse is a fault, named.
- **each-bar-has-a-runnable-test-row.** A locked bar with no deciding test in `test_table.json`, a deciding test with
  no row, a row whose `file` is absent, or a live row whose command names a repo path that is absent is a fault. A
  row at stage 8 (his walk: his eye is the instrument) has no file to read.
- **the-runtime-surface-is-present.** When `runtime_surface.md` exists, each name in the first column of its tables
  and each class in its headings that is not a word in the mod's Source or Defs is a fault.
- **form-faults-are-repaired-with-a-note.** A header cell or a state word in another case or with `_`/`-`, and the
  states `unbuilt` and `missing`, are read in the repaired form with a `NOTE form:` line; `repair` writes the repaired
  table into the working file and changes nothing else on the page.
- **the-offline-build-exit-reads-it.** `report_cards.reread_met(…, "offline_build")` is not met while the reading is
  NOT BUILT and is COULD NOT LOOK while the reading is; the Stage 3 exit of `maturation.py` holds the clause
  `mod_built`, which fails with the faults and the path to pass, and `build_facts` counts it as build work (owed
  `build`, never `blocked`), so the tick launches the builder with a brief that names the census.
- **show-names-the-reading-on-the-offline-card.** `report_cards.read_states` puts the mod-built reading in the why of
  the Offline build card; a completed card reads OPEN while the reading is NOT BUILT and COULD NOT LOOK while it
  cannot be read.
- **the-live-gate-refuses-an-unbuilt-mod.** `report_cards.live_gate` reads REFUSED while the reading is NOT BUILT and
  names the faults and `mod_built.py check <Mod>` in its path to pass; COULD NOT LOOK while it cannot be read; a fast
  add's row does not read it.
- **a-look-starts-only-on-a-built-mod.** `judge_beside.py look <Mod> blind_round|live_game` exits 2 and launches
  nothing while the reading at the look's commit is not BUILT, and prints the faults and the path to pass; the tick's
  `maturation_dispatch.launch_card_look` starts no unit then and returns the same text.
- **a-look-room-is-built-dry-before-a-look-launches.** (Item `RIMMANDRAKE_BUILD_LOOK_ROOM_DRY_BEFORE_A_LOOK_SPENDS_TRIES`;
  DirectSun's blind look STOPPED three times on 2026-12-10 on one data fault, a bar `source` that named no file, found
  each time by a launched look that spent an automatic try.) Before a look of any kind (`blind_round`, `live_game`,
  `code_fix`, `repaired_check`, `art`, `walk_brief`) starts a judge, `judge_beside.dry_room_or_refuse` resolves the
  inputs of its room at the judged commit, with no model and no game: each owed bar's `source` file (the one `_bar_words`
  reads), each `reads` and `file` path of the checks that decide or support an owed bar (`build_room` skips an absent
  read, so this is the only place it is seen; a check of stage 8 and a path in parentheses read no file), then it builds
  the room in a throwaway folder. A value that names no file at the commit is refused as a fault of FORM
  (`form_fault.refusal`): the text names the bar, the bad value, its file, and one `REPAIR:` line that names
  `design/concepts/<Mod>/version/test_table.json` as the file to fix. `judge_beside.py look` exits 2 and launches
  nothing; `maturation_dispatch.launch_card_look` starts no unit, and the dispatch loop (`card_look_refusal_spends`) books
  no failed try for a form refusal, as it books none for a wait: `form_repair_rows` then owes the repair run, never a
  `real_stop` of the mod. A sound table builds its room and is not refused. Danger guarded: a launched look that stops on
  an unreadable input spends an automatic try, a judge launch and a cycle to find what a program finds with git alone.
  Not covered: a path that exists but holds the wrong thing (a blind judge reads that); `prepare` (it starts no judge
  on inputs); the lane-1 kernel and settings paths of a cycle (`read_lane_one`), which read the mod's own source.
- **a-code-home-names-the-folders.** A mod with `code_home.json` is read in the folders it names: BUILT when they hold
  its build; a change outside every `only` leaves the census fresh, a change inside one makes it stale. A
  `code_home.json` that does not parse, names a folder that is not `src/<tier>/<Name>` or is absent, or has an `only`
  path outside its folder is a fault that names the file. With no `code_home.json`, the folder is `src/<tier>/<Mod>`
  as before. `maturation.game_build` reads every home and is built only when each one is (item
  `RIMMANDRAKE_READ_MOD_CODE_HOME_DIRECTSUN_HAS_NO_FOLDER`).
- **a-judge-loop-fix-keeps-the-page-fresh.** Inside `judge_beside.run_card_remediation`, the `mod_fault` fixer prompt
  instructs the fixer to update `build_state.md` in the same commit when changing build code (`Source/` excluding
  `Source/SelfTest/`, `Defs/`, or `Patches/`), and its check refuses a code-changing fix that omits or leaves
  `build_state.md` older than the code (while allowing test-only fixes). In `mod_built.read`, when every build-code
  commit after `build_state.md` is a recorded `mod_fault` repair of a judge loop and a new blind judge (distinct from
  the refusing judge) sealed a valid non-void `PASS` verdict covering it in `version/judge_looks/verdicts.jsonl`, the
  sealed validation counts as the independent read (BUILT with a note); a code change outside a judge loop still reads
  NOT BUILT (item `RIMMANDRAKE_FIX_JUDGE_FIX_LEAVES_BUILD_STATE_STALE_REPAIR_RUN_EACH_TIME`).

Later lists beside this page: `polish.md`.
- **a-path-check-starts-one-git-process.** `Tree.exists(path)` answers from one `git cat-file --batch-check` per view, not a
  `git cat-file -e` process for each path: the same answer for a file, a folder (a trailing slash cut), an absent path and
  a name git cannot resolve; a name that carries a line break is asked alone. (Measured 2026-12-07: 1,333 of the 1,451 git
  processes that one Dispatch tick started, RIMMANDRAKE_CUT_IDLE_UPKEEP_CPU_TICKS_RECOMPUTE_UNCHANGED_FACTS.)
- **a-commit-is-resolved-in-the-batch-reader.** `_resolve_commit` (the commit of each judge-loop repair and verdict
  record) asks the view's one `git cat-file --batch-check` for `<sha>^{commit}`, once for each name, not one `git rev-parse`
  process for each record: the same full lower-case sha for a full, short or upper-case commit sha, and None for a tree,
  an absent sha or a string that is not a sha. (Measured 2026-12-16, waste read 34: 17 rev-parse processes for one
  DirectSun read, 4 for ExplosiveKnockback on each Dispatch tick at pre_human.)
- **a-listed-folder-is-not-listed-again.** `Tree.files(folder)` answers a folder under a folder that the view already
  listed from that listing, with the paths and order of its own `git ls-tree -r --name-only`. (Measured 2026-12-16: 7 of
  DirectSun's 14 ls-tree processes, 1 of ExplosiveKnockback's 2.)
