# Offline rehome names and owning-mod compatibility

Code: `src/RimMandrake/Utils/biome_wildbiomes_evictions.py`, `src/RimMandrake/Utils/selftest_wildbiomes_evictions_moved.py`.
Tests: `python3 src/RimMandrake/Utils/selftest_wildbiomes_evictions_moved.py`; registered promise tests are the four module-level `t_*` functions run by `main()`.

`src/RimMandrake/Utils/biome_wildbiomes_evictions.py:moved_names` canonicalizes historical capture names before the roster generator judges animal-side biome assignments. Its input is `design/Jawa/fauna/rehome_names.xml`, an offline name record outside every runtime Defs folder. Removing a mod's compatibility code must not erase the capture canonicalizer's history or resurrect old animal-side rows.

Offline simulation: yes. Typed XML rows, real target ownership and generator canonicalization are all decidable without a loaded game. Real save loading is outside this boundary.

## PROMISES

- **offline-history-survives-runtime-alias-removal.** `moved_names()` reads ThingDef moves, including implied corpses and meat, from the offline record. Passing both ThingDef and PawnKindDef includes kind-only names such as Tellurox. It does not read LeaningScrub's removed alias file. `selftest_wildbiomes_evictions_moved.py` proves known race, corpse and kind-only names and the full historical mapping; missing or malformed mapping data fails explicitly rather than returning an empty map that changes every downstream roster decision.
- **runtime-compatibility-stays-with-its-target-home.** Existing non-Scrub compatibility rows stay in the mod that owns their destination. The offline record retains their target home, and the same selftest compares the runtime projections with that record and verifies each owning mod declares the alias engine as a dependency loaded before the owner. Stillsand retains the SandLion-to-Vekka race, kind and corpse aliases; `SWBestiary/selftest_swb_twins_dedupe.py` retains its positive save-name assertions and verifies no other live reference to the retired copy remains. This preserves existing obligations rather than adding compatibility to Scrub.
- **scrub-removal-does-not-become-relocation.** No runtime row in any RM mod targets a local Scrub def, or that def's implied corpse or meat. `LeaningScrub/selftest_stage3_removals.py` reads this removal; the offline record has no runtime loader class and lives outside the mod tree.
- **typed-moves-have-one-answer.** The offline reader preserves per-def-type selection and rejects two selected rows mapping the same old name to different current names. `selftest_wildbiomes_evictions_moved.py` plants a conflicting map, then restores the correct input, without changing runtime files.

No north-star wording, bar, Design Version, stage, game, deployment, mod setting or compatibility rule for another mod changes here. The runtime XMLs project already-existing non-Scrub alias rows from the removed shared file; the historical name record is for offline tools only.
