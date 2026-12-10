# ColdStorage: next version (after the current build)

Divergent work: anything that extends the current vision of ColdStorage. Each entry is a pre-written ticket with its acceptance test, who proposed it, when, and why it was not taken now. **Protected: append-only for agents; removing an entry is his call.** No version opens from this file: his review of the scope comes first.

## COLD_STORAGE_CHAMBER_BUILD_DRINKS_CHILLER: the drinks chiller, the cooling chamber stocked for a cantina's drinks (moved from the ledger 2026-12-01)
- **What the player sees:** a "drinks chiller" in the cooling ladder. It is the 2x2 cooling chamber with the same power, range and chemfuel option, but it starts at a cellar-cool 4 C and its shelves are set for drinks (beer, milk, blue and green milk, Vanilla Brewing Expanded drinks). The player can widen the filter like any shelf. Interim art: the chamber's.
- **Design:** `design/RimStarWars/cold_storage_line_2026-10-26.md` §4.1 (the `RSW_CoolingChamber` row, "drinks-chiller label variant") and §2 (the canon "Chiller / drinks chiller" row). `design/concepts/ColdStorage/admission_proposal.md` puts it at "later (0.2.0)".
- **What is built:** the def `RSW_DrinksChiller` in `src/RimStarWars/Cuisine/Defs/RSW_CoolingUnits.xml` (mod `mandrake.rsw.cuisine`, `MayRequire="mandrake.rm.coldstorage"`), at `b7e5a76822c`. The comps fault (`<comps Inherit="False">` dropped the Ideology style comp) is fixed at `82601c3c80f1` (`DRINKS_CHILLER_FIX_COMPS_DROP_STYLEABLE`): chamber and chiller are siblings under the abstract `RSW_CoolingChamberBase`. Offline: `python3 src/RimMandrake/ColdStorage/selftest_coldstorage.py` pins both (214 passed, 0 failed on 2026-12-01).
- **What it still needs:** the in-game checks only. No in-game run is recorded for the chiller.
- **Acceptance test (when the version opens, as plain bars):**
  - with Cold Storage and Cuisine loaded, the player can build a drinks chiller after the cooling-units research and air conditioning; it places as 2x2, it starts at 4 C, and its shelves take drinks;
  - the chiller has its own entry in Cold Storage Mod Settings (buildable on/off, chemfuel option), and the chemfuel switch works as on the chamber;
  - a built chiller offers an Ideology style choice like the chamber (the `DRINKS_CHILLER_FIX_COMPS_DROP_STYLEABLE` check).
- **Why not now:** the owner's game-work pause (2026-11-27, 2026-11-29: Pyrelands and FlowWorks advance; every other mod's game work waits). ColdStorage 0.1.0 is open with no locked design.
- **Moved whole from the ledger 2026-12-01** by the Workshop Pipeline's Shape run (seat BENCH): the item's title ("was not built") was overtaken by `b7e5a76822c`; only its in-game checks stayed open, and a mod keeps its own open work (CLAUDE.md §Mods keep their own state).

## Built extras moved to the next version at Designer stage 2 (2026-12-10, run rm-role-designer-1796924895, record.json d_extras_to_next_version)
Each one ships in 0.1.0 switched off behind a Mod Setting that defaults off, labelled as next version; its switch-off ticket (with its acceptance test) is written at Designer stage 3.
- **Salt-crust** (RM_SaltCrustMeat/Fish bills, RM_SaltCrusted* goods): meat and fish packed in salt keep until the crust is broken. Not the root: a second seal on the resin seal's engine, not named in his words; salt comes only from VCE or Terminal Biomes. First candidate to return if his walk finds seals missing on a treeless map.
- **Sand-drying box** (RM_SandDryingBox, RM_SandDried*): dries food when it is hot outdoors. Not the root: slow-rot preservation, not a seal, not named by him.
- **Brine crock** (RM_BrineCrock, RM_Pickled*): pickles food to rot at 0.05 of normal. Not the root: slow-rot preservation, not a seal, not named by him.
- **Frost aging** (CompColdAging, frost-aged delicacies at or below -25 C for 15 cold days): Not the root: a second taste route beside seal aging. Its ticket adds the Mod Setting it lacks today.
- **Evaporative crock** (RM_EvaporativeCrock): pre-power cold in dry air. Not the root: the powered units carry cold storage from the first powered research.

## Idea: a pawn frozen in carbonite (Designer stage 2, 2026-12-10, record.json d_carbonite_food_only)
- **What the player would see:** a prisoner or a downed pawn frozen into a carbonite slab that holds them unchanged and can be thawed, the most famous canon use of carbonite.
- **Why not now:** 0.1.0 reads his "the famous canon carbonite storage" as the built food press; a pawn slab holds people, not food, and sits beside vanilla's cryptosleep casket. Not designed, not built. Acceptance test: none, an undesigned idea.

## Switch-off ticket filed (Designer stage 3, 2026-12-10, run rm-role-designer-1796925312)
- `RIMMANDRAKE_SWITCH_COLDSTORAGE_EXTRAS_OFF_UNTIL_NEXT` switches the five extras above and the drinks chiller off by default, adds frost aging's missing switch, and owns the decoupling of Cuisine's preserved dishes (`RSW_PreservedDishes.xml` uses `CompColdAging`). Its acceptance test is in its item file. Recommendation on retirement: none; each serves an experience he named or may want back (tastes, pre-power cold), so each waits for the next version, not retirement.
