# Water-breathing: remaining build contract

Open item: `AQUATIC_WATER_BREATHING_GENE_1`. Current sea-floor air and suit rules are in `design/truestore/biomes_overview.md`; species canon is in `design/RimStarWars/canon_references/`.

## Built mechanism

`RSW_WaterBreathing` is defined in `src/RimStarWars/StarWarsRaces/Defs/GeneDefs/RSW_Aquatic.xml`. It sets water-cell cost, carries FlowWorks drowning immunity behind MayRequire, and is named in the SoakingWet nullifying-gene patch. FlowWorks must honour the immunity at its drowning call, not assume that a GeneDef prevents a hediff being added.
The item records a live test of adding the gene, but still owes the actual flooded-pit and water-path/mood proofs. A successful add is not those proofs.

## Roster decision still owed

The proposed four are Mon Calamari, Nautolan, Gungan and Selkath. Gungan canon describes breath-holding rather than breathing water. Quarren are a separate candidate; Herglic are not proposed. Do not silently choose the list or infer that every aquatic-looking species breathes water.
Use the species canon entries and his latest words before wiring the gene into the xenotypes. Preserve the generator's metadata mechanism instead of editing its output.

## Deep-water decision still owed

The gene changes water movement cost and drowning immunity. It does not itself open impassable deep-water terrain. Per-pawn deep-water pathing is a separate design and build decision with reachability and AI implications.

## Acceptance still owed

With FlowWorks absent the gene loads cleanly. With it present, stage a water-breather and a baseliner in a flooded pit, read drowning severity, and prove the gene's effect. Then prove drafted and undrafted water routing and the SoakingWet thought. Keep deep-water reachability outside the promise until it is separately chosen and built.

The dated source study and XML draft are `old-designs:design/RimStarWars/aquatic_water_breathing_design.md`; the item's build log records the corrected SoakingWet patch and the immunity call.
