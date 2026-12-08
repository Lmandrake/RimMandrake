# Draft Conductor ruling: retire the north-star `GREEN-MIN` and `GREEN-FULL` levels

Item: `RIMMANDRAKE_RULE_RETIRED_GREEN_BARS_FORTY_OLD_ITEMS_OWE`.
Drafted: 2026-12-08 (measured against `origin/main` `30b1fe31b2f` by `rm-gemini-job-900aa62555f74f439acc18bf68428461`).

This page is a **draft for the Conductor window** (seat `BENCH`, no `RM_ROLE_UNIT`). Under `design/RimMandrake/delegation_policy.md` §2 and `src/RimMandrake/rimflow/conductor_acts.py`, only the Conductor window may enact a standing ruling or retire/remove acceptance bars (`--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`, carrying `lost:` and `undo:` in `--why`). No standing ruling, `CLAUDE.md` line, or ticket item was modified or dropped by this job.

---

## 1. The question

Rule whether the pre-Maturation north-star trial levels **`GREEN-MIN`** and **`GREEN-FULL`** are retired by standing ruling so that old built/validated items owing only those bars can be dropped as stale, or whether each of the 40 items in `design/specs/2026-11-23-retire-census/old_built_sorted.tsv` (column `action` containing `GREEN-only`) must instead be rewritten onto its mod's report-card checks.

**Recommendation: Option A — retire `GREEN-MIN` and `GREEN-FULL` as mod acceptance gates by standing ruling**, keeping `model.py` able to replay historical events and keeping non-mod integration-phase items (`TPS_HOOKS_*`, `VITALS_OVERHEAD_*`, `WORLD_BEAUTY_*`, `HEAP_BISECT_*`) under their existing owner/integration blocks rather than auto-dropping them.

---

## 2. Measured evidence (`origin/main` `30b1fe31b2f`, 2026-12-08)

### 2.1 The 40 `GREEN-only` items in `old_built_sorted.tsv`

- **All 40 are still open:** 29 `built`, 11 `validated`, owing 67 `GREEN-MIN` criteria and 1 `GREEN-FULL` criterion (68 owed criteria total).
- **39 of 40** are `*_FIRST_SCRIPT_1` children of `NORTHSTAR_EVERYWHERE_PROGRAM_1` (filed 2026-10-01; umbrella already dropped 2026-11-23). Their only remaining criteria are live `northstar_driver` / minimal-list runs writing `Transient/northstar/` results JSON and classifying non-passes.
- **1 of 40 is NOT a `*_FIRST_SCRIPT_1`:** `ARMOURY_PROJECTILE_DAMAGE_TOOL_1` (`validated`, `mod:Armoury`). Its bridge tool `jawa/projectile_damage` (`JawaBenchProjectileTools.cs`) and `ranged_ladder_landed` chain landed at `f7a8a86024e1` (main twin `43a428f8c2`), and both `A1` (L0 selftest red cases) and `A3` (L1 live vanilla control `Bullet_Revolver == 12`) already passed. Its sole remaining criterion is `A2 (GREEN-FULL)`: *"The ranged_ladder_landed north-star bar passes live on the full mod list."* — already voided by `design/RimMandrake/standing_rulings.md` §Mod development runs on small lists (*"Full-list testing is retired until the integration phase"*).
- **40 of 40 already have `validation.py` on `main`** (13 of 40 also have `northstar_plan.py`). Dropping the tickets deletes zero code and zero tests; each mod's `validation.py` stays on `main` for future Maturation Pipeline work.
- **0 of 40 mods have report-card checks today** — making Option B ("rewrite each onto its mod's report-card checks") impossible without first designing and locking 40 mods:
  - `design/concepts/<Mod>/version/VERSION.json`: **0 / 40**
  - `design/concepts/<Mod>/version/test_table.json`: **0 / 40**
  - `design/concepts/<Mod>/version/live_plan.md`: **0 / 40**
  - `design/concepts/<Mod>/tree.json`: **3 / 40** (`FeverWood`, `GelatinousSlime`, `Stillsand` — all 3 on owner hold)
  - `design/concepts/<Mod>/` directory (pre-lock / cleanse only): **18 / 40**; no concept directory: **22 / 40**.
- **3 of 40 belong to owner-held mods** (held 2026-11-16):
  - `FEVER_WOOD_FIRST_SCRIPT_1` (`mod:FeverWood`)
  - `GELATINOUS_SLIME_FIRST_SCRIPT_1` (`mod:GelatinousSlime`)
  - `STILLSAND_FIRST_SCRIPT_1` (`mod:Stillsand`)
- **Edge case:** `WASTELAND_FIRST_SCRIPT_1` has home `mod:Wastes` (`src/RimMandrake/Wastes/validation.py` exists on `main`; the old folder name `Wasteland` was renamed to `Wastes`).

### 2.2 Beyond the 40: every other open ledger item owing `GREEN-MIN` or `GREEN-FULL`

A full ledger replay finds **62 open items** total owing at least one `GREEN-MIN` or `GREEN-FULL` criterion (**46 GREEN-only**, **16 mixed**):

1. **6 open `GREEN-only` items outside the 40 in `old_built_sorted.tsv`:**
   - **3 mod items of the exact same north-star wave:**
     - `PROPANE_LAKE_MECHANICS_FIRST_SCRIPT_1` (`built`, unblocked, `home: None`, `src/RimUtinni/PropaneLakeMechanics/` exists; owes `A2:GREEN-MIN A3:GREEN-MIN`) — currently sits as free list work (`old_built_sorted.tsv`: `keep: list work, owes live GREEN-MIN`).
     - `KYBER_TRADE_PLOT_FIRST_SCRIPT_1` (`built`, `blocked(owner)`, `mod:KyberTradePlot`, owes `A2:GREEN-MIN A3:GREEN-MIN`).
     - `LEANINGSCRUB_ENRICHMENT_QUICKTEST_1` (`validated`, unblocked, `mod:LeaningScrub` [owner-held], owes `A3:GREEN-MIN` — touched 2026-11-14 so absent from `old_built_sorted.tsv`).
   - **3 non-mod items tagged `GREEN-FULL` (NOT north-star mod trials — keep out of auto-drop):**
     - `TPS_HOOKS_HARDEN_REENTRY_AND_LATE_GUARDS` (`validated`, `blocked(owner)`, `pipeline:bridge`, `A2:GREEN-FULL`: full-list TPS/attribution session check).
     - `VITALS_OVERHEAD_MEASURE_FULL_LIST_TOLL` (`validated`, `blocked(owner)`, `pipeline:bridge`, `A2:GREEN-FULL`: full-list vitals overhead measurement).
     - `WORLD_BEAUTY_VERIFY_OFFLINE_BEAT_THE_GAME` (`built`, `blocked(owner)`, `game:world-map`, `A1:GREEN-FULL A2:GREEN-FULL`: full-list world-map beauty check).

2. **16 open mixed items (owing `GREEN-MIN`/`GREEN-FULL` alongside `L1`/`L2`/`L3`/`L4`):**
   - 13 `mod:*` items (`CAULDRON_MECHANICS_BUILD_1`, `CUT_FALLOUT_GENERATED_DATA_1`, `DROIDWORKS_WIPE_SEVERITY_1`, `FORGE_SPUNSTONE_SOURCES_1`, `GREENTIDE_STELLOCK_LACE_BUILD_1`, `HOSTILE_FLORA_FIRST_SCRIPT_1`, `MINDSTONE_MATRIX_KINDLED_BUILD_1`, `SHIELD_MODS_LEVERAGE_1`, `SUMP_TAR_NASTINESS_1`, `UTINNI_DISCOVERY_ACHIEVEMENTS_1`, `WEBWORK_DEAD_GIANT_BUILD_1`, `WEEPINGSTONES_STOCK_JOB_LOOP_1`, `WYYYSCHOKK_FANG_PENDANT_1`), 2 unhomed mod items (`EXPLOSIVE_PLANT_GROWTH_1`, `LEANINGSCRUB_VISSLER_ARM_SCAVENGERS_1`), and 1 machine/integration item (`HEAP_BISECT_RELOAD_RETAINERS_59_MB_SLOPE`, `machine:SteveDesktop`, `blocked(owner)`, `A6:GREEN-FULL`).
   - Under Option A, mixed items **are not dropped**; they stay open for their non-GREEN criteria and join their mod's road-back bundle (`roles/list_onboard.md` step A), where the retired `GREEN-MIN`/`GREEN-FULL` criterion no longer blocks them.

### 2.3 Precedents already on the ledger

- **2026-11-14 (owner card on `MOD_VALIDATION_RETROFIT_1`):** *"Retire it for the pipeline"* — retired the every-mod validation-file retrofit wave and modcheck format sheet, superseded by `RIMMANDRAKE_DESIGN_MATURATION_PIPELINE_WHOLE_MOD_IS_THE_UNIT` (where each locked bar names its own check).
- **2026-11-17 (Pyrelands sweep, Conductor brief):** Dropped `PYRELANDS_NORTHSTAR_TRIAL_1`, `PYRELANDS_GREEN_MINIMAL_1`, and `PYRELANDS_GREEN_FULL_1` as stale (*"the north-star GREEN-MIN step is retired with its procedure; Pyrelands is proved by the Maturation stages"*).
- **2026-11-23 (retire census, Conductor decision):** Dropped `NORTHSTAR_EVERYWHERE_PROGRAM_1`.
- **2026-11-24 (`standing_rulings.md` §Mod development runs on small lists):** Retired full-list testing until the integration phase.
- **2026-12-05 (Graffiti 0.1.0 bundle, Conductor authority):** Dropped `GRAFFITI_NORTHSTAR_GREEN_MINIMAL_1`, `GRAFFITI_NORTHSTAR_GREEN_FULL_1`, `GRAFFITI_NORTHSTAR_BRIDGE_TOOLS_1`, and `RIMMANDRAKE_CLAIM_GRAFFITI_MUST_SHOWS_TWELVE_LEFT_BARE` (*"stale: the retired north-star GREEN and sheet-review route; the Maturation Pipeline report cards decide Graffiti 0.1.0"*).
- **The gap:** `design/specs/2026-11-13-maturation-pipeline.md` §7 line 660 still labels retiring `GREEN-MIN` and `GREEN-FULL` as `[PROPOSAL]`, and `design/RimMandrake/standing_rulings.md` states no standing ruling retiring them.

### 2.4 Code compatibility note

`GREEN-MIN` and `GREEN-FULL` appear in `src/RimMandrake/rimflow/model.py` (`LEVELS`, `LEVEL_NEEDS`), `proof_lint.py`, `proof_lines.py`, `render.py`, `ticket_preflight.py`, and `cli.py`. **Keep `model.py` replaying both levels** so historical ledger events continue to replay cleanly. No code change is required for the standing ruling itself; if desired, a follow-up ticket can make `ticket_preflight.py` / `cli.py` refuse new `GREEN-MIN`/`GREEN-FULL` criteria and let a cleanup pass drop the eligible open `GREEN-only` mod items.

---

## 3. Ready-to-land ruling prose (checked for `standing_rulings.md` & `CLAUDE.md` rules)

No dates, no user quotes, no `Ledger:` lines, no item/commit IDs, active voice, STE (`docs/crystallize/2026-12-08-reconcile/check_standing_rulings.py` and `src/RimMandrake/Utils/guiding_prose.py`).

### 3.1 Addition to `design/RimMandrake/standing_rulings.md` (in `## North-star validation state` or as a new section right below it)

```markdown
## The north-star GREEN-MIN and GREEN-FULL levels are retired

- The north-star `GREEN-MIN` and `GREEN-FULL` acceptance levels are retired for all mod work. The Maturation Pipeline report cards, each mod's `design/concepts/<Mod>/version/live_plan.md`, and `maturation.py live-row` replace both levels.
- Full-list mod testing remains retired until the integration phase (§Mod development runs on small lists).
- Drop any open mod ticket whose only outstanding criteria are `GREEN-MIN` or `GREEN-FULL` as stale under this ruling, while keeping existing `validation.py` scripts on `main` for future report-card work. Keep owner-held mod tickets and owner-blocked tickets untouched until their hold or block lifts.
- Keep mixed mod tickets open for their non-GREEN criteria so each joins its mod's road-back bundle. Keep non-mod integration tickets tagged `GREEN-FULL` under their existing integration-phase or owner blocks.
- Keep `GREEN-MIN` and `GREEN-FULL` readable in `src/RimMandrake/rimflow/model.py` so historical ledger events replay without error. Write no new criteria at `GREEN-MIN` or `GREEN-FULL`.
- Scope: all mod tickets, road-back bundles, and new ticket filings.
- Checked by: `src/RimMandrake/rimflow/model.py` (historical replay) and `src/RimMandrake/rimflow/report_cards.py`.
- Root line: `CLAUDE.md` §North-star validation.
```

### 3.2 Update to `CLAUDE.md` §North-star validation (lines 300–302)

```markdown
### North-star validation

- Keep `## north star` prose state-independent, fix false text and re-validate in the same sitting, and measure validation via `modcheck floor --all`.
- The north-star `GREEN-MIN` and `GREEN-FULL` levels are retired for mod work; Maturation Pipeline report cards replace them.
- Full text: `design/RimMandrake/standing_rulings.md` §North-star validation state and §The north-star GREEN-MIN and GREEN-FULL levels are retired.
```

### 3.3 Update to `design/specs/2026-11-13-maturation-pipeline.md` §7 (line 660)

Change:
`- The older level words (L0 to L4, GREEN-MIN, GREEN-FULL) as stage names. The earlier map already proposed this retirement. The proposal is still not his.`
to note that `GREEN-MIN` and `GREEN-FULL` are retired by Conductor standing ruling (`RIMMANDRAKE_RULE_RETIRED_GREEN_BARS_FORTY_OLD_ITEMS_OWE`).

---

## 4. Two small calls for the Conductor when signing

1. **Held/blocked items among the 43 `GREEN-only` mod items (37 unheld + 3 held in the 40, plus 3 extra):**
   - **38 immediately eligible unheld/unblocked mod items:** 37 of the 40 in `old_built_sorted.tsv` + `PROPANE_LAKE_MECHANICS_FIRST_SCRIPT_1` (assigning `mod:PropaneLakeMechanics` or dropping directly as stale).
   - **5 held or owner-blocked mod items:** `FEVER_WOOD_FIRST_SCRIPT_1`, `GELATINOUS_SLIME_FIRST_SCRIPT_1`, `STILLSAND_FIRST_SCRIPT_1`, `LEANINGSCRUB_ENRICHMENT_QUICKTEST_1` (4 on owner-held mods), and `KYBER_TRADE_PLOT_FIRST_SCRIPT_1` (owner-blocked).
   - **Recommended:** drop the 38 unheld/unblocked mod items now; leave the 5 held/blocked items until their holds or blocks lift (or explicitly authorize dropping stale pre-Maturation tickets on held mods in the Conductor note, since dropping ledger rows touches no mod code or design).
2. **`ARMOURY_PROJECTILE_DAMAGE_TOOL_1` (`A2:GREEN-FULL`):**
   - Already passed L0 and L1; only owed `ranged_ladder_landed` on the full list.
   - **Recommended:** drop with the other 37 unheld items (or record `ranged_ladder_landed` in Armoury's future concept/report cards when Armoury enters Maturation).

---

## 5. Exact commands for the Conductor window (seat `BENCH`, no `RM_ROLE_UNIT`)

After applying the §3 prose edits (and verifying `python3 docs/crystallize/2026-12-08-reconcile/check_standing_rulings.py` and `python3 src/RimMandrake/Utils/guiding_prose.py check design/RimMandrake/standing_rulings.md` pass):

```bash
./publish -m "RIMMANDRAKE_RULE_RETIRED_GREEN_BARS_FORTY_OLD_ITEMS_OWE: retire north-star GREEN-MIN and GREEN-FULL levels by Conductor standing ruling" \
  design/RimMandrake/standing_rulings.md \
  CLAUDE.md \
  design/specs/2026-11-13-maturation-pipeline.md

python3 src/RimMandrake/rimflow/cli.py close RIMMANDRAKE_RULE_RETIRED_GREEN_BARS_FORTY_OLD_ITEMS_OWE \
  --sha <published-sha> \
  --per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS \
  --why "retire north-star GREEN-MIN and GREEN-FULL levels for mod work by standing ruling; lost: the legacy northstar_driver minimal and full-list trial gates on 40+ old built items; undo: git revert of the ruling commit and reopen any dropped items" \
  --evidence "standing ruling landed in design/RimMandrake/standing_rulings.md and CLAUDE.md; check_standing_rulings.py GREEN" \
  --no-remainder "optional cleanup of the 38 eligible GREEN-only mod tickets may run directly under this standing ruling" \
  --publish
```
