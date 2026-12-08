# Def audit: LeaningScrub

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname`.
Note: `MayRequire` / `MayRequireAnyOf` attributes naming folded `Biomes.compose.json` members are rewritten to `mandrake.rm.biomes` at deploy time by `biomes_compose.stage_rewritten` (`deploy_custom_mods.py`).

could not look:
- xpath-matches-nothing src/RimMandrake/LeaningScrub/Patches/BetterTrees_SweetlineTree_Immunity.xml : `PatchOperationFindMod` names third-party mod `Better Trees` (L16, L26) and targets `BetterTrees.*` defs outside `src/` and RimWorld `Data/`.

read: 61 XML files; findings: 0; could not look: 1
