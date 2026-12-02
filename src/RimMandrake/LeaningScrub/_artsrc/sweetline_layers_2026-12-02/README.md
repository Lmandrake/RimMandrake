# Sweetline B and G: the trunk repair (2026-12-02)

These scripts made the installed `RM_SweetlineTrunkB.png` and `RM_SweetlineTrunkG.png`. The canopies were installed
unchanged.

- Source pictures: the second-round painted pairs in Archmagi's art store. The trunks are `593334a088d7` (B) and
  `99783a8feedc` (G). The canopies are `eb22b80d31b3` (B) and `fd67da86114f` (G).
- Fault: in the far overlay, each close trunk's right fork showed in an open gap of its canopy. The judge refused it
  on registration ("The letters A to N still aligned trunk to canopy").
- `sweetline_trim.py <trunk> <canopy> <out>` finds the trunk pixels that leave the canopy silhouette (the canopy is
  upscaled to 1280 px and grown 4 px). It removes the large components in the upper half of the trunk, and their soft
  fringe. It removes thin strands left along the cut, drops the tip that the cut left floating, and feathers the new
  edge over 3 px.
- `sweetline_taper.py <in> <out> 591,745 578,772 611,794` (G only): the trim left a vertical edge on the right prong.
  This script re-tapers that edge along a quadratic curve, with anti-aliased removal and light bark shading inside
  the new edge.
- `sweetline_panels.py <Utils dir> <letter> <trunk> <canopy> <out dir>` makes the judge panels: the trunk at 128
  px/cell cut at alpha 128, the canopy alone beside trunk under canopy at 32 px/cell, and a true-scale panel.
- Verdicts: `infrastructure/state/delegated/2026-12-02/RM_SweetlineTree__layers_{B__B,G__G}.json` (art_eval runs
  `sweetline_bg_trim_keepA_20261202` and `sweetline_g_taper_20261202`).
