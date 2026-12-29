
<!-- Split from the 2026-09-12 build decomposition; standing constraints: arc spec section 'The law' (knowledge gate, bans 1/2/3/6, rationed patience, Oracle laws, no Force, no worldgen) bind this item. -->


## spec
Arc §3 bullet 1: stage sets the *baseline* the kit's composite band recovers
toward — WARY reads flat/dull, TOLERATED+ breathes (richer band range, faster
recovery from low bands). Mechanism: a bridge lane feeding the kit's
data-driven `RM_BiomeAttitudeDef` thresholds (kit §1) — a small setter on
`RM_MapComponent_BiomeAttitude` exposed as a JawaBench bridge tool
(rimbridge-companion pattern), NOT a second attitude system. Dark flip (item
1) drives baseline back to WARY-flat regardless of history. No new defNames;
binds to the kit's two classes exactly as coined.

## verify
Bridge test on a quicktest Cathedral map: set stage WARY → band ceiling
flattens, dull drone only; set TOLERATED → band range widens and recovery
rate rises; irritation/goodwill machinery unchanged (kit §1's own tests still
pass); hysteresis bounds untouched (arc §8 seed 4); baseline survives save/
load without writing a new save stat beyond the map component's own state.

## criteria
One documented bridge tool; baseline parameters live in `RM_BiomeAttitudeDef`
data, not code; kit selftests green.

**Depends on:** RUST_CATHEDRAL_MECHANICS_1 §1 (the component + def exist);
item 1 (stage source). **Waited on by:** items 7, 8 (their hum registers).
**Seat/needs:** FOUNDRY; C# companion build + bridge + quicktest (game-up on
minimal list). Row-3 hard (C#, companion DLL) — model per
`infrastructure/agents/Agent_Policy.md` ladder.

## 2026-12-26 audit (RIMMANDRAKE_RESERVE_OLD_TICKETS_786894F558AFF90B)
- Source revision `3fa6efc1cefdcee0b5af08c1b75f7753f3f941d3dd8c3f597faa3bcb6ddfd0cc` read against current code and later rulings. Active, not superseded:
  - Built at `fcc02cf347c7` / `afabb8dd3222` (2026-09-13; implemented 2026-10-07, level L0, `needs=bridge`). Renamed from `RimMandrake.Utinni.RustCathedralHum` / `RUT_RustCathedralAttitude` to `RimMandrake.RustCathedral.Hum` / `RM_RustCathedralAttitude` in `7c53c51d3e29` (`RUSTCATHEDRAL_FREE_NAMES_TIDY_1`), migrated to `ResolveLiveType` in `2d1134f82df4`, migrated to `ctx.OnMain(..., cancellationToken)` in `d5ee936bde30`, and gated `Notify_StageChanged` on `humMechanicEnabled` (checked by `selftest_rustcathedral_humview.py`).
  - Downstream callers now live in `src/RimMandrake/Utils/cathedral_stage_sync.py` (`CATHEDRAL_REGARD_BLACKBOARD_1`) and `src/RimMandrake/RustCathedral/validation.py` (`base_finish`, `commentary_pools`).
  - Designer cleanse (2026-11-17, `old-designs:design/concepts/RustCathedral/cleanse/tickets.md` T1) proposed deferring campaign stage shaping on the free biome, unapplied; `rimflow home` (2026-11-24) keeps this item `LOOKS CURRENT` under `mod:CathedralPass` (`concealment-arc`).
  - Biome switch-off cards (2026-12-22, `design/RimMandrake/biome_switch_off_2026-12-22.md`, `ec181bb7823`) did not switch off stage-to-hum-baseline shaping or `jawa/cathedral_attitude_set_stage`.
  - Card A2 partial supersession (2026-12-24) leaves stage-to-hum-baseline mechanics untouched.
- Fixed real defect `cathedral-stage-present-on-every-map` (2026-12-13 bridge review cs18) in `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCathedralAttitudeTools.cs`: `Verse.Map.FillComponents` instantiates `RM_MapComponent_BiomeAttitude` on every map, so non-Cathedral maps previously mutated `comp.stage` and returned `present=true, stage=-1, displayBand=-1`. Tool now refuses `stage < 0` and checks `GetStage(map) < 0` before calling `SetStage`, returning `present=false` without mutating state.
- Wired static contract checks (`stage_hum_problems`) and live A1/A2 rows (`stage_hum_bridge`) into `src/RimMandrake/RustCathedral/validation.py`, updated `design/validation_walks/RimMandrake/RustCathedral.md`, rebuilt `src/RimMandrake/Utils/modcheck/required_checks.json`, and added offline fake-game + planted-break selftest `src/RimMandrake/RustCathedral/selftest_rustcathedral_stage_hum_rows.py`.
- Still owed for close (A1 & A2 L2, needs live bridge + companion deploy on a live Cathedral map):
      python.exe src/RimMandrake/bridgetools/build.py --apply
      python.exe src/RimMandrake/Utils/live_site.py --biome RM_RustCathedral
      python.exe src/RimMandrake/Utils/modcheck/cli.py run RustCathedral --chains stage_hum_bridge
