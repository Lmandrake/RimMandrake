# WB-cause-MURROWBULB-ICON-REDRAW-STILL-A-POTATO-20261203-150306 (cause:MURROWBULB_ICON_REDRAW_STILL_A_POTATO) — DONE 2026-12-03

| member | class | outcome | commit |
|---|---|---|---|
| RIMMANDRAKE_REDRAW_RAW_FOOD_ICONS_THREE_STILL_POTATOES | REAL | closed: RM_RawThrannagourd, RM_RawCrimmelroot, RM_NabbuqBladder wear their own 256 px icons (Codex edit from each plant picture, fresh rm-judge PASS x3, art install) | b7d7a21639 |

Verdicts: infrastructure/state/delegated/2026-12-03/RM_RawThrannagourd__icon.json, RM_RawCrimmelroot__icon.json, RM_NabbuqBladder__icon.json.
Nabbuq bladder: the potato retint `<color>(92, 66, 150)</color>` is removed with the placeholder (the own icon is drawn indigo).
Offline: selftest_longshade_lint/_fuzz, selftest_feverwood_lint/_fuzz, selftest_crackedlands_fuzz, CrackedLands selftest_crackedlands_static PASS.
Fresh read of b7d7a21639: CrackedLands PASS (sealed); LongShade read FIX on a pre-existing duplicate sowTags (not this change), repair refused by the game-work pause; FeverWood COULD NOT LOOK (owner hold).
Filed: RIMMANDRAKE_MERGE_DEF_FIELDS_GIVEN_TWICE_SOWTAGS_AND_NUZZLE (sowTags twice in RM_Thrannagourd and RM_Crimmelroot, nuzzleMtbHours twice in RSW_KellDragon).
Live pass: UNRUN. FeverWood is owner-held; LongShade and CrackedLands game work is paused (only Ignition advances). Command when free: deploy each mod's small list and look at the three items in a stockpile (L1 load: no texture error for Things/Item/Resource/<defName>).
Scratch: /mnt/d/ClaudeWork/scratch/wb_potato_icons.
