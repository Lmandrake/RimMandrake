# WB-item-RIMMANDRAKE-REMAKE-ODDU-OPEN-CLOSED-NO-FACINGS-HYDROCARBON-INEDIBLE-20261205-181609

Member: `RIMMANDRAKE_REMAKE_ODDU_OPEN_CLOSED_NO_FACINGS_HYDROCARBON_INEDIBLE` (claimed 2026-12-05, seat BENCH, home
`mod:TerminalBiomes`). Owner's order of 2026-12-05. Art runs on its own schedule, so the game-work pause does not
hold it.

## Group 1: defs and code (landed by another run)

- Commit 379b8cb770 (landed 11:03 PST, while this run built the same order) holds the sessile oddu, the
  aurora-driven open/closed picture, the oddu shell item and the inedible hydrocarbon life, with
  `validation.py` chains `chill_hydrocarbon_inedible` and `chill_sessile_one_picture`.
- This run's own build of the same order was dropped unpublished (local branch `oddu-mine-superseded`). Only the parts
  that 379b8cb770 lacks were kept.

## Group 2: the art and what this run adds

- Seven pictures drawn on the artpipe, judged PASS by a judge that did not make them (rm-judge, delegated), installed
  with `art install`: `RM_Oddu_Open{A,B,C}`, `RM_Oddu_Closed{A,B,C}`, `RM_OdduShell`.
- `RM_Oddu` kind: variant A on the life stages, B and C as alternate graphics (chance 0.667). `RM_OdduShell` draws
  its own icon.
- `validation.sessile_checks`: each variant shows two different pictures, three variants. Red on 379b8cb770, green
  now; two new mutants in `selftest_chill_hydrocarbon_sessile.py`.
- The facing census owes no facings for the oddu: 9cf256571f (the Tarnn run) made it honour `useFixedRotation`, so
  this run's own `noFacingsByDesign` list was dropped as a twin.
- `regen_eligibility.py` reads AlternateGraphic picture fields (the gate refused the closed B and C paths).
- `biome_rulings.md` §Hydrocarbon life is inedible to us.

## Art notes

- The first closed jobs failed: `derive_from` a master in failed/. Refiled with `reference` = the r4 south render
  (`owedface_RM_Oddu_v3_south`). B and C were refused twice by the footprint check (crest spikes), then passed.
