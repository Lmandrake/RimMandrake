# PLACEHOLDER ART — what is left to replace under BACTA_TANK_ART_1

`RSW_Bacta.png` (128x128) is finished art since 2026-12-05: the artpipe render `bacta_canister`, kept by a delegated
judge (`infrastructure/state/delegated/2026-12-05/BACTA_TANK_ART_1.json`). `RSW_BactaPatch.png` is the artpipe render
`phfix_RSW_BactaPatch_b`, installed by the bulk accept of 2026-10-18.

`RSW_BactaSpray.png` (128x128) is still the procedural (PIL) placeholder drawn for BACTA_SIDE_ITEMS_1: an aerosol
canister in the fluid's pale blue. Its render was cut by the judge (a household trigger-spray bottle); the redraw
waits on the route recorded on BACTA_TANK_ART_1.

## Constraints the real art must keep

- **128x128, transparent background**, silhouette inside roughly the middle 70%
  so it reads at `drawSize 0.85` on a stockpile tile and in the trade window.
- It is a **sealed canister of fluid**, not a pill, not a syringe, not a
  medicine kit — bacta cannot be applied by hand in this mod, only poured into
  a tank. The art should not suggest a usable medical item.
- Pale luminous blue is the fluid's identity colour; it is also hardcoded as
  `BactaTuning.FluidColor` = `Color32(123, 220, 255, 75)` for the tank's fill
  quad. Keep the item and the tank fill reading as the same substance.
- The def references it by texPath `Things/Item/Bacta/RSW_Bacta` — **art binds
  by texPath, not by defName**, so a replacement must land at exactly that path.
