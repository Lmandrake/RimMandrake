# Census: test declarations that name a whole unit (2026-12-04)

Item `RIMMANDRAKE_GUARD_TESTS_NAME_THEIR_PART_NOT_A_WHOLE_UNIT`. The guard and its rules: `boundary.md` beside this
page. The owner's order, 4:24 PM PST 2026-12-04: "I keep seeing that even modern mods and tickets are being made that
connect every test with a whole unit. We need to pause and make sure tests are clearly indicated only for specific
areas, systems, lines, etc. so that delta test running is beneficial. WE KNOW THIS ALREADY. Make a guard for this."

A whole unit is `*`, a folder (a mod folder, a source folder or any other folder; a folder is one that the disk or git
holds, so a folder of only pictures counts on a slim clone too), a glob that takes a whole folder
(`dir/*`, `dir/**`, `dir/*.py`) or a whole tree (`*.md`, `src/*.cs`), a full-list check (kind `live_full`), or a command
that runs a whole suite (`run_selftests.py` with no `--only`, `unittest discover`, pytest on a folder). The exact rule
is `whole_kind` and `suite_command` in `src/RimMandrake/rimflow/tests_name_their_part.py`.

## The command that makes each count

Every count below is one run of one command (measured on the run's clone, origin/main `ac63f7145a8` plus this run's
changes, 2026-12-04):

    python3 src/RimMandrake/rimflow/tests_name_their_part.py census

It reads each declaration file of each place, and the `file` and `spawn` events of the ledger shards since
`--since` (default 2026-11-27). The last line gives the size of the list of old entries per mod.

## Mod test tables and exercises.json

A test-table row is `offline` when its kind is `offline`; every other kind (live_minimal, live_probe, look,
exploration, record) is counted `live`. `entries` counts the paths of `reads`, `exercises` and `file`.

| place | mod | side | checks | entries | whole entries | checks with a whole entry | kinds of whole unit |
|---|---|---|---|---|---|---|---|
| test_table | ExplosiveKnockback | live | 67 | 308 | 0 | 0 | - |
| test_table | ExplosiveKnockback | offline | 36 | 109 | 3 | 2 | mod folder 1, whole tree 2 |
| test_table | FlowWorks | live | 65 | 194 | 7 | 7 | folder 1, source folder 6 |
| test_table | FlowWorks | offline | 146 | 413 | 16 | 10 | folder 7, source folder 9 |
| test_table | GimmeSomeSlack | live | 229 | 777 | 0 | 0 | - |
| test_table | GimmeSomeSlack | offline | 61 | 1108 | 6 | 4 | folder 5, source folder 1 |
| test_table | Graffiti | live | 32 | 65 | 0 | 0 | - |
| test_table | Graffiti | offline | 14 | 41 | 0 | 0 | - |
| test_table | Ignition | live | 18 | 143 | 0 | 0 | - |
| test_table | Ignition | offline | 5 | 21 | 3 | 3 | folder 1, source folder 1, whole suite 1 |
| test_table | LeaningScrub | live | 79 | 158 | 0 | 0 | - |
| test_table | LeaningScrub | offline | 14 | 28 | 0 | 0 | - |
| test_table | Pyrelands | live | 44 | 123 | 4 | 2 | folder 3, source folder 1 |
| test_table | Pyrelands | offline | 38 | 160 | 31 | 18 | folder 25, source folder 5, whole tree 1 |
| test_table | WreckedMachines | live | 27 | 80 | 27 | 27 | mod folder 27 |
| test_table | WreckedMachines | offline | 16 | 70 | 33 | 11 | folder 19, mod folder 7, source folder 7 |
| exercises | FlowWorks | - | 33 | 856 | 41 | 17 | folder 26, source folder 15 |
| exercises | GimmeSomeSlack | - | 204 | 6415 | 2 | 2 | everything 2 (both with `whole_why` now) |
| exercises | Ignition | - | 18 | 506 | 2 | 1 | source folder 2 (sc_settings: `Game/` and `Kernel/`) |
| exercises | Pyrelands | - | 40 | 365 | 1 | 1 | everything 1 (P_mapgen_log, with `whole_why` now) |

Before this run, Pyrelands' exercises.json held 5 whole entries in 5 checks and GimmeSomeSlack's held 2 (see "Narrowed
in this run").

## The door: pipeline test rows and ./publish whole-tree checks

| place | rows | inputs | whole inputs | rows with a whole input | kinds |
|---|---|---|---|---|---|
| `src/RimMandrake/Utils/pipeline_tests.d/tests/` (`inputs`) | 269 | 1073 | 59 | 28 | folder 58, whole tree 1 |
| `src/RimMandrake/Utils/publish_tree_checks.json` (`inputs`) | 34 | 249 | 129 | 32 | folder 48, whole tree 80, everything 1 |

A pipeline test with no `inputs` is related by what it imports (`publish.py` follows them), so it is narrow by its
derivation. Most whole-tree checks are lints that read every file of a class on purpose (a prose lint, a source scan);
each states that in `whole_why` when it is next changed, or stays on the list. The guard's own tree check carries its
`whole_why` (it reads every pipeline test row).

## Acceptance tests of the tickets filed since 2026-11-27

The `file` and `spawn` events of the ledger, classed by `acceptance()` (the title's `Acceptance test:` part and the
`--effect` check):

| class | count | meaning |
|---|---|---|
| named | 751 | names one runnable test, a test file, a `cmd:` or `path-has:` check |
| case | 68 | one case in words (red before, green after), no file named |
| suite | 0 | a whole suite (`run_selftests.py` run whole, "all selftests pass") |
| stated_none | 176 | `Acceptance test: none, <reason>` |
| missing | 410 | no acceptance test and no check (149 of them are owed acts, kind `owed`; 7 alarms; 4 findings) |

So on tickets the whole-suite form is measured at zero in this window, and the gap is the missing test. `rimflow file`
and `spawn` now mark a missing or whole-suite test with a `TEST SCOPE:` fault on the filing event, field
`test_scope` (kinds owed, alarm, finding, review and art owe no code test and are not marked).

## The generators and tools that write such entries

| writer | what it declares | guard now |
|---|---|---|
| agent edits of a test table, exercises.json, a pipeline row or the tree-check list (Write, Edit) | every field | the edit hook `.claude/hooks/declaration_names_part.py` returns the fault to the run |
| `shared_lists.py add-test --input` | a pipeline row's inputs | refused unless `--whole-why` |
| `design/concepts/GimmeSomeSlack/version/make_test_table.py` | GimmeSomeSlack's table | `refuse_rows` before its write |
| `src/RimMandrake/Ignition/make_test_table.py` | Ignition's table (live reads already narrow, c3c3acddd83) | not changed: Ignition's visit 2 is live and this run changes no Ignition file; `./publish` guards its output (polish line) |
| `design/concepts/FlowWorks/version/advance_scripts/make_table.py`, `design/concepts/ExplosiveKnockback/version/pilot_throwaway/*.py` | the table of a version that is passed or off | not changed: throwaway scripts of one version; `./publish` guards what they write |
| `live_plan.py draft`, `scene.py` | no `reads` or `exercises` (measured: neither names those fields) | nothing to guard |
| role files `fast_add.md`, `designer_scene_contract.md`, `builder.md`, `list_shape.md` | the instructions a run follows | one sentence each, pointing at `boundary.md` |
| `rimflow file`, `rimflow spawn` | a ticket's acceptance test | the `test_scope` field of the filing event |

Every writer above lands through `./publish`, whose tree check `tests_name_their_part.py check` reads every
declaration file when one changes.

## The acceptance test, red on the parent and green after (measured 2026-12-04)

A planted row `sc_planted_whole` (kind live_minimal, `reads: ["src/RimMandrake/Pyrelands/Source/"]`) in Pyrelands'
test table:

- On the parent, the two door checks that a change of a test table selects
  (`src/RimMandrake/rimflow/scene_size_tree_check.py`, `src/RimMandrake/Utils/selftest_chain_rows_left_table.py`) both
  exit 0: the row lands with no refusal.
- After: `tests_name_their_part.py check` exits 1 with `REFUSED design/concepts/Pyrelands/version/test_table.json
  sc_planted_whole reads: 'src/RimMandrake/Pyrelands/Source/' names a whole source folder. Path to pass: ...`.
- The same row with `reads: ["src/RimMandrake/Pyrelands/Source/PyrelandsAshField.cs::PyrelandsAshField"]` exits 0.

The planted row was removed after the reading.

## Narrowed in this run (no run key moves)

`exercises.json` is not a run key (`rerun_relation.RUN_KEYS` reads the test-table row), so these edits send no row back:

- Pyrelands: `src/RimMandrake/_Shared/FlowWorksIrrigation/` (in sc_ash_watered, sc_burn_compounds, sc_grass_regreens)
  became its three files, and `src/RimMandrake/_Shared/FlowWorksShovels/` (sc_sand_shovel) its one file. Today the
  relation is the same: `declaration_check.py --mod Pyrelands` and `rerun_relation.py --mod Pyrelands` print the same
  bytes before and after. A new file in those folders no longer relates to these checks.
- Pyrelands P_mapgen_log (`*`) and GimmeSomeSlack P_Z_log_budget and sc_save_reload_wire_down (`*`) truly read the
  whole mod (a log budget reads every line the mod writes): each now states that in `whole_why`.

## Left for the Conductor: narrowings that would send passed rows back

Each of these is a `reads` entry of a test-table row. `reads` is a run key, so a narrowing sends the row back once
(cost: one offline run of an offline row; one in-game run of a live row on the mod's next visit). Many of them are
censuses or lints that truly read the whole folder: those need `whole_why`, which is no run key and sends nothing back.

| mod | side | row | entries | cost of a narrowing |
|---|---|---|---|---|
| GimmeSomeSlack | offline | T_CORD_ENTRY_CENSUS | `src/RimMandrake/FlowWorks/Defs` | 1 offline rerun |
| GimmeSomeSlack | offline | T_NO_HOSE | `GimmeSomeSlack/Defs`, `GimmeSomeSlack/Source`, `GimmeSomeSlack/Textures` | 1 offline rerun |
| GimmeSomeSlack | offline | T_STUB_ART_CENSUS, T_LOOK_ICONS_OFFLINE | a `Textures` folder each (art censuses: `whole_why`) | none with `whole_why`; 2 offline reruns if narrowed |
| Pyrelands | live | RECORD_ART_SHEET | `infrastructure/state/ledger/events/` | 1 live row |
| Pyrelands | live | sc_smoke_weather_chokes | `Pyrelands/Defs`, `Pyrelands/Source` | 1 in-game run |
| Pyrelands | offline | 18 rows, 31 entries (T_BARBSLINGER, T_CONDITIONS_NOT_BIOME_OFFLINE, T_CRESTFEATHER_OWN_ART_OFFLINE, T_CUT_STAYS_CUT, T_DEFS_OFFLINE, T_FH_CRESTFEATHER, T_FH_LETTER, T_LINT, T_PREINIT_ENDJOB_OFFLINE, T_REVIEW_MAP, T_ROUND6_GAPS, T_SELF_CONTAINED_OFFLINE, T_SETTINGS_SWEEP_OFFLINE, T_SMOKE_WEATHER_ACCEPT, T_TRACKS, T_ULLAI_HERD_MIGRATES, T_VENOM_DOSE, T_VENOM_STAGING) | folders (Defs, Textures, Languages, Patches, Source...) | 18 offline reruns |
| ExplosiveKnockback | offline | T_CENSUS | `src/RimMandrake (every storage ThingDef)` | a census of every def: `whole_why`, no rerun |
| ExplosiveKnockback | offline | T_GAS_TAG_CENSUS | `src/RimMandrake (Gas ThingDefs and gas grids)`, `src/RimMandrake/Cauldron` | a census: `whole_why`, no rerun |

FlowWorks (off by pipe) and WreckedMachines (off by pipe) narrow their 64 and 59 listed entries when each next
advances; the held mods are not touched.

## The list of old entries

`whole_unit_list.json` beside this page: 359 entries. Per place: ExplosiveKnockback 3, FlowWorks 64, GimmeSomeSlack 6,
Ignition 5, Pyrelands 34, WreckedMachines 60, pipeline_tests.d 59, publish_tree_checks 128. The guard refuses a new
entry on it. `tests_name_their_part.py prune` drops each entry that no declaration holds any more.
