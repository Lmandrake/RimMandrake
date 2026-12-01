# COLD_STORAGE_CHAMBER_BUILD_DRINKS_CHILLER — the drinks-chiller variant of RSW_CoolingChamber

## spec
The cooling chamber stocked for a cantina: same body, power, range and chemfuel option as `RSW_CoolingChamber`, a
4 C start and a default filter of drinks. Design: `design/RimStarWars/cold_storage_line_2026-10-26.md` §4.1 (the chamber row, "drinks-chiller label variant") and §2.
Built at `b7e5a76822c`; its styleable-comps fault fixed at `82601c3c80f1` (`DRINKS_CHILLER_FIX_COMPS_DROP_STYLEABLE`).

## refs
file: src/RimStarWars/Cuisine/Defs/RSW_CoolingUnits.xml
file: src/RimMandrake/ColdStorage/selftest_coldstorage.py
def: ThingDef/RSW_DrinksChiller

## criteria
- O1 L0: `selftest_coldstorage.py` pins the chiller as a sibling of the chamber under `RSW_CoolingChamberBase`
- A1 L1: with Cold Storage + Cuisine loaded, the chiller is buildable after RSW_CoolingUnits + AirConditioning,
  places as 2x2, starts at 4 C and its default filter takes drinks
- A2 L1: the chiller has its own entry in Cold Storage Mod Settings and the chemfuel switch works as on the chamber

## verify
`python3 src/RimMandrake/ColdStorage/selftest_coldstorage.py` (offline). A1 and A2 are in-game checks of the
ColdStorage mod; they move to its next-version list (`design/concepts/ColdStorage/version/next_version/README.md`).
