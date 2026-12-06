# WB-kind-HEAVY-FLYER-TIER-FOUR-REBUILD-UNRULED-AT-SITTING-20261206-040513

State: done for this run. 1 member, part built, part refused with its reason.

- `FLYER_TIER_FOUR_REBUILD_UNRULED_AT_SITTING` (32 rows of `design/RimMandrake/flyer_regen_plan.json` at the start):
  - Built: RM_Kirruk (it flew on the vanilla Chicken frames) and RM_Krizzak (its flight frames were a different-looking
    generated moth) fly on body-locked cut-outs of their statics, d2466ad2935. New `flyer_cutout.py` wing option
    `copy` (promise a-copy-wing-leaves-the-plate-whole; the fresh reader repaired the plate's RGB under alpha 0 in
    1248030bb6e and flagged the file). Three fresh judges: `design/RimMandrake/flyer_tier_four_judge_2026-12-06.json`
    (round 3 all six facings PASS). `flyer_gate.py flipbook Krizzak Kirruk` exit 0; `audit --strict` exit 0.
  - Fixed, no ticket: the flyer census listed the retired donor def Aiwha only on a host with the donor pack, so
    `audit --strict` read red here after 63f0f5f3e9f; 1fe83c60037.
  - Refused by bundle: the other 29 rows wait for their biome sitting (the item's own gate); note on the item.

Next: nothing in this run. The 29 rows resume when a biome that holds one advances.
