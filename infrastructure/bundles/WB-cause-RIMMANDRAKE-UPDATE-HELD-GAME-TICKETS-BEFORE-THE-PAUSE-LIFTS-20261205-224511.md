# WB-cause-RIMMANDRAKE-UPDATE-HELD-GAME-TICKETS-BEFORE-THE-PAUSE-LIFTS-20261205-224511

One member: `RIMMANDRAKE_JUDGE_WRECK_ROSTER_ON_FRESH_MAP_PLAY_ZOOM`. One group, done in run
rm-detached-bench-rimmandrake-judge-wreck-roster-on-fresh-1796510775 (2026-12-05).

## Class
REAL, split in two halves:
- Art half (runs past the game work pause, standing_rulings.md §Art runs on its own schedule): a new roster contact
  sheet and a fresh judge.
- Live half (a fresh 1.7 map, a play-zoom screenshot, `prove_junk_roster_live.py A1`): a live run of StarWarsPatches,
  which is not on the advancing list. It waits for the game work pause or for StarWarsPatches on the advancing list.

## Done
- Home `game:dungeons-and-wreckage`, group `art`. Shape: 4 parts (ledger 8b171fa571).
- Contact sheet `design/Jawa/worldbuilding/junk/contact_sheet_2026-12-05/` (128 defs, 415 pictures).
- Judge verdict `infrastructure/state/delegated/2026-12-05/junk_roster_contact_sheet.json`: REFUSED, 120 KEEP / 8 REDO.
- Fixed at 7d9c8a7519 from art that already existed: RUT_FallLineWreckHull and RUT_FallLineWreckCarapace name their
  installed renders (fresh judge KEEP, `junk_roster_repairs.json`); the Rakatan vault renders installed (fresh judge
  REDO on D2, 256 px for a 3x3 building). Fresh reader of the two def files: PASS.
- 6 artpipe jobs filed for RUT_FallWreck_Hull/Cargo/Tank (`infrastructure/artpipe/art_lists/judge_wreck_roster_redo_2026-12-05.json`).

## Open
- Conductor route on the shape: fill_queue's eligibility gate (his rule of 2026-10-19) bars a re-render of
  RSW_Junk_AncientTank_02, the vault (D2) and the casket east view; a retire of slot 02 needs his words or a Conductor
  act. Same class as BACTA_TANK_ART_1.
- When the 6 RUT_FallWreck_* renders finish: a fresh judge, then `art install` into
  `src/RimUtinni/FallLineArrivals/Textures/Things/Building/Wrecks/<def>/` and repoint the three texPath lines.
- The live half, when the game work pause lets StarWarsPatches run.
