# A certificate stamp covers the production code a test runs

Code: `src/RimMandrake/rimflow/judge_certificate.py`, the functions `test_paths`, `test_build`, `_test_program`,
`_csproj_compiles`, `_mod_dir`, `_tree_files`, `_scoped` (and `certify`'s memo), `run_offline`, `_only_split` and
`_batches`. Tests: `src/RimMandrake/rimflow/selftest_certificate_stamps_production.py`. Item:
`RIMMANDRAKE_STAMP_CERTIFICATE_WITH_PRODUCTION_CODE_NOT_ONLY_READS`.

A test's stamp (`runs_today.build`) is `test_build` of the test at the moment its run started. The certificate's
`ran_on_this_build` clause compares that stamp with `test_build` now. Before this page, `test_build` hashed only the
test's `reads` and its own `file`. FlowWorks, 2026-12-05: 32 C# SelfTest rows that decide a bar declared only SelfTest `.cs`, and 45
Python bar deciders declared only their own file. After a production change, their old PASS still read
`ran_on_this_build`, so the certificate could pass a stale PASS at the blind exit.

## What it accepts

- A test entry with `reads` (repo-relative files or folders) and `file`, as before. A read under
  `infrastructure/state/ledger/` is left out (append-only).
- A C# test program: a `.csproj` with `<OutputType>Exe</OutputType>`. Its `<Compile Include>` items (globs expanded;
  every `.cs` under its folder when `EnableDefaultCompileItems` is not false) and its `<ProjectReference>` projects, to a
  fixed point, read lexically. XML comments are left out. A `Remove` or a condition is not read, so the list can only be
  too wide.
- A mod folder: `src/<tier>/<Mod>` with an `About/About.xml`.

## What the build covers

- The declared reads and file.
- For a declared `.cs` whose nearest `.csproj` (walking up to the root) is a test program: every file in the lexical compile
  set described above, and the project file. The SelfTest is one exe, and its runner names every check. So a type-name closure from
  one check reaches all of the program (measured: each of the 32 FlowWorks C# rows reached all 129 production files).
- For a declared `.cs` in a `SelfTest` folder with no `.csproj` above it: every `.cs` under the nearest `Source` folder.
- When every path above is a test file (`selftest_*`, `test_*`, or in a `SelfTest*`/`tests` folder): the whole mod
  folder but media and build folders. What such a check reads cannot be read (it globs `Defs` and `Source`), so any
  change of the mod stales it (root `CLAUDE.md` §After a change: a check whose relation cannot be read runs again).
  Declaring its reads narrows it.
- A declared `.cs` of a shipped (Library) project adds nothing: the declaration is precise there.
- Media (`.png`, `.wav`, ...) never count in mod or general folder reads: a slim clone holds none, and both clones must
  give one id. Only an explicit `Textures/` or `Sounds/` directory read still hashes media.

## Failures it does not survive

- A C# check that compiles production through a path that is not a `<Compile>` item or a `<ProjectReference>` (a
  `<Import>` of another props file that adds items).
- A Python check that declares one production file and reads others it does not declare. Its declaration is the
  contract.
- A batched run whose union passes while one member's own `--only` list matches no case. The stamp says `batch`.

## Promises

- **test-build-counts-the-test-program.** A row that declares only SelfTest `.cs` is stale after a change of a
  production file in the lexical compile set or of the project file. Changes to undeclared files outside that set
  leave the stamp unchanged. Files in the set that are excluded by MSBuild can still stale the stamp.
- **test-build-counts-source-without-project.** With no `.csproj` above a declared SelfTest `.cs`, a change of any `.cs`
  under the nearest `Source` folder stales it.
- **test-build-keeps-a-production-declaration.** A test that declares a production file is not staled by another file
  of the mod. A declared `.cs` of a shipped project adds nothing.
- **test-build-stamps-the-mod-for-test-files.** A test that declares only test files is stale after any change of its
  mod folder. A media file changes nothing, and a slim clone gives the same id as a full one.
- **test-build-skips-media-in-declared-dirs.** A test that declares a mod or general folder in `reads` (or as its
  directory `file`) skips `MEDIA_EXT` files, so a slim clone and a full clone give the same id, while an explicit
  `Textures/` or `Sounds/` directory read still hashes media.
- **reads-suffix-two-ticks-unchanged.** A test that declares whole folders and `reads_suffix` (a list of file endings)
  hashes only the files of those folders that end so; a file named in `reads` hashes whatever its ending, and a row
  with no `reads_suffix` hashes every file. Two ticks on a build whose only change is a file the check never reads
  read one stamp, so no second zero-token rerun is asked for. Evidence: Ignition's T_HANDOFF_CENSUS_OFFLINE declared
  four tenant folders but scans only `.cs` and `.xml`; Pyrelands `.py` commits staled it four times in 36 minutes
  (2026-12-10) and the blind look never started. Test `selftest_certificate_reads_suffix.py`.
- **runner-reads-head-bytes.** In a runner clone (`verified_pointer.py`: the pointer's pipeline code laid under a newer
  HEAD), `test_build` hashes each laid path as HEAD holds it (a path that HEAD lacks counts as missing; a file that HEAD
  holds and the pointer lacks counts in a declared folder), so the tick's reading equals the stamp that a plain clone at
  HEAD writes. A hand edit, whose bytes match no overlay entry, is hashed as it is on disk. `test_build(as_run=True)`,
  which `run_offline` and `tweak` stamp, hashes the bytes on disk: a run on the pointer's code never stamps HEAD's build.
  An unreadable overlay or HEAD hashes the bytes on disk and says so on stderr (a stale refusal, never a false pass).
  Evidence: WreckedMachines' T_SALVAGE_RULE and T_REPAIR_STATE_WALK read `src/RimMandrake/Utils/rmpaths.py`; the
  dispatch clone held it at the pointer's bytes, the zero-token rerun at HEAD found both fresh and published nothing,
  and six form repairs were filed (2026-12-11). Test `selftest_certificate_reads_head_in_runner.py`.
- **certify-memo-ends-with-the-call.** One `certify()` call reads each file once (a test program's list, a mod
  folder's hash), and a later call after a change sees the change. FlowWorks certifies in about 0.3 s.
- **run-offline-batches-only-lists.** Tests whose commands differ only in their `--only` case list run as one command
  with the union of the lists. Each is stamped with its own command, its own build and `batch`: the command that ran.
  FlowWorks' 32 C# rows ran 8,430 s one by one; its whole suite runs in 5-7 min.
- **run-offline-batch-red-runs-each-alone.** A batch that exits non-zero leaves each member to run alone, so a failure
  is read per test.
- **run-offline-runs-a-shared-command-once.** Rows that name one command (that no `--only` batch joins) run it once; each
  row is stamped with its own build and command, and a red run fails each of them. Evidence: GimmeSomeSlack's table has
  9 rows on `selftest_gimmesomeslack.py` and 10 on the same with `--no-export --aerial-only`; each ran 9 and 10 times,
  over 5 min each, and its rerun ran more than an hour (2026-12-12).

## Offline simulation

Yes: the selftest builds a fixture mod (About.xml, a Library and an Exe project, Defs, a texture) in a temp folder and
drives `test_build`, `certify` and `run_offline` with a fake runner. No dotnet runs.

Later lists beside this page: `polish.md` and `next_version.md` (none yet).
