# Work bundle WB-art-mod-LeaningScrub-20261202-223603 (art:mod:LeaningScrub)

Host SteveDesktop, seat BENCH. Scratch and candidates: `/mnt/d/ClaudeWork/scratch/sweetline_bg/` (scripts committed
in `src/RimMandrake/LeaningScrub/_artsrc/sweetline_layers_2026-12-02/`).

## Intake (step 1)

| ticket | class | evidence |
|---|---|---|
| SWEETLINE_CANOPY_REDRAW_TRUNKS_THAT_EARN_IT | REAL | 12 of 14 pairs painted (c5f03246b3); B and G kept their original stand-ins: the judge refused each close trunk's right fork, which showed in a canopy gap in the far overlay |
| SWEETLINE_TRUNK_FIX_HARD_CROP_LINES | REAL | `check_sweetline_trunks.py` red on B and G (flat top and flat bottom) |

One group: the same files (the B and G trunk and canopy PNGs). LeaningScrub is held, but the owner's note of
2026-12-02 frees the art work and the offline crop check. No live run, by that hold.

## Work

- The B and G round-2 candidates were recovered from Archmagi's art store (`/mnt/d/ClaudeWork/rimmandrake/artstore`).
  SteveDesktop's store does not hold them.
- The fork was trimmed where it leaves the canopy silhouette. G's right prong was re-tapered after a judge found a
  vertical cut edge (X_CROP).
- Judge input fault, repaired: the earlier rounds' "Owner keep" sibling panel was each letter's own whole-tree
  picture. Only whole-tree A (1e3c294c02b7) is owner-kept. The B and G verdicts were re-run against A.
- Fix that had no ticket: `canopy_art.py` would have replaced all 14 painted pairs on one ordinary run. It now refuses
  (cad043c9cd). The fresh reader repaired the `--sheet`-alone case and flagged the file (0ec253ef2c).

## Outcome

| ticket | outcome | commit |
|---|---|---|
| SWEETLINE_CANOPY_REDRAW_TRUNKS_THAT_EARN_IT | closed: all 14 pairs painted and judged; B and G ACCEPT (art_eval runs sweetline_bg_trim_keepA_20261202, sweetline_g_taper_20261202) | 762875f4258b |
| SWEETLINE_TRUNK_FIX_HARD_CROP_LINES | closed: `check_sweetline_trunks.py` PASS all 14 (red on B and G before) | 762875f4258b |

Live look at close zoom in game: UNRUN, because LeaningScrub is held by the owner (no live runs). Command for when the
hold lifts: `python.exe src/RimMandrake/BiomesShell/canopy_debug.py L2` (near zoom: trunk shown) and `L1` (far zoom: canopy drawn).
