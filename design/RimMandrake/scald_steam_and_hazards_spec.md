# The Scald: the rulings on its steam, its boiling water and the clothes against them

What the Scald is stands in `design/truestore/biome_the_scald.md`. This page holds only the rulings of
2026-09-25 and 2026-11-06 that the code and its check
(`src/RimMandrake/Utils/selftest_rindcoat_scald_clock.py`) name by section. The full build spec is in git:
`./old-designs show design/RimMandrake/scald_steam_and_hazards_spec.md`.

## 1. Always true of the water and the steam

1. The water can never be drunk. Only its distilled breath can.
2. Nothing crosses the boiling water for free, and no garment reaches full immunity: the exposure clock
   keeps a floor of 8%.
3. The creatures of the Scald are immune to its water. They are the water's own life, not a route that a
   player can wear.
4. Nobody drains, cools or tames the Scald. The still day is a pause in the steam, never in the boil.
5. A pawn is either on the beach (steam) or on the sea floor under boiling water. There is no place on the
   surface, and only the ship goes down.

## 5. What protects

The user, typed 2026-09-25: *"Industrial research for a boil-suit, but advanced vacsuit-types should be able
to handle it too. And then there's the Royal Rind from the fruit of the great Bole."* The protection is the
ordinary heat armor (`ArmorRating_Heat`). A roof stops the steam clock, and the ship is a roof. The wider table
of clothes is `exposure_gear_matrix_spec.md`.

### 5a. The Royal Rind

- The rind coat is Neolithic: the tailoring bench, no research. The fight for the fruit is the price.
- Rind clothing gives extreme insulation against heat and cold.
- **Ruled 2026-11-06, by card (`RINDCOAT_TUNE_NEAR_IMMUNE_AFTER_ALL`): the coat is NEAR-IMMUNE to the steam.**
  *"Royal Rind coat vs. the Scald's steam: what should the rind coat do against steam? → Near-immune: tiny
  floor."* The coat alone sits on the 8% floor at every quality, never at zero.

## 9. The user's rulings of 2026-09-25

By card:

1. Unprotected in the steam: dead in under two days.
2. Burns from the water are ordinary burns.
3. The boil-suit is Industrial research.
4. Advanced vacsuit types protect.
5. A Mod Setting may switch the burn of the water off; it is on by default.
6. The Royal Rind, from the greatbole's fruit, is a source of protection.

Typed: *"To make clothing out of the Royal Rind would render you immune to heat and cold to extreme levels,
yes. Neolithic, yes. Yes, deep water should burn harder. Yes, a native would need a gene, but we don't have
any plans for that at this time"*:

7. Rind clothing protects against the steam too, and against extreme heat and cold (§5a).
8. Rind clothing is Neolithic. The ladder reads rind, boil-suit, vacsuit.
9. Deep boiling water burns harder than shallow water.
10. A humanlike native would take a gene. None is planned.
