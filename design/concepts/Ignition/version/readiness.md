# Ignition 0.2.0 pipeline readiness

Read 2026-12-08 between 2:10 PM and 3:05 PM PST against origin/main `55e2b338c85` to `a79da69385`, by the BENCH helper of
item `RIMMANDRAKE_WRITE_READINESS_LISTS_FOR_ADVANCING_MODS_BEFORE_REOPEN` (Opus session on the Work Desktop; reruns on
Archmagi; no model tokens, no build, no deploy, no game). It replaces the reading of 2026-12-02 5:15 PM PST, which was of
version 0.1.0 (git holds it). The route is from where Ignition stands (0.2.0, Blind challenge, Stages 4 and 5, since
2026-12-06 11:14 AM PST; OFF by pipe, act `ct_000780`, "Game content work is paused in full") through blind cycle 1, the
live plan, in-game acceptance, the walk brief and his walk.

## Verdict

**READY** (2026-12-08 3:05 PM PST). No row reads BLOCKS and every component was looked at. Every row that read red
at the start of this reading (the table below) was bookkeeping. The certificate was cleared by the zero-token rerun: `maturation.py certificate Ignition
--run` reran 2 offline tests (45 s), and the certificate reads **OK** (11 bars), landed at `fa9c475ad27`. Three judge briefs on the later path (`live_game`, `repaired_check`, `walk_brief`) still read CALIBRATED with "a calibration is due": a rerun does not clear that, and it is RARE (row below), not a block. Two real
defects stand (row "Pipeline checks on Ignition content" below). Neither decides a bar on the next step.

The smallest act left is the Conductor's or his: `./pipe on Ignition --why "<reason>"`, with the pause of
2026-12-07 lifted on his word. Then the tick launches blind cycle 1 (`maturation.py next Ignition`: "blind cycle 1 ...
or the Dispatch step").

## Why this reading differs from the READY of 2026-12-02

The mod did change: the READY of 2026-12-02 was of version 0.1.0, and since then 0.2.0 was opened and built (73 commits
touch `src/RimMandrake/Ignition/Source` after 2026-12-02 5:15 PM PST, the last on 2026-12-07, `4e7e1eac06`), and the mod
entered the blind round on 2026-12-06. Its certificate was green on the 0.2.0 build when it entered (card completed on
`c6a916f13be4`, 2026-12-07). After that, no Ignition decider changed; what went stale (measured: each stale stamp's
declared reads against `git log` since the stamp):

| What read not green | Its input that changed | Commit | Class |
| --- | --- | --- | --- |
| `T_KERNEL_AND_CENSUS` stamp stale | its own file `selftest_ignition.py` (dotnet calls go through `winbuild.run_interop_captured`) | `d03da48324` (pipeline guard repair, 2026-12-08) | BOOKKEEPING: pipeline-only edit; rerun green |
| `T_HANDOFF_CENSUS_OFFLINE` stamp stale | declared reads in `src/RimMandrake/Pyrelands` | `201cbcdbd2`, `d03da48324`, `9a210b81bf`, `12af55e7e6` (Pyrelands work and the guard repair) | BOOKKEEPING: another mod's and the pipeline's edits; rerun green |
| Offline build card "reopened by a later change" | the same reads | the same four commits | BOOKKEEPING: the card reopens on any edit of what its exit reads. While the mod is OFF the tick never decides it (`maturation_dispatch.py`: a held mod is read but never decided), so neither the certificate rerun nor a card completion happens by itself until `pipe on`. |
| Judge briefs `live_game`, `repaired_check`, `walk_brief` "stale: a calibration is due" | the brief `judge_beside.py` | `88faedc870` (steering numbers move) and earlier pipeline commits | RARE, not cleared by a rerun: `refusal_contract.status` still reads CALIBRATED, and only a FAILED run removes it (the function's own rule); a paid calibration is due before those judges sit |
| `code_review_status.py check` on a game file: exit 3, "locked bars green 0 of 27, UNRUN 27" | none: the 27 bars run in game, and 0.2.0 has had no in-game visit | none | Not a gate on the blind round; a count of live bars still to run |

## Readings in path order

| Component | Evidence in this pass | Reading |
| --- | --- | --- |
| Owner hold, pipe, advancing | `./pipe why`: OFF by pipe, act `ct_000780` (2026-12-07 9:40 AM PST), his pause "ends on his word". In `mod_pipeline.advancing`. `pipe_off_end.py show`: no end condition (his; the program never lifts it). | Not a ticket: his pause. |
| Offline certificate | Before: REFUSED 1 of 11 (`ran_on_this_build`). `certificate --run` on Archmagi: 2 tests rerun, 21 kept green; **OK**, 11 bars "registered, run on this build, green and seen red". Read again on origin/main `a79da69385`: OK. | Looked. Green. |
| Offline build card | `report_cards show`: open, "completed on c6a916f13be4, and a change since touches what its exit reads" (the four commits above). `mod_built`: BUILT at `856e8e42fd` (115 built, 6 partial, 6 UNREAD). | Looked. Bookkeeping, not a block. |
| Game-side census | `mutation_census` at `548d10e84aaf` (2026-12-05): 20 of 25 game-side files have no offline test that turns a planted fault red. The census lists; it refuses nothing. | Looked. NOT ON PATH as a gate: the in-game checks cover those files. |
| Blind challenge (Stages 4 and 5) | `maturation.py next`: "blind cycle 1 exit absent: no record yet"; the exit tests `order`, `version`, `hold` pass. Judge brief `blind_round` reads CALIBRATED (`refusal_contract.py calibrate --no-run`, not stale). | Looked. The next step itself. |
| Judge calibration on the later path | `live_game`, `repaired_check`, `walk_brief`: CALIBRATED with "a calibration is due" (brief edited since). `maturation_advance`: CALIBRATED on Archmagi (generated where read; it reads UNTESTED on a machine with no cache). | Looked. RARE: a due recalibration, not a removed status. |
| Pipeline checks on Ignition content | Rerun on Archmagi at `fa9c475ad27`: `Utils/selftest_sound_paths.py` FAIL: `RM_Ignition_Sounds.xml` clipPath `Misc/Fire/BurningLoop` resolves to no sound file (line from `9f5cb47385`, 2026-12-03). `Utils/selftest_paint_list.py` FAIL: `mandrake.rm.biomes` hard-depends on `mandrake.rm.ignition`, which is no paint-list member (the dependency came with Pyrelands work, `74758fafc0`, 2026-12-06, in Pyrelands' `About.xml`). Neither is in Ignition's test table. Both are on `polish.md` line 34. | REAL DEFECTS in mod content. RARE for this route: the sound fault can log a red error when that sound first plays in game; the paint-list fault is Pyrelands' and the biome mods' (on hold). The sound fault waits for Ignition's next run (`polish.md` line 34); the paint-list fault waits for Pyrelands' or the paint list's owner. |
| Live plan, in-game acceptance, game locks | No in-game visit of 0.2.0 yet. Locks ArchBig and ArchSmall FREE (1:50 PM PST). The tip-check red in `selftest_game_lock.py` is being repaired by another helper of this session. | Looked. NOT ON PATH for the blind round; read again before Stage 6. |
| Walk brief and his walk | No completion. Only the owner passes the walk. | NOT ON PATH now. |

Open items read for this pass (`open_items.txt` of this reading, 20 name or title matches): each is a Conductor-owed
or design item (`RIMMANDRAKE_STAGE_IGNITION_MIDDAY_SAVE_FOR_HIS_SECOND_LOOK`,
`RIMMANDRAKE_BRING_IGNITION_EXPLORATION_TO_HIM_THEN_NARROW_TOGETHER`, the holds and switches of 2026-12-02 to
2026-12-04) or another mod's work (`RIMMANDRAKE_TURN_DUNE_WIND_SUNWARD_DEFAULT_BLOWS_AWAY_FROM_SUN`,
`WAR_LAB_CRATER_HOOK_1`). None is a pipeline fault on this route: NOT ON PATH.

The pipeline flaw that let the stamps go stale while the mod was parked is filed as `RIMMANDRAKE_RESTAMP_PARKED_MOD_CERTIFICATES_AFTER_PIPELINE_EDITS` (filed 3:08 PM PST, landed with this list).
