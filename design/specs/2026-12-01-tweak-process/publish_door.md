# Publish door examination for Tweak

Examined by Gemini on 2026-12-01 for item `RIMMANDRAKE_BUILD_TWEAK_PROCESS_ONE_COMMAND_NO_FULL_REVIEW`. One page for the owner first; measured evidence below.

## One page: how a Tweak gets on the game without the door's test load

**What `./publish` actually costs a Tweak today [MEASURED].** A mod Tweak (art edit, XML number tune, or small C# + DLL + `.srchash` fix) does **not** run the 322 pipeline tests — `pipeline_checks` selects **0** tests for mod paths. Instead, the ordinary door hurts a Tweak in two different ways:

1. **Waste on every landing:** `publish.py` runs **all 32 whole-tree checks** (`publish_tree_checks.json`, 6 worker threads) because whole-tree checks have no per-file filter. For an art Tweak, **30 of 32 checks (93% of solo time)** cannot go red because of the edit; for an XML tune, **29 of 32 (90%)**; for a C# + DLL tune, **26 of 32 (87%)**. Across 78 real non-pipeline publishes on Archmagi (Nov 29–Dec 1), those 32 checks took **38 s median, up to 7.8 min** under load throttling.
2. **Queue starvation behind pipeline publishes:** because a mod Tweak is not Markdown-only, it joins the same **2-slot `.treecheck-slots` queue** as 158–249 test pipeline publishes (9–32 min each). **21% (16 of 78)** waited in that queue (**7.1 min median wait, up to 21.1 min**). Live on Dec 1 at 2:57 PM PST, a `GimmeSomeSlack` mod fix waited **11+ minutes** without starting a single check while two pipeline publishes held both slots and drove load to **43.2 on 14 cores**.
3. **One hidden trap for Tweaks:** dropping a new standalone mod check into `src/RimMandrake/Utils/selftest_*.py` matches two `any_change` pipeline globs (`src/RimMandrake/Utils/*.py`) and drags in `selftest_conductor_authority.py` (64 s solo) and `selftest_no_bare_cuts.py`. And a 1-line pipeline-code fix (`rimflow/incident.py` or `Utils/publish.py`) selects **150–159 pipeline tests** (9–32 min, 64–71% waste) — confirming `boundary.md`'s rule that pipeline code stays out of `./tweak`.

**Recommended route: a Scoped Tweak Door + optional immediate `--deploy` (Option B).** Give `./tweak` its own light landing door (same plumbing model as `land_ledger` and `text_door` in `publish.py`, or a dedicated mode on `publish.py` / `land.sh`): **zero `.treecheck-slots` wait, zero 5 GB full-tree checkout, zero pipeline tests, 1 process at a time.** It runs only the fast git `pre-push` guards plus **0–3 input-touched mod checks** (0.2–5 s total), pushes straight to `origin/main`, and — when `--deploy <Game>` is passed — runs `deploy_custom_mods.py --mod <Mod> --apply` (or `--compose biomes --apply`) so the change is on the game in **5–10 seconds total** with `origin/main` already synced.

**Evidence-backed pushback — the only checks that earn a place on a Tweak (and why):**

| Check (trigger) | Concrete harm on `main` or in-game | Cost | 7-day / history catches |
|---|---|---|---|
| `pre-push: block_dll_source_mismatch.py` (when `.cs`/`.dll`/`.srchash` changes) | Stale DLL silently drops the C# tweak in RimWorld or clobbers another branch's C# | ~0.3 s | 5 broken merges/day pre-guard |
| `pre-push: block_unledgered_texture.py` (when `Textures/*.png` changes) | Overwrites owner-kept art without archiving or checking keep marks (owner act #2) | ~0.3 s | 774 overwrites pre-guard; 3 lessons |
| `deploy_custom_mods.wellformed` (when mod `.xml` changes) | Malformed XML causes RimWorld to silently drop the entire def/patch file | <0.1 s | 2 dropped patch files (1,311 ops) |
| `selftest_static_game_state.py` (only ratchet-mod non-`SelfTest` `.cs`) | New static field leaks per-game state across save reloads, and poisons next ordinary publish | 0.2 s | 2 catches in 7 days (Nov 27) |
| `selftest_settings_screens.py` (only listed Mod Settings `.cs` files) | `Scribe_Values` setting missing from Settings screen (Reset/search broken) and poisons `main` | 2.0 s | 1 catch in 7 days (Nov 27) |
| `selftest_standin_shadowed.py` / `selftest_drawn_art_ruled.py` (only `Textures/*.png` changes) | Dead `StandIn` twin poisons next publish; unruled alternate creature PNG draws unapproved art | 1.2 s / 4.6 s | 2 catches in 7 days (Nov 25, 28) |

Everything else in the 32 whole-tree checks (all prose lints, pipeline lints, timeout/failure-counter lints, retired-era scans) and all 322 pipeline tests are **dropped** for a mod Tweak.

**Named risks of this route (and undo):**
- *Retired-name token (`AB_*`, retired twin/snow biome names) typed into an XML/C# Tweak:* low likelihood on an existing-shape tweak; caught by the next ordinary publish or a 0.05 s diff-line grep if added later. Undo: one-line revert.
- *New root C# namespace in a Tweak:* Tweaks reject new architecture; if one slipped in, caught by `selftest_launch_gate.py` (0.2 s — cheap enough to include if a `.cs` diff changes a `namespace` line). Undo: revert or add namespace.
- *A mod Tweak lands while `main` has an unrelated red whole-tree check:* **this is a feature, not a bug** — today `tree_checks` has no `split_pre_existing`, so an unrelated pipeline lint red on `main` blocks and undoes innocent mod publishes (measured live on Dec 1 at 1:01 PM PST). The Scoped Tweak Door is immune to unrelated pipeline reds.

**Options we did not take:**
- **Option A (Deploy first, land later in a batch):** 0 door tests, ~2–5 s to game, 1 process. *Rejected as default* because any deploy from `origin/main` (another clone, `walk_stage.py`, or tick) silently overwrites the unlanded game copy, Steve1/Steve2 never see it, and `disk.pool_breach` flags unlanded helper clones after 1 hour. Good for interactive live-sitting iteration; bad as `./tweak`'s standing route.
- **Option C (Zero door checks via plain `land.sh`, rely on nightly):** 0 door tests (only `<1 s` `pre-push` hooks), 2–5 s, 1 process. *Rejected* because `nightly_scope.py` runs **0 whole-tree checks** (only 359 mod tests across 4 finished mods). A static-field or settings-screen slip would pass `land.sh`, skip nightly, and then **block every innocent ordinary `./publish`** until repaired. Paying 0.2–5 s on 1 process in Option B prevents all 4 measured mod-poison harms.
- **Option D (Filter `publish_tree_checks.json` by path inside ordinary `./publish`):** cuts check time to 1–10 s, *rejected alone* because staying inside `.treecheck-slots` still leaves a mod Tweak waiting 7–21 minutes behind two pipeline publishes.

**Exact changes `./tweak` needs (for the Codex builder — no code changed here):**
1. **Replace `publish_door_still_runs` with a Scoped Tweak Door** (update `design/specs/2026-12-01-tweak-process/design.md`, `boundary.md`, and `one_page.md`): `./tweak` lands mod-only commits + `design/concepts/<Mod>/version/tweaks/<id>.json` via plumbing (like `land.sh` / `publish.py:land_ledger`, reusing `publish.py`'s `push_lock`, `pre-push` hooks, and `tweak.py`'s same-mod landing fence) — **never taking `.treecheck-slots`, never running `pipeline_checks`, and never checking out a 5 GB kept tree**.
2. **Run only the input-scoped check set sequentially (1 process)** on the staged/changed files before pushing: XML well-formedness on changed `.xml`; `selftest_static_game_state.py` (if ratchet-mod non-`SelfTest` `.cs`), `selftest_settings_screens.py` (if listed settings `.cs`), `selftest_launch_gate.py` (if `namespace` line changed); `selftest_standin_shadowed.py` + `selftest_drawn_art_ruled.py` (if `Textures/*.png` changed).
3. **Keep standalone Tweak offline tests out of `src/RimMandrake/Utils/*.py`** (e.g., place them under `src/RimMandrake/Utils/mod_tweaks/` or `design/concepts/<Mod>/version/tweaks/checks/`), so they never trip `any_change` pipeline globs (`src/RimMandrake/Utils/*.py`).
4. **Add an optional `--deploy <Game>` flag** to `./tweak` that invokes `deploy_custom_mods.py --instance <Game> --mod <Mod> --apply` (or `--compose biomes --apply` when folded) immediately after `PUBLISHED <sha>`, giving one-command repo-to-game delivery in ~10 seconds.
5. **Enforce strict mod-only scope at the Tweak door** (mirroring `land_door.py`): refuse any path matching `pipeline_tests.d/pipeline_files/` or `any_change` inputs so pipeline code can never sneak through the light door.

---

## Evidence

Every figure below is tagged **[MEASURED]** (computed from git history, live `$RM_ROOT` records, or `publish.py`'s own selection functions run read-only) or **[READ]** (verified by reading the code, without running a test process). Machine load during this examination ranged from **9.9 to 43.2 on 14 cores**, so zero test processes were spawned.

### E1. Door selection and real cost on three past tweak-sized commits

Selection was computed read-only at HEAD (`origin/main` 2026-12-01) using `publish.py:runs_no_tree_check()`, `text_only()`, `pipeline_selection()`, `_any_change_hit()`, and `door_reads.relation()` against the live `$RM_ROOT/door-reads` store **[MEASURED]**. Wall times and slot waits come from all **503 `publish-jobs` records** on Archmagi (Nov 30–Dec 1, `$RM_ROOT/**/.git/publish-jobs/*/`) **[MEASURED]**.

| Case | Real commit & changed paths | Door path & code rule | Checks selected | Solo sum (listed) | Measured wall time & slot wait | Peak procs |
|---|---|---|---|---|---|---|
| **A. Art-only under `Textures/`** | `d09d26dbe801` (2026-11-27): `LanternDeeps/.../Jewelbug_east.png` + `infrastructure/state/art/events/BENCH.jsonl` *(same with `design/concepts/.../tweaks/<id>.json` receipt)* | Ordinary door (`runs_no_tree_check`=False, `text_only`=False -> `treecheck_slots.Gate`); `pipeline_files`=False, `any_change`=False | **32** whole-tree + **0** pipeline + 7 git hooks | 77.9 s | **23.3–467.4 s** (median **38.4 s**); 21% wait **19–1,268 s** (median **424 s**) for `.treecheck-slots` *(n=78 non-pipeline jobs)* | 6 workers (+children; 1 if load ≥ 14) |
| **B1. One-number XML tune** | `9df96a1a4f93` (2026-11-27): `Pyrelands/Defs/ThingDefs_Plants/EmberGrass.xml`, `Quickgrass.xml` (dropped 1 `<hideAtSnowOrSandDepth>0.5</hideAtSnowOrSandDepth>` tag) | Same as Case A | **32** whole-tree + **0** pipeline + 7 git hooks | 77.9 s | Same distribution as Case A (**38.4 s** median + **424 s** median slot wait when queued) | 6 workers (+children) |
| **B2. Small C# + DLL + `.srchash`** | `d62b9f540ab6` (2026-12-01 10:20 PST): `GimmeSomeSlack` `AerialSettings.cs` (+1/-1), `AerialSelfTest.cs` (+1/-1), `.dll`, `.dll.srchash` | Same as Case A (+ `pre-push` `block_dll_source_mismatch.py`) | **32** whole-tree + **0** pipeline + 7 git hooks | 77.9 s | **Exact job recorded (`1796149243776375917-1439422`):** kept-tree reuse **2.7 s**, 32 tree checks **52.4 s**, 0 s tree-slot wait, 5 s check-slot wait | 6 workers (7 check slots live across host) |
| **Extra: standalone check in `Utils/`** | Hypothetical `src/RimMandrake/Utils/selftest_pyrelands_tweak.py` | Ordinary door; `_any_change_hit`=True (`src/RimMandrake/Utils/*.py`) | **32** whole-tree + **2** pipeline (`selftest_conductor_authority.py`, `selftest_no_bare_cuts.py`) | 143.9 s | ~1.5–3 min + slot wait *(16 narrow pipeline jobs: 28–314 s tree + 12–69 s pipe)* | 6 workers |
| **C1. 1-line pipeline fix (`publish.py`)** | `fda267117206` (2026-11-29): 1-line comment edit in `src/RimMandrake/Utils/publish.py` | Ordinary door; `pipeline_files`=True -> `pipeline_selection` (**300/322**) -> `narrow_by_reads` (**150 kept**, 150 left out) | **32** whole-tree + **150** pipeline | 1,413.8 s | Wide pipeline jobs *(n=13, 158–240 tests)*: **520.8–1,899.1 s** (median **659.9 s = 11.0 min**); 12/13 load-throttled; 4/13 waited **127–520 s** for tree slot | 6 workers; child fan-out hit **39 procs / load 47.1** (Nov 29) and **load 43.2** (Dec 1) |
| **C2. 1-line pipeline fix (`incident.py`)** | `3452e84d4def` (2026-11-29): `- import sys` in `src/RimMandrake/rimflow/incident.py` | Ordinary door; `pipeline_selection` (**300/322**) -> `narrow_by_reads` (**159 kept**, 141 left out) | **32** whole-tree + **159** pipeline | 1,463.5 s | Same wide pipeline tier (**9–32 min**) | Same |
| **C3. Non-hub pipeline fix** | `6494551dc4fd` (2026-11-30): +2/-2 in `src/RimMandrake/Utils/install_wt_seat_profiles.py` | Ordinary door; `pipeline_selection` (**20**) -> `narrow_by_reads` (**15 kept**, 5 left out) | **32** whole-tree + **15** pipeline | 225.1 s | ~2–5 min + slot wait | 6 workers |

**Aggregate of all 503 real `publish-jobs` logs on Archmagi (Nov 30–Dec 1) [MEASURED]:**

| Publish class | Jobs | Kept-tree checkout (med / max) | Whole-tree checks (min / med / max) | Pipeline checks (tests; min / med / max) | Tree-check slot wait > 0 (count; med / max) | Load-throttled (`load ≥ 14`) |
|---|---|---|---|---|---|---|
| `skip/ledger` (`--ledger` / `skip_when_only`) | 351 | — | 0 | 0 | 0 | 1 |
| `text_only` (`.md` outside code dirs) | 24 | 2.0 s / 3.7 s | 15.8 / **23.3** / 404.9 s (20 checks) | 0–1 (1.3 s) | 0 (uses `TEXT_LANE`) | 6 (25%) |
| `mod_or_nonpipeline_code` | 78 | 1.1 s / 5.2 s | 23.3 / **38.4** / **467.4 s** (32 checks) | 0 | **16/78 (21%); 424 s / 1,268 s** | **19 (24%)** |
| `pipeline_narrow` (1–8 pipeline tests) | 20 | 0.9 s / 3.0 s | 27.5 / 46.7 / 313.6 s | 1–8; 12.3 / 42.8 / 68.5 s | 6/20 (30%); 468 s / 1,829 s | 9 (45%) |
| `pipeline_wide` (158–240 pipeline tests) | 13 | 1.1 s / 2.1 s | 22.9 / 51.4 / 156.0 s | 158–240; 520.8 / **659.9** / **1,899.1 s** | 4/13 (31%); 344 s / 520 s | **12 (92%)** |
| `waiting_for_slot` (captured mid-wait) | 7 | — | — | — | 7/7; 270 s / 780 s | 1 |

**Live Dec 1 observation [MEASURED]:** At 2:57:20 PM PST, the Conductor published a `GimmeSomeSlack` mod fix (`1796165840367054214-3240155`). Because two pipeline publishes (`pid 3168310`, 249 pipeline tests; `pid 3195995`, 238 pipeline tests — the Codex job building `./tweak` itself) held both `.treecheck-slots`, the mod fix waited **660+ seconds (11+ minutes)** without starting a single check while load peaked at **43.21 on 14 cores** (3:03:56 PM PST) and `.check-slots` throttled to 1 check at a time.

---

### E2. Selected checks that CAN go red vs waste, and the code that selects the waste

#### Whole-tree checks (`publish_tree_checks.json`, 32 checks, 77.9 s solo sum) [READ from source of all 32 checks]

**Rule selecting the waste:** `publish.py:tree_checks()` (lines 1011–1035) has only an all-or-nothing bypass (`skip_when_only` globs and `text_only` `.md` filter). Every other commit runs all 32 checks regardless of which paths changed.

| Whole-tree check (listed solo s) | Case A: Art PNG + art ledger | Case B1: Mod XML tune | Case B2: Mod C# + DLL + `.srchash` | Case C: 1-line pipeline `.py` | Why it can/cannot go red [READ] |
|---|---|---|---|---|---|
| `selftest_standin_shadowed.py` (1.2 s) | **CAN** | waste | waste | waste | Scans `src/**/Textures/StandIn/**/*` vs `Textures/<rel>` |
| `selftest_drawn_art_ruled.py` (4.6 s) | **CAN** | waste *(CAN if PawnKindDef)* | waste | waste | Reads creature `Defs/*.xml`, `Textures/*.png`, `infrastructure/state/art/` |
| `selftest_static_game_state.py` (0.2 s) | waste | waste | **CAN** | waste | Scans `.cs` (non-`SelfTest`) in 5 ratchet roots (`GimmeSomeSlack`, `FlowWorks`, `Pyrelands`, `PyrelandsMechanics`, `BridgeTools`) |
| `selftest_settings_screens.py` (2.0 s) | waste | waste | **CAN** | waste | Parses listed settings `.cs` files (`MODS["GimmeSomeSlack#Aerial"]` = `AerialSettings.cs`) |
| `selftest_launch_gate.py` (0.2 s) | waste | waste | **CAN** | waste | Scans `src/*.cs` (non-`selftest`) for root namespaces |
| `selftest_biome_twins_retired.py` (1.3 s) | waste | **CAN** | **CAN** | **CAN** | Scans `src/` `.xml`, `.cs`, `.py` for 25 retired twin BiomeDef names |
| `selftest_fuelsnows_name_cull.py` (2.1 s) | waste *(skips `art/` & `.png`)* | **CAN** | **CAN** | **CAN** | Scans text files (`.xml`, `.cs`, `.py`, `.md`, etc.), skipping `HISTORIC_TREES` (`infrastructure/state/art/`) |
| `selftest_alpha_biomes_census.py` (4.3 s) | waste | **CAN** | **CAN** | waste | Scans `src/` `.xml` and `.cs` for `AB_` tokens |
| 10 pipeline-code lints (`selftest_retired_word_gone` 17.0 s, `selftest_call_deadline_lint` 8.3 s, `selftest_entrypoint_inventory` 7.3 s, `selftest_time_budget_lint` 4.4 s, `time_budget_lint` 4.4 s, `selftest_tests_read_no_live_settings` 3.0 s, `failure_counter_lint` 2.4 s, `selftest_retired_era_gone` 1.1 s, `selftest_one_path_seam` 0.9 s, `could_not_look_lint` 0.4 s, `selftest_rmpaths` 0.3 s, `selftest_exec_bits` 0.2 s) | waste | waste | waste | **CAN** (9–11 of 12) | `selftest_retired_word_gone` skips `*/Defs/*`, `*.jsonl`, `.png`; `selftest_retired_era_gone` skips `MOD_SRC`; the other 10 scan pipeline `.py`/`.sh`/`.json` only |
| 12 narrow/prose/test-table checks (`selftest_proof_restore_check` 7.0 s, `scene_size_tree_check` 1.5 s, `selftest_bench_word_prose` 1.2 s, `selftest_liveproofs_wrappers_ruling` 0.9 s, `selftest_chain_rows_left_table` 0.6 s, `selftest_modledger_tree` 0.3 s, `selftest_fauna_normalization` 0.3 s, `selftest_canonical_saves_current` 0.1 s, `selftest_game_names_prose` 0.1 s, `selftest_modlist_order_lint` 0.1 s, `selftest_stage_folders_in_record` 0.1 s, `selftest_designer_first_version_rules` 0.1 s) | waste | waste | waste | waste *(1–2 if touching their file)* | Read only prose `.md`, live proof scripts, `test_table.json`, `UtinniPatches/Patches/FaunaNorm_*`, mod ledgers, or `ModsConfig.FULL.LATEST.xml` |
| **Totals** | **2 CAN (5.8 s) / 30 WASTE (72.1 s, 93%)** | **3 CAN (7.7 s) / 29 WASTE (70.2 s, 90%)** | **6 CAN (10.1 s) / 26 WASTE (67.8 s, 87%)** | **~11 CAN (42.8 s) / ~21 WASTE (35.1 s, 45%)** | |

#### Pipeline tests for Case C (`incident.py` and `publish.py`) [MEASURED from live `$RM_ROOT/door-reads`]

For a 1-line edit in `src/RimMandrake/rimflow/incident.py` (`3452e84d4def`) or `src/RimMandrake/Utils/publish.py` (`fda267117206`), `pipeline_selection()` picks **300 of 322** tests via transitive import closure (`publish.py:door_inputs()`). `narrow_by_reads()` still keeps **159** (`incident.py`) / **150** (`publish.py`):

| Bucket in `narrow_by_reads()` | `incident.py` (159 kept) | `publish.py` (150 kept) | Actually opened the file in newest record | Waste (never opened file) | Exact code causing the waste |
|---|---:|---:|---:|---:|---|
| `touched`: direct file read | 20 | 13 | 20 / 13 | 0 / 0 | — (legitimate) |
| `touched`: **folder-only match** | **34** | **32** | **0 / 0** | **34 / 32** | **`door_reads.py:339`** (`any(p.startswith(f.rstrip("/") + "/") for f in files)`) matches every file under `src/` because `sitecustomize.py` recorded bare directory `R src` (e.g., `selftest_look_notes.py` has `files: ['src', ...]`) or `D src/RimMandrake/rimflow` |
| `unknown`: stale `.py` blob | **53** | **53** | 30 / 21 | **23 / 32** | **`door_reads.py:320-324`**: any unrelated hub edit (`ops_watch.py` 31, `control.py` 7, `list_dispatch.py` 6, `maturation_now.py` 5, `codex_lane.py` 4) invalidates the record and falls back to the 300-test import closure |
| `unknown`: unseen child | **52** | **52** | 7 / 10 | **45 / 42** | **`door_reads.py:182-202`**: tests spawning `git clone`, `git status`, `sh`, etc. always answer `"unknown"` and fall back to the import closure |
| **Total kept** | **159** | **150** | **≤57 (36%) / ≤44 (29%)** | **≥102 (64%) / ≥106 (71%)** | |

---

### E3. Historical refusals: real catches on small mod changes vs false refusals [MEASURED]

Audited across four repo sources: `design/specs/2026-11-29-one-control-store/refusals_7d.md` (337 distinct refusals across 7,568 landings, Nov 22–29), all 503 `publish-jobs` logs on Archmagi (Nov 30–Dec 1), all 1,310 files in `infrastructure/state/lessons/` (100 mentioning publish/door/hooks), and `infrastructure/state/ledger/` shards.

#### True catches on mod changes
- **Whole-tree checks in `refusals_7d.md` (Nov 22–29): 11 of 337 refusals (3.3%)** were from mod-relevant whole-tree checks; **7** of those 11 were on mod code/art/defs and **4** were on live proof/scene scripts (which Tweaks reject anyway):
  - `selftest_static_game_state.py`: **2** (Nov 27 01:49 & 07:59 — caught new unreviewed C# static fields that leak across save reloads).
  - `selftest_settings_screens.py`: **1** (Nov 27 08:58 — caught a Mod Settings field missing from its settings screen).
  - `selftest_standin_shadowed.py`: **2** (Nov 25 03:54 solo; Nov 28 02:04 multi-fail — caught dead `Textures/StandIn/` shadow).
  - `selftest_alpha_biomes_census.py`: **2** (Nov 23 10:39, Nov 28 11:44 — stale census / `AB_` token).
  - `selftest_biome_twins_retired.py`: **1** (Nov 26 13:15 — retired twin biome name in `src/`).
  - Live-test checks (not Tweaks): `scene_size_tree_check.py` (2), `selftest_proof_restore_check.py` (2).
  - **0 catches** in 7 days from `selftest_drawn_art_ruled.py`, `selftest_launch_gate.py`, `selftest_fuelsnows_name_cull.py`, `selftest_fauna_normalization.py`, `selftest_modlist_order_lint.py`, `selftest_chain_rows_left_table.py`.
- **Whole-tree checks in 503 `publish-jobs` logs (Nov 30–Dec 1): 0 mod catches** (all 9 red-check refusals were pipeline/prose lints).
- **Fast git `pre-push` hooks & `deploy_custom_mods.py` (separate from the 32 tree checks and 322 pipeline tests):**
  - `block_dll_source_mismatch.py` (`DLL_SOURCE_STAMP_GUARD_1`): stopped stale DLL merges (5 in one day pre-guard) and triggers auto-rebuild in `publish.py`.
  - `block_unledgered_texture.py` (`ART_VERSION_WRANGLING_1`): stopped direct PNG overwrites bypassing the art ledger (774 PNGs overwritten pre-guard; 3 lessons `20261108T195509Z`, `20261108T231518Z`, `20261109T204104Z`).
  - `deploy_custom_mods.py:wellformed()` + `_def_guard()`: stopped malformed XML (twice on 2026-08-11, including 1,311 patch ops) and cross-mod duplicate `defName`s right at deploy time.

#### False / unrelated refusals
- **`refusals_7d.md` (Nov 22–29, 337 refusals):** **120 (36%)** pipeline form lints, **101 (30%)** merge conflicts, **23 (7%)** stale generated files, **22 (7%)** push-race limit, **21 (6%)** untested boundary promises, **7 (2%)** live-state/load flakes (`selftest_game_lock.py`, `selftest_guiding_prose.py`, `selftest_work_bundle.py`), **22 (7%)** truncated output. Only **11 (3%)** were behaviour tests — and **0 of those 11** were mod tests.
- **Unrelated-red poison in `tree_checks` (Dec 1, 1:01:37 PM PST) [MEASURED]:** `outside-review` commit touching only review records (`EA103457E9`) was **REFUSED and undone** by `selftest_time_budget_lint.py`, `time_budget_lint.py`, and `failure_counter_lint.py` citing `router_sim_dec1.json` and `router_sim.py` — files the commit never touched. Why: `publish.py:1998-1999` runs `split_pre_existing()` only on `pipeline_checks`, **never** on `tree_checks`. The same mechanism blocked every publish after `87693986ee` (`land_door.py:13`).
- **Lessons on false/unrelated refusals (10 distinct documented episodes):** `20261116T112120Z` (`selftest_modledger_tree` already fixed on origin), `20261117T070619Z` & `20261117T184943Z` (peer uncommitted dirt), `20261118T041633Z` (origin red on Mac), `20261122T085724Z` (lagging clone), `20261127T234743Z` (one builder's red tree check blocks siblings), `20261128T034615Z` (`RM_MODLEDGER_WRITER` env leak), `20261130T163050Z` (`selftest_rmpaths.py` failed at load 15–17), and Dec 1 item `RIMMANDRAKE_REPAIR_TWO_RED_PUBLISH_CHECKS_REFUSED_A_LANDING` (two red pipeline tests on `main` refused an unrelated landing twice).

---

### E4. Full route comparison to get a Tweak "on the game"

| Route | Door tests run | Minutes (end-to-end door + deploy) | Peak procs | Concrete failures let through | How noticed & undone |
|---|---|---|---|---|---|
| **Today: ordinary `./publish` + separate deploy** | 32 whole-tree + 0 pipe (or 2 pipe if `Utils/*.py`) + 7 hooks | **0.7–8 min** checks + **0–21 min** slot wait (med 7.1 min when queued) + ~5 s deploy | 6 workers (+children; competes for 7 `.check-slots`) | None of the 32 tree checks; *causes* 9–21 min stalls and false refusals on unrelated `main` reds | Wait it out or fix unrelated `main` red |
| **Option A: Deploy first (`deploy_custom_mods.py --apply`), land later in batch** | 0 at tweak time (XML `wellformed` + `def_guard` at deploy) | **~2–5 s** to game; full door paid once per batch later | 1 | Unlanded tweak silently overwritten by next deploy from `origin/main` (lesson `20261115T105217Z`); Steve1/Steve2 miss it; `disk.pool_breach` fires after 1 h idle; unledgered PNG / stale DLL until batch | Noticed when change vanishes in game or at batch push; undo by re-applying from clone (if not reaped) |
| **Option B (Recommended): Scoped Tweak Door (no tree-check slot, no pipeline tests) + optional `--deploy <Game>`** | **0–3** input-touched mod checks + 4 `pre-push` hooks (`<1 s`) | **2–6 s** to land on `main` (**0 s** slot wait); **5–10 s** total with `--deploy` | **1** (sequential) | Retired biome name (`AB_*`, twin/snow name) typed into an existing def/C#; unreviewed non-ratchet-mod static | Caught by next ordinary publish (or 0.05 s diff-grep if added); noticed immediately on next publish; undo = 1-line revert |
| **Option C: Zero door checks (`land.sh` + `pre-push` hooks only) + rely on nightly** | 0 door tests (4 `pre-push` hooks only) | **2–5 s** to land; **5–10 s** with deploy | 1 | Malformed XML on `main`; new static field (`selftest_static_game_state`); missing Settings screen entry (`selftest_settings_screens`); dead `StandIn` / unruled alt PNG. **Nightly runs 0 whole-tree checks** (`nightly_scope.py`: 359 mod tests across 4 finished mods only), so these poison the next innocent ordinary `./publish` | Noticed when next unrelated `./publish` refuses and undoes a peer's commit; undo = fix/revert on `main` |
| **Option D: Path-filtered `publish_tree_checks.json` inside ordinary `./publish`** | 2–6 whole-tree checks | **5–15 s** checks + **0–21 min** `.treecheck-slots` wait | 6 (if kept parallel) | Same minimal slip surface as Option B, *still* suffers 7–21 min queue waits behind pipeline publishes | Wait out pipeline slots |

### E5. Separate pipeline-door follow-up (not part of `./tweak`)

While `./tweak` should never touch pipeline machinery, two surgical defects found during Case C explain why pipeline publishes drive Archmagi to load 29–43 and starve mod publishes:
1. **`door_reads.py:339` / `sitecustomize.py` folder-prefix bug:** recording bare directory `src` as a file open (`R src`) causes `narrow_by_reads` to mark **32–34 unrelated tests** as `"touched"` on every single `src/` edit.
2. **Whole-tree checks have no `split_pre_existing`:** `publish.py:1998-1999` refuses any commit when a whole-tree lint is already red on `main` (e.g., Dec 1 1:01 PM PST refusal on `outside-review`).

Fixing those two in a separate pipeline item will shrink pipeline publish load too, without changing `./tweak`'s fast mod-only door.
