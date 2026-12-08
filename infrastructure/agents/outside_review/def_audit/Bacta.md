# Def audit — Bacta
- Date: 2026-12-08
- Mod path: `src/RimStarWars/Bacta/`
- XML files parsed: 11
- Reference corpus: all `src/` defs + local RimWorld `Data/` (Core + DLCs)
- Result: AUDIT 0

Note: `validate_patch.py` reported 6 missing texture files only because this sparse checkout excludes `*.png`; verified via `git ls-files src/RimStarWars/Bacta/Textures/` that all 10 referenced PNGs (`RSW_BactaTank_{north,south,east}.png`, `RSW_BactaTankShell_{north,south,east}.png`, `RSW_MedicalDroid.png`, `RSW_Bacta.png`, `RSW_BactaPatch.png`, `RSW_BactaSpray.png`) are tracked in git.

All four checks (`animal-density`, `mayrequire-top-level`, `xpath-matches-nothing`, `undeclared-defname`) passed with 0 findings and 0 could-not-look items.
