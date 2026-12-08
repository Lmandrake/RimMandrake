# Def audit: ColdStorage

No findings across `animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, and `undeclared-defname`.
Note: `MayRequire` attributes naming folded `Biomes.compose.json` members are rewritten to `mandrake.rm.biomes` at deploy time by `biomes_compose.stage_rewritten` (`deploy_custom_mods.py`).

could not look:
- xpath-matches-nothing src/RimMandrake/ColdStorage/Patches/ColdStorage_LWMDeepStorage.xml : `PatchOperationFindMod` names third-party mod `LWM's Deep Storage` (L5), whose package/defs are outside `src/` and RimWorld `Data/`.

read: 16 XML files; findings: 0; could not look: 1
