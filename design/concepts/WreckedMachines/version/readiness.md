# WreckedMachines 0.1.0 pipeline readiness

Read 2026-12-08 between 2:10 PM and 3:05 PM PST against origin/main `55e2b338c85` to `a79da69385`, by the BENCH helper of
item `RIMMANDRAKE_WRITE_READINESS_LISTS_FOR_ADVANCING_MODS_BEFORE_REOPEN` (Opus session on the Work Desktop; reruns on
Archmagi; no model tokens, no build, no deploy, no game). It replaces the reading of 2026-12-05 6:45 PM PST (git holds
it), which read the route from Stage 3. WreckedMachines has since moved to the Blind challenge (Stages 4 and 5, since
2026-12-05 10:30 PM PST) and is OFF by pipe (act `ct_000783`, "Game content work is paused in full").

## Verdict

**READY** (2026-12-08 3:05 PM PST). No row reads BLOCKS and every component was looked at. Everything that read red at
the start of this reading was bookkeeping, and the zero-token rerun cleared it: `maturation.py certificate
WreckedMachines --run` reran 4 offline tests, and the certificate reads **OK** (15 bars), landed at `fa9c475ad27`. No
real defect was found on current bytes. Three judge briefs on the later path (`live_game`, `repaired_check`, `walk_brief`) still read CALIBRATED with "a calibration is due": a rerun does not clear that, and it is RARE (row below), not a block. 

One trap, measured in this reading: the first rerun read `T_ONBOARDING_COMPLETE` FAIL (2 of 7 rows: "4 of 4 pictures
missing") because the clone was slim and held no PNGs. With the mod's textures checked out the test reads PASS. The
2026-12-05 list named the same trap. A rerun of this certificate must be made in a clone with media.

The smallest act left is the Conductor's or his: `./pipe on WreckedMachines --why "<reason>"`, with the pause of
2026-12-07 lifted on his word. Then the tick launches blind cycle 1.

## Why this reading differs from the READY of 2026-12-05

The mod did change after the READY of 2026-12-05 6:45 PM PST: its Stage 3 build and repairs landed (13 commits touch
`src/RimMandrake/WreckedMachines` from then to 2026-12-07 01:42Z, among them `96ae55b186` and `b711810ab0`), and it
moved to the blind round with its certificate green on that build (card completed on `dd910bbcfa30`). After 2026-12-07
01:42Z no WreckedMachines source file changed except one test file, and that edit was pipeline work. Measured (each stale stamp's declared reads against `git log` since the stamp):

| What read not green | Its input that changed | Commit | Class |
| --- | --- | --- | --- |
| `sc_text_names_no_setting`, `sc_wreck_link_tags` stale (bars `inv_distillation_module`, `levels_told_apart`, `no_setting_named`, `inv_wrecks_draw_links`, `wrecks_join_lines`) | `src/RimMandrake/WreckedMachines/selftest_wm_smelter_cold_art.py`, a form lint | `78ddeae25c` ("pipeline checks: ... three form lints and a tier tag repaired", 2026-12-07) | BOOKKEEPING: pipeline-only edit; rerun green |
| `T_DISTILLATION_LOADS` stale | its declared reads in `src/RimMandrake/FlowWorks/Source` | `4f448bc657` (FlowWorks visit-1 work, 2026-12-07) | BOOKKEEPING: another mod's edit; rerun green |
| `T_ONBOARDING_COMPLETE` stale | no change of its reads found by `git log`; its stamp build differed | unknown | BOOKKEEPING: rerun green in a clone with media |
| Offline build card "reopened by a later change" | the same reads | `78ddeae25c`, `4f448bc657` | BOOKKEEPING. While the mod is OFF the tick never decides it (`maturation_dispatch.py`: a held mod is read but never decided), so neither the certificate rerun nor a card completion happens by itself until `pipe on`. |
| Judge briefs `live_game`, `repaired_check`, `walk_brief` "a calibration is due" | `judge_beside.py` | `88faedc870` and earlier pipeline commits | RARE, not cleared by a rerun: status still CALIBRATED; a paid calibration is due before those judges sit |

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Owner hold, pipe, advancing | OFF by pipe, act `ct_000783` (2026-12-07 9:40 AM PST), his pause; in `mod_pipeline.advancing`; no end condition. | Not a ticket: his pause. |
| Offline certificate | Before: REFUSED 5 of 15 (`ran_on_this_build`). `certificate --run`: OK, 15 bars. Read again on origin/main `a79da69385`: OK. | Looked. Green. |
| Offline build card, `mod_built` | Card open, "completed on dd910bbcfa30, and a change since touches what its exit reads". `mod_built`: BUILT at `856e8e42fd` (37 built, 1 UNREAD). | Looked. Bookkeeping. |
| Game-side census | None recorded (`mutation_census.py run WreckedMachines --write` lists; it refuses nothing). | Looked. NOT ON PATH as a gate. |
| Blind challenge (Stages 4 and 5) | `maturation.py next`: blind cycle 1 exit absent; exit tests `order`, `version`, `hold` pass. `blind_round` brief CALIBRATED, not stale. | Looked. The next step itself. |
| Judge calibration on the later path | `live_game`, `repaired_check`, `walk_brief` CALIBRATED, "a calibration is due". | Looked. RARE. |
| Code review status | `code_review_status.py check` on `RM_WreckedMachinesKernel.cs`: exit 3, "locked bars green 7 of 30, UNRUN 23": the 23 run in game and no in-game PASS stands yet. | Looked. Not a gate on the blind round. |
| Live plan, games | `live_plan.md` landed 2026-12-05. Locks ArchBig and ArchSmall FREE (1:50 PM PST). Mod list check (`Utils/small_list.py`) rc 0, 0 faults (OFF LIST notes only). | Looked. NOT ON PATH for the blind round. |
| Harness hazard | `RIMMANDRAKE_HUNT_REFURBISHED_SMELTER_STALL_ONE_SILENT_STOP_SEEN`: one sighting. | RARE. |
| Walk brief and his walk | No completion. | NOT ON PATH now. |

Open items read (11 name or title matches): design and later-version items (`RIMMANDRAKE_DESIGN_UTINNI_HOLY_REPAIR_AFTER_GENERIC`,
`RIMMANDRAKE_EXTEND_WRECK_REPAIR_TO_SHIP_PARTS_NEXT_VERSION`, `RAKATAN_ARCHOTECH_MACHINES_1`, `SALVAGE_WRECKAGE_EVERYWHERE_1`),
another mod's work (`RIMMANDRAKE_JUDGE_WRECK_ROSTER_ON_FRESH_MAP_PLAY_ZOOM`, `SCARLANDS_MECHANICS_2`,
`THEFT_HAULER_WIDEN_MINIFY_GONE`, `ABYSS_LIGHTFALL_BROOD_WRECK_1`), a Conductor act
(`RIMMANDRAKE_CONDUCTOR_SWITCH_ON_WRECKEDMACHINES_FLOWWORKS_AND`) and the hunt above. NOT ON PATH, except the hunt (RARE).

The pipeline flaw that let the stamps go stale while the mod was parked is filed as `RIMMANDRAKE_RESTAMP_PARKED_MOD_CERTIFICATES_AFTER_PIPELINE_EDITS` (filed 3:08 PM PST, landed with this list).
