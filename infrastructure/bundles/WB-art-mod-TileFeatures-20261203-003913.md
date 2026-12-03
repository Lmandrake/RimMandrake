# WB-art-mod-TileFeatures-20261203-003913

## Members
- TILEFEATURES_ART_REDRAW_BORROWED_SAGUAROS: REAL -> fixed, closing.

## Done
- fd13c199a7: red check `python3 src/RimMandrake/TileFeatures/validation.py --art` (9 findings); stale checks repaired
  (FlowWorks liquids, RM_LoneMountain: 10 false reds gone).
- f270b5c1ac: 15 pictures (6 cacti x 2 variants at 256 px, 3 vents at 512 px) drawn through the Codex image door,
  fresh rm-judge KEEP x15 (infrastructure/state/delegated/2026-12-02/), art.py install, defs re-pointed; check green.
- 99ad718788: LIVE CHAIN step 1 reads texture errors for the own art.
- 09a62c0583: fresh reader's repair (test gap: vent gas comp required; selftest_tilefeatures_vents.py).
- Live: UNRUN. TileFeatures has never cold-loaded and has no modcheck `suite`; its first cold load is
  VEE_FLORA_VENTS_BUILD_XML_FIRST A3, which now reads the texture lines (note on that item).
Scratch: /mnt/d/ClaudeWork/rimmandrake/tf_art/
