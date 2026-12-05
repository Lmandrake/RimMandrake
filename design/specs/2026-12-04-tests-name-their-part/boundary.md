# BOUNDARY: tests name their part (`tests_name_their_part.py`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/tests_name_their_part.py`, `.claude/hooks/declaration_names_part.py`, the `add-test`
refusal of `src/RimMandrake/Utils/shared_lists.py`, `cli._test_scope` in `src/RimMandrake/rimflow/cli.py`. Item
`RIMMANDRAKE_GUARD_TESTS_NAME_THEIR_PART_NOT_A_WHOLE_UNIT`. Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_tests_name_their_part.py`. Census: `census.md` beside this page.

A check that declares a whole unit is related to every change in that unit (`rerun_relation.py`), so a delta run buys
nothing for it. On 2026-12-04 one ash fix sent all 17 Ignition live checks back, because each declared the whole
`Source/` folder. Rule: `CLAUDE.md` §After a change, only the checks that the change touches run again.

## The narrow form

A test declares the files that it reads: a C# file by its parts (`F.cs::Type,member`, `F.cs::~`), a family of files by
a glob with a name in it (`Utils/scene*`). A check's C# goes in `design/concepts/<Mod>/version/exercises.json`; find
the C# that its scene names with `python3 src/RimMandrake/rimflow/declaration_check.py --mod <Mod> --recall`. A ticket's
acceptance test names one test file or one case (`run_selftests.py --only <test>`, `cmd:python3 <the test file>`).

A check that truly reads a whole unit (a check of the whole load of the mod, a log budget, a lint of every file) says
so with its reason in `whole_why`: on the test-table row, on the pipeline test row, on the tree check, or in
`exercises.json` as `whole_why.<check id>` (a chain: `whole_why."chain:<name>"`).

## ACCEPTS (the only inputs this is built for)

- **the-four-places.** Each mod's `version/test_table.json` (`reads`, `exercises`, `file`, `kind`, `command`),
  `version/exercises.json` (`checks`, `chains`), the rows of `src/RimMandrake/Utils/pipeline_tests.d/tests/`
  (`inputs`) and `src/RimMandrake/Utils/publish_tree_checks.json` (`inputs`). A row of `previous/` versions is not read.
- **a-path-as-the-relation-reads-it.** A declared path is read as `rerun_relation.py` reads it: prose in brackets and
  parts dropped, a path outside the repo relating to nothing. A path that is neither a glob nor ends in `/` is a folder
  when the disk holds a folder there or git tracks a file under it (a slim clone holds no media, so a folder of only
  pictures is missing from its disk).
- **a-ticket-title-and-check.** A ticket's acceptance test is the text after `Acceptance test:` in its title, and its
  `--effect` check.

## DOES NOT SURVIVE (not handled)

- **a-family-glob-over-a-whole-tree.** `design/specs/*/boundary.md` reads as narrow (it has a name in it), though it
  takes every boundary page. Only the forms of the rule above are whole.
- **a-wrong-reason.** A `whole_why` is not judged: any reason that is not empty passes. A reader of the change judges it.
- **a-generator-run-outside-the-edit-tools.** A generator that writes a table through Bash is not seen by the edit
  hook. `./publish` reads its output in the same run. Only the GimmeSomeSlack generator calls `refuse_rows` itself.
- **a-folder-deleted-from-disk.** A declared folder path with no trailing `/` that no longer exists on disk reads as a
  file (narrow).
- **a-prose-case.** A ticket whose acceptance test is one case in words, with no file named, is not marked; a work run
  makes it runnable at intake.

## PROMISES (each one is owed a test of the same name)

- **whole-units-read-right.** `*` is everything; a folder is a whole mod folder, source folder or folder; a glob whose
  last part is only wildcards and an extension is a whole folder, and one whose first or second part is only
  wildcards and an extension is a whole tree (a char class counts as one letter, so `*[Rr][Aa][Ll][Pp][Hh]*` is a
  family); a tracked folder that the disk lacks is a folder; a file, a file by parts, `none`, a family glob and a path outside the repo are narrow. A command is a whole
  suite when it runs `run_selftests.py` as the program with no `--only`, `unittest discover`, or pytest on a folder.
- **an-old-listed-entry-nobody-changed-stays-green.** A whole entry on the list, in a table nobody changed, passes.
- **a-commit-that-touches-no-declaration-stays-green.** A change to no declaration file passes.
- **a-new-row-that-reads-a-whole-source-folder-is-refused-with-its-path-to-pass.** A new row that reads a whole source
  folder is refused, one REFUSED line per entry, naming the file, the check, the field, the entry and the kind, with the
  narrow form, the `declaration_check.py --mod <Mod> --recall` command and the `whole_why` route. The same row with a file
  by parts passes. The one-file check (`file <path>`, the hook's) reads the same rule.
- **a-new-whole-entry-on-a-listed-check-is-refused.** The list holds entries, not checks: a new whole entry on a check
  that has a listed entry is refused.
- **a-whole-why-is-accepted.** A whole entry with a reason in `whole_why` (on the row, in `exercises.json` by check id,
  on a tree check) passes; a reason of only spaces is no reason.
- **exercises-and-chains-are-read.** A whole entry in `exercises.json`'s `checks` or in a chain's `exercises` is
  refused, named `<check id>` or `chain:<name>`.
- **door-inputs-are-read.** A pipeline test row or a tree check whose `inputs` name a whole folder or tree is refused;
  a family glob passes.
- **the-list-only-gets-shorter.** An entry on the list now that is not on the base commit's list is refused. A shorter
  list passes. A listed entry that no declaration holds is a NOTE that names `prune`, never a refusal; `prune` drops it,
  and a census run on an existing list takes no new entry onto it.
- **a-base-with-no-list-is-the-commit-that-makes-it.** When the base commit holds no list, its growth is not read.
- **could-not-look-is-exit-two.** A base that git cannot resolve, or a declaration file that does not parse, prints
  COULD NOT LOOK with its cause and exits 2, never 0 and never 1.
- **the-tools-that-add-rows-refuse.** `refuse_rows` returns the refusal of a generator's new whole row and nothing for a
  listed old row. `shared_lists.py add-test` with a whole `--input` exits 1 with the REFUSED line and writes nothing;
  with `--whole-why` it writes the row.
- **the-edit-hook-returns-the-fault-to-the-run.** After a Write or Edit of a declaration file with a new whole entry,
  the hook exits 2 with the REFUSED lines on stderr (the edit stands). Any other file, and an input that does not read,
  exit 0.
- **the-census-counts-each-place.** The census counts checks, entries, whole entries and checks with a whole entry for
  each mod's table (live and offline apart), each exercises.json, and the door's two places.
- **a-ticket-names-one-test-or-is-marked.** A ticket's acceptance test is classed named, case, suite, stated_none or
  missing. `rimflow file` and `spawn` file a suite or missing one anyway, print the fault with its narrow form, and mark
  the filing event with it (`test_scope`, which the item packet shows as `TEST SCOPE: ...`). A named test, a case, a stated none, and the kinds owed, alarm, finding, review and
  art are not marked.
- **the-guard-sees-its-planted-faults.** Three faults planted in the guard (a folder read as narrow, the list read by
  check instead of by entry, the list's growth unread) each turn a case of this page red.

## Where it runs

- `./publish`: the tree check `tests_name_their_part.py check` (`src/RimMandrake/Utils/publish_tree_checks.json`),
  selected when a declaration file or the list changes. A refusal is a fault of form: it returns to the run with its path
  to pass, the run narrows the entry (or writes `whole_why`) and publishes again. It never pauses a mod, voids a run or
  waits for a hand.
- The edit: `.claude/hooks/declaration_names_part.py` (PostToolUse, Write|Edit|MultiEdit).
- The tools that add rows: `shared_lists.py add-test`, `refuse_rows` in a generator.
- Tickets: `rimflow file` and `spawn` (the `test_scope` field of the filing event); the work run that first reads a marked ticket records
  its narrow check with `rimflow shape` before the work (`src/RimMandrake/rimflow/roles/list_shape.md`).

Later lists beside this page: `polish.md`.
