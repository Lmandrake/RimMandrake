# FlowWorks arrival-four judge-error evidence

Ticket: RIMMANDRAKE_RECORD_FLOWWORKS_WALK_LOOK_JUDGE_ERRORS_ARRIVAL_FOUR.
This record completes the ticket's offline recording task. This record does not pass FlowWorks or change any mod, art, station line, judge brief, or live game. The original look remains NOT READY.

## Evidence and scope

`original_look.json` is the exact saved arrival-four look from commit `073c6a4266`, before the same live filename was overwritten by later looks. `source_events.json` preserves the original filing and both evidence notes, including their event timestamps and authors. `record.json` traces fourteen original claim groups and one later counterexample to tiles and dispositions. Tile lists in `record.json` give representative references, rather than an exhaustive image inventory for every station; `later_tiles` identifies later captures separately. Statements marked **reported corrected** describe the later recorded correction, rather than a new independent judgment of every historical capture.

The first note is not accepted wholesale. The later note at event `1797253096848206080` and `git show 4efb0eee06` identify both corrected judge guidance and recurring real faults. In particular, St 64-67 towers, St 31 mooring posts and St 97 winch line were retained on `RIMMANDRAKE_REDRAW_FLOWWORKS_WALK_LOOK_ART_FAULTS_WITH_CODEX`. The station-31 drain mouth also recurred as a real fault; the drain-mouth fault is not explicitly listed on that art ticket. Station 1 feet tails and stations 27/98 damp patchwork also recurred as real faults in that commit message. The listed dispositions are historical; this record makes no claim about their current repair status.

## Five unopened crops

The original look explicitly lists the five crops below. The filing called them empty dirt margins. The original capture directory is absent on this machine, and those two source tiles were not found in the surviving scratch evidence. Their contents are **not independently verified**. The demonstrated error is an incomplete look, not a clean visual result. Missing reads continue to prevent READY in `walk_look.decide` and are asked for again by `_judge_part`.

- `look: Works, three grades: the judge never opened tile t02_x200_z109_c00_x200_z109 (look/95_Works_three_grades/t02_x200_z109.png)`
- `look: Works, three grades: the judge never opened tile t02_x200_z109_c01_x204_z109 (look/95_Works_three_grades/t02_x200_z109.png)`
- `look: Works, three grades: the judge never opened tile t02_x200_z109_c02_x208_z109 (look/95_Works_three_grades/t02_x200_z109.png)`
- `look: Works, three grades: the judge never opened tile t03_x212_z109_c00_x212_z109 (look/95_Works_three_grades/t03_x212_z109.png)`
- `look: Works, three grades: the judge never opened tile t03_x212_z109_c01_x216_z109 (look/95_Works_three_grades/t03_x212_z109.png)`

## Station 90 label claim

The original look contains three separate station-90 faults:

```text
FAULT station 90 Bodies under tar: The two signs over the bodies in tar are plain grey glossy blobs drawn overlapping each other at the top of the pit. They look like a placeholder, not a clear still sign for a colonist and a muffalo. (tile look/90_Bodies_under_tar/t00_x140_z108.png, cells 140,111,4,3)
FAULT station 90 Bodies under tar: The 'Semyon' label floats alone in the lower right of the tar pit, far from both blobs, so it is not tied to any body. The muffalo has no label at all. (tile look/90_Bodies_under_tar/t00_x140_z108.png, cells 144,111,4,3)
FAULT station 90 Bodies under tar: The dead colonist in clear water has no name label, while the colonist under tar shows 'Semyon', so the two pits label their bodies differently. (tile look/90_Bodies_under_tar/t01_x152_z108.png, cells 152,111,4,3)
```

Only the clear-water corpse-label comparison was called a judge error by the filing. Its original tile `look/90_Bodies_under_tar/t01_x152_z108.png` is absent. The surviving later station-90 comparison in `/mnt/d/ClaudeWork/scratch/fwjudge2/small/90_t00_x140_z108.jpg` shows a living label **Chef**, rather than the original **Semyon**, and cuts off the right-hand pit. The later comparison cannot decide the original missing-label claim. The filing's vanilla-label assertion is retained as an unverified historical claim; the other sign faults are not excused. No re-judge of station 90 or 95 ran for this record.

## Claim dispositions

| Claim | Stations | Reading | Disposition |
|---|---|---|---|
| station_95_unopened | 95 | coverage failure | The original saved look lists five unopened crops. Empty dirt margins were asserted by the filing note; those five crops are unavailable here, so their contents are not independently verified. The coverage refusal stands. |
| station_91_92_battery | 91, 92 | reported corrected | The filing identifies a vanilla battery and building shadow. The later note records battery guidance at 4efb0eee06; pool overlap was a separate real fault. |
| station_2_vanilla_body | 2 | reported corrected | The Thin colonist body and ground scatter were identified as vanilla. The later record names the legless colonist guidance; mod draw faults remain judged. |
| station_3_7_86_sun | 3, 4, 5, 6, 7, 86 | reported corrected | The filing attributes the face lighting to RM_PitReliefMath.FaceLight and the visible torsos to RM_SubmergeDraw. The later station lines name game-sun light and the unswallowed colonist; this does not excuse unrelated joins or rendering faults. |
| station_1_pit_geometry | 1 | partly withdrawn by later evidence | The filing explains wedges, stepped depths, submerged wall feet and bevels. Later station guidance names designed geometry, but the 4efb0eee06 commit records recurring foot tails as real faults. No blanket dismissal of station 1 is supported. |
| station_26_sluice_cap | 26 | reported corrected | The filing identifies a submerged wall face and upright wooden post cap; the later note records the station-line correction. |
| station_28_lifted_sluice | 28 | reported corrected | The filing identifies the upward-lifted open gate, liftCells=0.56, and the 2026-10-24 ruling. Later station guidance describes the lifted sluice; unrelated visible faults remain judged. |
| station_31_art | 31 | partly withdrawn by later evidence | Stepped wall depth was explained, but the later note explicitly withdraws the claim that mooring posts and the drain mouth are judge errors: they recurred in 2-3 of 3 passes. The separate art ticket explicitly carries the mooring-post fault; the drain-mouth fault remains a recurring real fault in the re-judge. |
| station_97_frame_line | 97 | partly withdrawn by later evidence | The upright gate frame is explained by 2.5D projection. The later note explicitly retains the winch-line fault on the separate art ticket; approved intent does not establish correct visible joins. |
| station_64_67_towers | 64, 65, 66, 67 | partly withdrawn by later evidence | The original projection explanation did not dispose of the visible fault: the later note says invisible N-S towers recurred in 2-3 of 3 passes. They remain on the separate art ticket. |
| station_86_98_pawn_shadows | 86, 98 | reported corrected | The filing identifies morning pawn shadows cast southwest. The later brief correction names low-sun shadows. Damp-ground patchwork is a separate fault, not excused by this entry. |
| station_90_corpse_label | 90 | unverified historical claim | The filing says vanilla corpses have no label and Semyon is living. The original clear-water crop is unavailable, and the surviving later comparison shows a living label Chef rather than Semyon. No equivalent image or fresh re-judge proves the original claim; no new exemption or mod change is justified here. |
| station_89_rice_sprout | 89 | reported corrected | The filing identifies vanilla Plant_Rice multi-sprout art. The later correction explicitly names the sprout in the brief and station line. |
| black_pit_rim | 28, 60, 61, 62, 78, 86, 91, 93, 98 | reported corrected | The filing identifies the thin black rim as the 0.2.0 design. Later station lines identify that outline; this is no exemption for broken edge continuity. |
| station_27_98_damp_ground | 27, 98 | partly withdrawn by later evidence | The later correction supplies stepped-damp-ground context but its commit message records damp patchwork recurring in 2-3 of 3 passes as a real fault. This added entry prevents the broad original lighting claims from dismissing that fault. The station-27 tile is from the later re-judge, not the original look. |

## Outcome check

Compare `original_look.json` with `git show 073c6a4266:design/concepts/FlowWorks/version/walk_brief/walk_look_arrival_4.json`, then compare the claim dispositions with `source_events.json` and `git show 4efb0eee06`. The source and report checks are in the job's `check_evidence.py`; the checker passed only after this record existed. Existing offline cases `selftest_walk_look.py::t_a_crop_the_judge_skipped_is_asked_for_again`, `t_the_brief_names_base_game_upright_draws_and_low_sun`, and `t_flowworks_station_lines_identify_intentional_draws` passed before this record was written. The existing offline cases guard the already-correct coverage refusal and narrow exemptions, rather than prove missing pictures clean.

## Unread evidence

The original directory `/mnt/d/ClaudeWork/rimmandrake/showings/walk_look_FlowWorks_20261213_213937_rm_walk_look_flowworks_1797226769` is missing. In particular, the clear-water corpse tile and the two station-95 margin tiles could not be read. No visual claim in this record is promoted to a fresh clean judgment, and no current walk result is overwritten. The ticket asks for recording the errors and no mod changes; a new live staging or new judgment is outside that completed record-only task.
