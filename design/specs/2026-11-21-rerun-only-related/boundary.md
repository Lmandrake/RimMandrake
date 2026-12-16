# BOUNDARY: the change relation (`rerun_relation.py`) and the build match that uses it, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/rerun_relation.py` and `src/RimMandrake/rimflow/build_match.py`. Tests of the same
names: `src/RimMandrake/rimflow/selftest_rerun_relation.py` (it runs `selftest_rows_across_versions.py`, a mod tree with
set-aside versions, and reports each of its promises under its own name).
The Dispatch forecast also uses `deploy_custom_mods.py`, `build_match.py`, `maturation.py` and
`maturation_dispatch.py`. The stamp checks live in `src/RimMandrake/rimflow/selftest_build_match.py`.

Rule: root `CLAUDE.md` §After a change, only the checks that the change touches run again; full text
`design/RimMandrake/standing_rulings.md` §After a change, only the checks that the change touches run again (item
`RIMMANDRAKE_RERUN_ONLY_CHECKS_THE_CHANGE_TOUCHES_NOT_ALL_203`).

The question the relation answers: given a check of a mod's test table, the commit its last row was made on and the
commit now, does the change between them touch what the check reads or exercises? One module answers it for every
stage (the in-game build match, the Stage 6 exit, the visit brief, `./pipe why`, the walk build).

## ACCEPTS (the only inputs the relation is built for)

- **a-test-table-check.** A check is a test-table entry (`tests.<id>`) with any of `exercises` (a list of paths, or
  `"*"` for the whole mod), `reads` (paths) and `file` (its script). A path that ends in `/`, or names a folder, covers
  every file under it. A path followed by prose in brackets (`src/RimMandrake (every storage ThingDef)`) covers the
  path before the bracket. In `exercises`, `F.cs::Type,member` names parts of a C# file, `F.cs::~` the members of that
  file that the check's other declared C# names, and `none` says that the check was read and exercises no C# of the mod.
- **row-commits-git-knows.** A row names the source commit it ran on (`mod_sha`); the commit now is the repository's
  HEAD. A commit git cannot resolve gives no relation.
- **row-mod-lists.** A live row records the package IDs it ran on (`active_mods`). The reference is the walk save's
  list for a full-list check or the check's tier for a minimal-list check. The check or its scene can declare extra
  package IDs it reads or exercises in `mods`, none named or `[]` for no extra mods.
- **the-mod-scope.** The change is the files that differ between the two commits under `src/RimMandrake/<Mod>/`,
  under `design/concepts/<Mod>/`, every file that any check of the table declares, and every C# file the mod's DLL is
  compiled from (its `.srchash`).

## DOES NOT SURVIVE (not handled)

- **media-bytes-that-break-the-load.** New bytes of a texture or sound at the same path that the game cannot load (a
  corrupt or wrong-format file) rerun no whole-mod check, so the log budget does not see the load error. The guards are
  the offline checks that read the file (an art census), the art installer's validator, and the judge's look at the
  picture.
- **early-row-with-no-time.** An early row with no `at`, or a time that cannot be compared with the version's opening, is
  read as a row of the current version (its old reading). `maturation.py live-row` stamps every row with `at`.

- **a-change-no-declaration-connects.** A change can break a check whose declarations do not name what changed (a
  Python name reached only by a computed import or `getattr` on a string the check does not carry; a C# file the
  check exercises that it does not declare and whose types no declared C# file names, such as a class a def's XML
  names or one reached through a member of a type the check never names). The guards are the whole-mod checks, the next visit of the related checks,
  and the owner's walk. No full rerun is added to cover it.
- **a-wrong-declaration-no-scene-names.** A check that exercises a changed file and whose list leaves the file out, where no
  string of its scene names anything in that file, reads untouched. (What a scene names is caught:
  `design/specs/2026-11-24-declaration-check/boundary.md`.) Only when every check leaves the file out is it listed as
  undeclared. Two things outside the relation still hold: an UNRUN row of the run that made the change (`unrun_owed`), and
  the whole-mod checks.
- **a-dll-with-no-srchash.** A shipped DLL that no `.srchash` describes (a third-party library) changes nothing in the
  relation.
- **lookup-by-a-computed-key.** A dict read with a key the code computes is related through the keys the check's own
  strings name. A key computed from something else is not seen.
- **a-srchash-with-no-project-line.** A `.srchash` with no `# project:` line names no C# project, so `_cs_own` counts
  every `.cs` file of the mod as shipped (all 74 `.srchash` files had the line on 2026-11-28).
- **a-declared-csharp-file-that-does-not-read.** A declared C# file that git cannot show makes `_cs_names` read the check
  as anchored in none of its C#, so a listed check skips a changed file that it reaches by a type name (0 of 2,484 mod
  `.cs` files failed to read on 2026-11-28).
- **edits-outside-the-compose-deploy.** Dispatch's forecast reflects the last stamped compose deploy. A direct edit
  inside the same deployed folder can change the current build before the next deploy stamps it. The steward's
  `maturation.py next`, the advance gate, and `build_match.py check` read the current files.

## PROMISES (each one is owed a test of the same name)

- **code-home-reads-the-named-folders.** For a mod whose `design/concepts/<Mod>/code_home.json` names its homes (form:
  `design/specs/2026-12-03-mod-built-check/boundary.md`, a-mod-folder), `mod_root` is the first home and the mod's own
  code is each home's `only`, or its whole folder: a whole-mod check reruns on a change to that code and on no other
  change, the undeclared list holds only that code, and a check that declares one own file is not whole (the parent of
  every own path is). The file is read from the work tree of the root, once per process (item
  `RIMMANDRAKE_READ_MOD_CODE_HOME_DIRECTSUN_HAS_NO_FOLDER`).
- **declared-paths-are-exercises-reads-and-file.** The paths a check declares are its `exercises`, its `reads` and its
  `file`, together.
- **untouched-row-counts.** A row made on an earlier commit counts when no changed file is one its check declares, or
  every changed declared file changed only in parts the check does not reach.
- **touched-check-reruns.** A check reruns when a changed file is one it declares and the change reaches it.
- **undeclared-change-reruns-nothing-and-is-listed.** A changed file under the mod that no check declares reruns no
  check, and the reading lists it, so that someone can declare it. C# that ships is the exception (next promise).
- **shipped-csharp-reruns-the-live-checks-that-name-none.** A check that runs in the game (`kind` starts `live`) and
  declares no C# file that ships has no readable relation to a change of shipped C#: it reruns, and the reading names the
  changed C#, so that someone can declare what it exercises (`version/exercises.json`). C# that ships is a `.cs` file
  that a `.srchash` of the mod lists, or one under the mod in a project a `.srchash` names. An offline check, a change
  to an offline SelfTest program, a def, a doc and a scene script do not reach this rule. (Measured 2026-11-24: Pyrelands
  a6f05380df, six C# fixes, touched 1 of 40; no Pyrelands check names a C# file, and nine stale PASS rows stood; item
  RIMMANDRAKE_FIX_CHANGE_RELATION_BLIND_TO_CSHARP_NINE_ROWS_MISSED.)
- **rebuilt-dll-relates-by-its-srchash.** A `.cs` file whose hash in a `.srchash` differs between the two commits
  changed in the DLL, though its text may have landed in an earlier commit: it relates whole to the checks that reach
  that file, and by the promise above to the live checks that name no C#. (FlowWorks 4e3323090718, a DLL-only commit:
  1 of 30 touched.) The one exception: when the file's text at each commit is the text that commit's DLL was built from
  (each `.srchash` hash is the SHA-256 of that text), the text diff is the DLL's change, and the file relates by its
  members.
- **unreadable-relation-reruns-alone.** A check with no declared path, a row with no commit, or a commit git cannot
  resolve: that check reruns and is listed as unreadable; the other checks keep their own answers.
- **whole-mod-check-reruns-on-any-change.** A check that declares `"*"`, the mod folder itself, or is a full-list check
  (`kind` `live_full`), reruns on any change under the mod, the DLL included, except a file the mod's `.hashignore`
  lists (it never ships and the mod hash leaves it out; same grammar as `modcheck/status.py` `mod_hash`).
- **media-bytes-alone-touch-no-whole-mod-check.** New bytes of a media file (a texture, sound or video: MEDIA_EXT) that
  stands at the same path at both commits rerun no whole-mod or full-list check; a check that declares the file or a
  folder over it still reruns. A media file added, removed or renamed reruns them, since a def may then name a path that
  is missing or new. An art change is judged as pictures (owner, 2026-11-30: "ONLY grabbing images from art changes
  rather than validating whole bars"). (GSS 0.3.0, 2026-11-30: a planted change of one wall-lamp PNG reran
  sc_save_reload_wire_down and P_Z_log_budget, the whole live proof_all; with this, no in-game check and the 3 offline
  checks that read the texture.)
- **whole-mod-check-skips-hashignored.** A change only to files the mod's `.hashignore` lists reruns no whole-mod or
  full-list check; the same change beside a shipped file still reruns them. An ignored file that a whole-mod check
  declares (its own script) still reruns that check.
- **csharp-relates-by-source-file.** A C# change relates through the changed `.cs` files; the DLL's bytes and the
  `.srchash` file relate to nothing by themselves.
- **csharp-relates-by-scene-section.** In a changed `.cs` file, only the members and `case "x":` sections that changed
  count, and they touch a check only when what its id and entry reach includes one (its own section, the helpers and
  fields it names, a `goto case` target). Whole file when it does not read, the check anchors nowhere in it, a using
  line, an attribute or engine-called member, a member another file of the mod names, or a part no check reaches
  changed; a section that starts using a shared static another check reads touches that check. (ExplosiveKnockback
  visit 5, 2026-11-23: one scene's edit to RM_KnockbackProof.cs had sent all 54 scene checks back.)
- **csharp-code-after-a-switch-runs-when-a-section-falls-out.** The code after a method's one top-level switch (plain
  statements and if/else/try blocks only: no lambda, no local function) is reached only when a check calls the method
  by name, or when a section it reaches can end without `return` or `throw` (a break, goto, continue or yield
  anywhere in the section counts as one). Where an overload shares the method's name, a call counts only with a count
  of arguments that fits the method; a method group, a generic call or an unclear count counts. Any other shape keeps
  that code in its method, reached with it. (ExplosiveKnockback visit 2, 2026-11-26: `Build`'s
  `if (s.name.StartsWith("settings_sweep_")) return SettingsSweep(s);` after its switch, and the placement helper
  `Build(def, cell, stuff)`, sent all 64 scene checks back for a change in SweepLane; with this, 16.)
- **csharp-reads-the-types-it-names.** A declared `.cs` file reads the mod's other `.cs` files that define a type it
  names, a partial class's other parts among them, to a fixed point, at either commit, of the C# project a `.srchash`
  names (an offline SelfTest program is not one). In such a file a changed member touches a check only when the names
  the check reaches include the member's name and its type's name; strings, case labels and list values do not reach
  there. An engine-called member there touches the checks that name its type. A using line there relates it whole; a
  check that anchors in none of its declared files, and lists no C# in `exercises`, relates it whole. (ExplosiveKnockback, 2026-11-23:
  sc_frame_probe_check's RM_FrameProbe lives in RM_KnockbackProof_StageThree.cs, which no check declares; with the
  section relation alone its change reran nothing, and with this it reruns sc_frame_probe_check, 4 of 56 in all.)
- **declared-exercises-bound-the-types-named.** A check that anchors in none of its declared C# and lists C# files in its
  `exercises` is related by that list: a change in a file that the list does not name does not touch it. A check with
  no such list still relates whole. A declared folder is no such list: only a declared path that ends in `.cs` lists a
  C# file here. (Gimme Some Slack, 2026-11-23: csharp-reads-the-types-it-names sent 75 listed rows
  back for CordBuilder.cs, which their lists leave out on purpose, so 206 of 206 reran.)
- **csharp-part-relates-by-its-members.** A check that declares parts of a C# file (`F.cs::Type,member`) is touched when a
  changed member is one of those types' or members, or one that they name in the same file, to a fixed point. A member
  that the engine calls, an attribute or an unnamed member touches the checks that declare its type; an instance field's
  initializer touches those that declare any member of it. A using line, a file that does not read, and a recompiled file
  whose text did not change relate whole. The file or a folder over it declared beside a part is the whole file. (Pyrelands
  a6f05380df, 2026-11-24: 38 of 40 by whole files, because the settings file, one file of seven patches and the ash field
  are in nearly every list; 17 by parts.)
- **unknown-part-relates-whole.** A declared part that the file holds at neither commit relates the whole file, and the
  reading names it. A part that the change renames touches the check.
- **reached-part-follows-the-declared-csharp.** `F.cs::~` is touched by a changed member that the check's other declared
  C# names, at either commit, through `F.cs` to a fixed point: a setting, a tuning number or a kernel. With no other C#
  that reads, it relates whole.
- **part-words-are-shared-by-declaration.** The words that a check declared by parts follows are one set for every
  check that declares the same C# by the same parts, and a word that names no unit of a file neither changes that
  file's reach nor runs `cs_reach` on it again. (GSS 0.3.0, 2026-12-05, all 228 in-game checks declared by parts: a
  cache keyed on the check and on all its words ran `cs_reach` 10,317 times for 40 checks, and the table took over
  10 minutes; with this, 35 s, against 21 s for the same table declared by whole files.)
- **part-hits-are-read-once-per-declaration.** One relation reads a changed file that checks declare by parts once for
  each declaration and old commit: checks that declare the same C# by the same parts share the reading, and the list of
  changed members no check declares reads it again for nothing. The answer is the answer of each check alone.
  (GimmeSomeSlack, 2026-12-16, a cold relation of its 234 in-game checks: 5,873 of 11,397 such readings repeated an earlier
  one; the list of undeclared members alone took 7.4 s of 18.1 s.)
- **changed-member-no-check-declares-is-listed.** In a C# file that checks declare only by parts, the changed members that
  no check reaches rerun nothing and are listed (`F.cs::member`). A file that one check declares whole lists nothing.
- **declared-none-is-read-as-no-csharp.** A live check whose `exercises` says `none` keeps its row on a change of shipped
  C#. `none` hides no declared C# beside it, and its scene script still relates.
- **python-relates-by-symbol.** In a changed Python file, only the top-level names that changed count, and they
  touch a check only when the names its entry and id reach (across its declared Python files) include one of them; a
  dict literal relates key by key. A shipped def name (RM_, RSW_, RUT_) is never read as a row id. A top-level call that
  only registers another file's chains relates by itself. A file that does not parse at either commit relates whole.
  A module's `if __name__ == "__main__"` body is measured when that file is the executed script, not when the file is
  imported. Import-time setup outside that guard remains measured. The causal regression is
  `selftest_tweak.py::t_setup_main_is_local_to_its_module`; the import-time neighbour is
  `selftest_tweak.py::t_imported_module_setup_calls_are_measured`.
- **python-module-attribute-reaches-only-its-module.** An attribute read through a name an import binds (`M.x` after
  `import m as M`, at the top of the file or inside the symbol) reaches `x` only in the declared file named `m.py`; a
  module outside the declared files reaches none of them. Any other attribute (`self.x`, `B.call`) reaches every
  declared `x`, as before. (GSS, 2026-11-30: `LP.main(...)` of FlowWorks' lines_proof in scene_rows.py reached
  validation.py's `main`, and through it every offline gate.)
- **python-tuple-assignment-relates-by-name.** A top-level assignment to a tuple or list of plain names (`A, B = 1, 2`) is one
  symbol per name, each with its own value; a value that is not a literal of the same length (`A, B = f()`) is each name's
  value whole. A nested or starred target is still module-level state. (GSS 0.3.0, 2026-12-01: `KINK_ARC, KINK_DEG,
  KINK_STEP, FORCE_NEAR = ...`, added to validation_aerial.py for one new scene, read as a changed `<module>` and reran 175
  in-game checks; with this, none of them for that file.)
- **python-dict-call-table-relates-by-key.** A table built by `dict(...)` with string keys (`dict(_M, **{"k": v}, k2=v2)`)
  relates key by key, as a dict literal; the tables it copies are the entry `N[*]`, which a use of the whole table reaches
  and a check anchored in one entry does not. (GSS northstar/proof_leaves.py `ROW_LEAVES = dict(_MATRIX, **{...})`: one
  symbol held every row id, so a check anchored in it reached every def that writes any row id, the offline gates
  OFFLINE_CALL_S, o3_csharp_selftest, o4_oracle and o6_review_round1 among them: 137 GSS checks on 2026-12-01; 5 after,
  each through the proof class that runs the offline gate.)
- **json-relates-by-entry.** In a changed JSON file that holds an object whose `id` (or key) is the check's id or
  entry, only that object's change touches the check; otherwise the file relates whole.
- **reading-counts-live-checks-that-name-no-csharp-member.** The command line prints, beside its counts, how many in-game
  checks (`kind` starts `live`) name no C# member of their own: no declared part (`F.cs::Type,member` or `~`), no `none`,
  and no declared `.cs` file (a folder's included) in which the check's id or entry anchors at the commit now. A change of
  shipped C# relates each of them by whole files, or reruns it. (GSS 0.3.0, 2026-12-01: 221 of 221.)
- **spec-change-reruns.** A check whose own test-table entry changed between the two commits in what it runs
  (`kind`, `file`, `entry`, `reads`, `exercises`, `command`, `tier`, `why_full_list`) reruns. A live check's tier
  change is judged by its mod-list relation when the caller compares the lists.
- **earlier-version-rows-carry-by-the-relation.** A row of an earlier Design Version of the mod (set aside by
  `maturation.py next-version` in `version/previous/<v>/in_game/`) counts in the new version as a row of an earlier visit
  does: the change relation between its commit and now decides it. Every reader reads it the same way, as visit 0 with
  `_version` <v> (`build_match._visit_rows`: `carried_rows`, `rows_before`, `check_runs`): the relation's command line,
  the visit brief (`maturation.ingame_to_run`, so `./pipe why`), the Stage 6 exit (visit 1 carries it), the build match
  (`check_visit`), the walk (`walk_owed`, `unrun_owed`) and the window's red deciders (`visit_first.red_deciders`). A row
  of visit 0 is never a row of the visit now (`_visit` is 0). (Measured 2026-11-30: GimmeSomeSlack 0.3.0 read "214
  check(s), 2 touched, 212 with no row, 0 untouched"; with this, 221 checks: 188 touched, 12 with no row (run by no
  version), 21 untouched; item RIMMANDRAKE_CARRY_INGAME_ROWS_ACROSS_VERSION_OPEN_ALL_RERUN.)
- **newest-row-of-any-version-decides.** The set-aside versions are read oldest first by semantic version (0.9.0 before
  0.10.0), each version's visits in order, so the newest row of any version decides its check: a newest FAIL runs again,
  and a spoiled run (ENVIRONMENT FAULT, APPARATUS FAULT) never replaces a row that is not spoiled (`live_kinds.later`).
- **new-or-changed-check-in-the-version-runs.** A check new in the version has no row and runs; a check whose test-table
  entry changed what it runs since its row's commit runs (spec-change-reruns); a carried row whose commit git cannot
  resolve is unreadable alone and runs, and the other checks keep their answers.
- **early-row-before-the-version-opened-is-the-earlier-versions.** An early row (`version/in_game/early_rows.jsonl`) made
  before the version opened (the stage record's `seeded.at` from next-version) is a row of the version it opened from,
  never one of this version's visit of the same `before_visit` number; next-version now sets the file aside with the
  visits (`maturation.numbered_evidence`). (GimmeSomeSlack: two rows of 0.2.0 marked `before_visit` 5 stood in 0.3.0's
  folder.)
- **rows-from-several-builds.** Each row is related from its own commit: rows made on two earlier commits are judged
  apart.
- **a-path-outside-the-repo-is-not-in-the-change.** A declared path outside the repository (absolute, a drive path, or
  with `..`) is left out of the change git lists, so it never makes the relation unreadable; a check that declares only
  such paths is unreadable alone and reruns.
- **walk-not-the-source-is-one-deploy.** When the deployed walk folder is not the current source (its `.srchash`
  differs from the source's), the build match names one act, a deploy, and reruns no check for it.
  A stamp that agrees beside a DLL whose bytes are not the source's owes the same deploy.
- **stale-walk-folder-still-reads-the-source-change.** While that deploy is owed, a row made on the folder's own build
  counts only when the change to the source does not touch its check and can be read. (Measured 2026-11-23:
  GimmeSomeSlack visit 1 read "206 count, 0 to run" while the relation read 206 touched; item
  RIMMANDRAKE_JUDGE_ROWS_BY_SOURCE_WHILE_WALK_FOLDER_STALE.)
- **tier-list-of-any-install-here-counts.** A row does not name the install it ran on, so a minimal-list row's list is
  compared with the tier's list on this process's install, then on the machine's other game install. The list as either
  install gives it counts. A mismatch on both goes to the mod-list relation. (Measured 2026-11-23: 37 ArchSmall rows of
  Pyrelands visit 7 read "to run" against ArchBig's older About.xml; item
  RIMMANDRAKE_READ_TIER_LIST_FROM_EVERY_GAME_INSTALL_HERE.)
- **mod-list-only-reruns-related-rows.** A package joining or leaving the reference list owes only rows that read or
  exercise it. Every check reads the mod itself, its declared dependencies, and the mods named by its XML guards or
  small-list `also` entries. Extra reads come from the check's or its scene's `mods`. An unreadable old or new list,
  or a membership change with an unreadable mod read list, owes the row and names the cause. A list with the same members
  in a different order still owes the row. The tick and the next visit apply the same membership rule when the
  published small list changes, or the check names a different tier.
- **full-list-is-the-mods-the-game-can-load.** The identity of a full-list row lists the packages of ModsConfig that
  the machine has installed, because the game loads only those and a save names only those. A package left out is named
  in `not_installed`. A scan that fails leaves the list whole and gives the reason. (Measured 2026-11-23: koth.isid was
  in ModsConfig and not installed, so ExplosiveKnockback visit 4 read 315 mods against the save's 314; item
  RIMMANDRAKE_DROP_UNINSTALLED_MOD_FROM_FULL_LIST_IDENTITY_KOTH.)
- **python-imports-read-once-per-commit.** In one relation, the imports of a Python file at one commit are parsed once,
  however many checks declare or import that file: a git blob at a resolved commit never changes. (Measured
  2026-11-23: the tick's three relations parsed 1166 files for 107 checks, 86 s of a 204 s profiled tick; item
  RIMMANDRAKE_SLIM_TICK_MEMORY_PAGE_BUILD_HITS_ONE_GIG_TICK_TOOK_FIVE_MIN.)
- **commit-reads-shared-across-relations.** In one process, a file read at a full commit id, and the C# units parsed
  from it, are read once for every relation built with the same runner, until a caller empties the store (`forget`) or
  `relate` drops an old commit whose rows it has related (relation-holds-no-copy-per-old-commit): a blob at a full
  commit id never changes. A
  name that can move (`HEAD`, a branch) is resolved by each relation. (Measured 2026-11-25: `maturation_dispatch.py
  next --within 30m` builds the relations again on each of its 31 simulated ticks, 62 s of git reads each, and did
  not finish in 30 minutes; item RIMMANDRAKE_FIND_SLOW_PIPELINE_COMMANDS_HE_ASKED_FOR_INSTANT_ONES.)
- **python-read-once-per-content.** In one relation, a Python file of the mod is parsed once per file content (its git
  blob) for its symbols and once for its imports, however many old commits the rows stand on, as C# is
  (csharp-held-once-per-file-content); a file outside the mod is read once per commit. (Measured 2026-11-29 on a dry
  tick's state: the relations made 4,005 symbol parses and 2,348 import parses for a few dozen scene files, about half
  of their CPU; their CPU went from 72 to 48 s; item RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG, whose
  outcome check also bounds the tick's median wall.)
- **csharp-held-once-per-file-content.** In one relation, a C# file of the mod is read and parsed once per file content
  (its git blob, from one `ls-tree` of the mod at each commit), however many commits the rows stand on; a file outside
  the mod is read once per commit. The answer is the same as a read per commit. Ten times the commits raise the
  relation's peak by under half (the margin is the added checks and rows). (Measured 2026-11-28: FlowWorks' rows stood on
  9 commits, and one tick's relation held 3,290 parsed (commit, file) pairs of 489 distinct contents, about 830 MB; every
  tick reached its 1 GB limit with up to 1 GB of swap; item RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG.)
- **tick-frees-the-shared-store-after-each-mod.** The tick's `gather` empties the shared store (`forget`) after each mod's
  facts, so one mod's reads never stay beside the next mod's whole-ledger fold. The forecast gathers once and then
  shares its answers across its simulated ticks (repeated-relation-reads-nothing-again). (Measured 2026-11-28: 170 MB of
  FlowWorks' parses were held while GimmeSomeSlack's certificate read and replayed the whole ledger, 215 MB more.)
- **relation-holds-no-copy-per-old-commit.** `relate` relates the rows one old commit at a time (oldest first, so that
  neighbours share their contents) and then drops that commit's reads and parses, in the relation and in the shared
  store, keeping the contents that the commit now or the next old commit holds: a relation holds the commit now and one
  old commit, so its peak does not grow with the number of old commits whose files differ. Each row answers as it does
  in a relation of its own, and the answer lists keep the table's order. (Measured 2026-11-29 on Archmagi: a dry tick's
  two FlowWorks relations stood on 13 and 19 old commits and held 406 MB of parsed units and texts at the tick's peak;
  launching ticks reached the 1 GB limit again; with the drop, the dry tick's largest RSS went from 581 to 436 MB at the
  same wall time; item RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG.)
- **csharp-parse-leaves-no-cycle.** A C# file's parse (`cs_units`) leaves no reference cycle, so a dropped parse is freed
  by its last reference, not at a later cyclic collection that a large heap seldom runs. (Measured 2026-11-29: the
  nested helpers held the text and every unit through their cells; one parse left 580 objects for the collector.)
- **csharp-parses-share-their-words.** The parses that a relation holds share each word (one interned string) and each
  set of call arities (one frozen set), however many units name it. (Measured 2026-11-29: after the drop of old commits,
  FlowWorks' parses at the commit now still held 261 MB of the dry tick's 422 MB traced peak, 121 MB of it per-unit
  call sets; the 554 FlowWorks C# files' parses held 124.6 MB before and 56.9 MB after.)
- **repeated-relation-reads-nothing-again.** A second `relate` in the process with the same commit now (a full id), the
  same table, the same rows' commits, the same declarations file and the same flags answers from the first, as a copy,
  with no git read but the one that resolves HEAD. A changed declarations file or a new commit now relates again. (The
  forecast relates the same rows on each of its simulated ticks; without this, the drop above would make it read every
  old commit again on each.)
- **tick-uses-deploy-build-without-walking.** A compose apply replaces the build stamp with the hash of the actual
  deployed folder, including held or extra files. Dispatch reuses a valid stamp for that installation and folder
  without enumerating its tree. Missing or invalid stamps, including older installs before their first stamped apply,
  fall back to the direct read. An explicit build check or advancement still verifies the current tree.
- **own-scene-script-is-read-whole.** A declared Python file that is the check's own script (named for the check, its
  `entry` or its `scenario`) is read whole: the scene library calls its collect()/decide() by convention, so a change
  anywhere in it relates. The shared file an `entry` lives in is not read whole: its entry is the seed there (F1 of the
  in-game grill, design/specs/2026-12-05-in-game-acceptance-grill; owner order of 2026-12-05, void only the scenes a
  change touches).
- **python-guarded-block-relates-by-name.** The branches of a top-level `if` that defines a function or class (scenes
  under `if Suite is not None:`) relate by name as top-level statements do; the `if`'s test, and any other statement in
  the block, stays module setup, so a change there relates to every check of the file. A name bound in more than one
  place of such a block (in both branches) is one symbol, and a change to any of its bindings touches it. (DirectSun,
  2026-12-13: a change to two scenes and one new helper of live_direct_sun_scenes.py read 16 of 18 checks as having no
  readable relation; with this, 8 touched, 0 unreadable, 10 untouched.)
- **declaration-edit-relates-under-both-declarations.** A test-table entry whose only change is what it declares
  (`reads`, `exercises`) runs the same scene: it relates under the union of its old and new declarations, never as a
  changed check (Ignition's c3c3acdd narrowed every live check's `reads` and voided 17 of 17; after, 0).
- **part-file-follows-what-the-other-declared-csharp-calls.** A C# file that a check declares by some of its parts
  (`F.cs::Type,member`) also holds the members that the check's other declared C# names there, to a fixed point across
  its part files, as `~` does: declaring a file by parts never relates less than leaving it undeclared (Graffiti's
  re-key plan, 2026-12-05: `sc_weathered_raid_mark` declared `Filth_Mark` whole, whose `MakeMark` calls
  `GraffitiSocial.Notify_WentOver`, and `GraffitiSocial.cs` by other parts, so that change kept its PASS;
  design/specs/2026-12-05-graffiti-adversary/predictions.md). An engine-called member still counts only on a declared
  type or under `~`.

Later lists beside this page: `polish.md`.
- **one-status-read-starts-a-few-git-processes.** One `relate` starts git by the old commit, never by the file, the check
  or the commit name: a tree read of the mod for each commit (a folder of a tree already read is cut from it), one
  `cat-file --batch` for the text files of that tree and one for the files outside the mod that the checks declare, one
  `diff` for each commit pair, one `cat-file --batch-check` for every commit name, and one `rev-list` for every
  ancestry pair. A file a read tree does not list is absent and starts no `git show`. (Measured 2026-12-06: `./pipe why
  Pyrelands` in its in-game visit started 412 git processes, 244 of them `git show`, 70 `rev-parse` and 42 `merge-base`.)
- **the-kept-answer-equals-the-fresh-answer.** `relate` keeps its answer in the clone's `.git/rm_relate/` (one file per
  question, replaced whole), so that the next tick, a new process, reads it and relates nothing. The answer kept at commit A
  stands at commit B when no file that the relation read (every `Git.tree`, `blob`, `show` and `changed` at the commit, as
  recorded in `Git.reads`) differs between A and B (`git diff --name-only A B`), and the ancestry questions it asked still
  read the same; it is then the answer that a fresh relation at B gives, with B as the commit now. A file read that the
  recorder does not see makes the answer unkept, never kept. Measured 2026-12-07: with every mod held, three relations cost
  55 s of a 143 s tick; the next tick on an unchanged state reads them in 0.1 s each.
- **a-kept-answer-stands-only-for-the-same-question.** The question is the test table, the commit of each row, the
  declarations file (`exercises.json`), the mod's code homes, the code of the relation (`rerun_relation.py`,
  `declaration_check.py`, `mod_built.py`) and the flags. Another value of any is another question, computed. A row made
  at the commit the answer was kept at (or at the commit now) is related by the shortcut `old == new`, which the other
  commit does not share: the answer is computed again. A commit named by a short id or a branch must name the same commit.
  A kept file that cannot be read is no answer. Nothing is kept for a runner that is not git, a clone with no `.git`
  folder, or `RM_RELATE_DISK=0`. Files not asked for in three days are removed.
- **batched-git-reads-equal-the-per-file-reads.** The batched reads (`Git.revs`, a tree read with its read-ahead, `Git.want`,
  `Git.is_ancestor`) answer what one `git rev-parse --verify`, `git show` and `git merge-base --is-ancestor` answer for each
  name, file and pair, including a missing file, a commit git does not know, an empty file and a file that is not UTF-8;
  a read that fails is None, never empty text, and a pair that the batch cannot answer is asked alone.
- **blob-parses-are-kept-across-processes.** Each mod git blob's parse (`py_symbols`, `py_imports`, `cs_units`) is kept
  in `.git/rm_relate_blobs/`, keyed by blob id and scoped by `rerun_relation.py` and `sys.version_info[:3]`. Files are
  replaced whole and removed after three unused days. When a mod edit misses the whole-answer cache, a new process loads
  unchanged old blobs with zero reparses and matches the fresh answer. Loaded C# units keep interned words, shared arity
  frozensets, zero reference cycles and the same `Git.reads`. A corrupt, unreadable or version-mismatched file falls back
  to parsing. Nothing is kept or read for a non-git runner, a clone without `.git`, `RM_RELATE_DISK=0`, or
  `RM_PARSE_DISK=0`.
- **a-kept-parse-is-tagged-with-the-code-the-process-runs.** A kept parse (`.git/rm_relate_blobs/`) and a kept answer
  (`.git/rm_relate/`) carry the digest of the code files (`rerun_relation.py`, `declaration_check.py`, `mod_built.py`) as
  the process read them when it imported `rerun_relation`, never the digest of the files on disk at the moment of the
  keeping. A clone that pulls a new `rerun_relation.py` while a process still runs the old one does not tag the old
  parser's output with the new parser's tag. The danger: 135 kept parses made by an old parser under the new tag (dispatch
  clone, 2026-12-12 15:29:41) read a `__main__` guard as module setup, so 189 checks of GimmeSomeSlack read "changed shared
  module setup" and the tick sent the mod back to Stage 6 for them, from a clone whose cache was clean on every other
  machine. Test: `t_a_kept_parse_is_tagged_with_the_code_the_process_runs`.
- **python-blob-is-parsed-once-for-imports-and-symbols.** In a relation with no disk parse cache, a Python blob read by
  `py_closure` and `_touches` is passed to `ast.parse` once per distinct blob, not twice. The relation reuses the parsed
  AST transiently and clears it when `drop` or `_relate` finishes. The `py_changed`, `py_reach` and `relate` answers stay
  unchanged.
