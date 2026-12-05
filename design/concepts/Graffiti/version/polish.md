# Graffiti: Polish list

Polish improves play but is not part of passing 0.1.0. Each entry is moved here only with his confirmation, marked in the decision (owner, by card 2026-11-13).

*Empty at entry on 2026-11-15: the latest coverage verdict (rm-coverage-judge-1794753924) has no open gap to sort.*

- `src/RimMandrake/Graffiti/Textures/Things/Filth/Art/RM_Graffiti_Vandal/vandal_0..5.png` (all six): a blurred brown smudge sits mid-mark, with faint horizontal banding; at play size it reads as overpaint (blind look 2026-12-02, `design/concepts/Graffiti/acceptance/vandal_signage_blind_look_2026-12-02.md`).
- `src/RimMandrake/Graffiti/Source/RaiderPressure.cs` (`PressureFactor`) or `src/RimMandrake/Graffiti/Source/RM_GraffitiMod.cs` (`ExposeData`): a hand-edited non-finite `raiderPressurePush` loads unclamped and gives NaN raid points; treat it as `PushDefault` (blind cycle 2, `blind_challenge/cycle_2/lane2/faults.json`; was RIMMANDRAKE_CLAMP_GRAFFITI_PUSH_ON_LOAD_NAN_REACHES_RAIDS).
- `src/RimMandrake/Graffiti/Source/SelfTest/GraffitiFuzz.cs`: add the four kernel cases that only blind lane 1 caught (VisitCharge cap, Combine's numb, PaintsEdgeOn, FitBudget; properties in `blind_challenge/cycle_2/lane1/BlindLane1.cs`; was RIMMANDRAKE_EXTEND_GRAFFITI_FUZZ_RULES_ONLY_LANE_ONE_SAW).
- `src/RimMandrake/Graffiti/Source/Kernel/RM_GraffitiKernel.cs` (`NetBeauty`): an awful hand's weathered scrawl can inspect less ugly than its same-day tally (-5.23 against -6.0 at day 9.5); wear the vandalism apart from the craft (was RIMMANDRAKE_KEEP_WEATHERED_SCRAWL_UGLIER_THAN_FRESH_TALLY).
- `src/RimMandrake/Graffiti/ship_check.py`: the art clause cannot see `UI/Designators/RemovePaint` (a vanilla AssetBundle texture), the settings clause expects 6 fields and the label "Sacred Marks" (the mod ships 11 scribed fields), and the review clause reads the retired "37 files not CLEAN"; mend before the ship gate is next used (was RIMMANDRAKE_MEND_GRAFFITI_SHIPCHECK_STALE_LABEL_BLIND_BUNDLE and RIMMANDRAKE_SEAL_GRAFFITI_SHIP_CHECK_FROM_THE_DEPLOYED_INSTALL).
