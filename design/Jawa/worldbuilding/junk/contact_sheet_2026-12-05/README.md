# Junk roster contact sheet, 2026-12-05

The contact sheet of `design/Jawa/worldbuilding/junk/junk_roster.json` that the judge of item
`RIMMANDRAKE_JUDGE_WRECK_ROSTER_ON_FRESH_MAP_PLAY_ZOOM` looked at. It replaces the sheet of 2026-11-11
(git `8130ec9f07:whittle/fascinating_world_junk_1/evidence/roster_contact_sheet.png`), which showed only the 24 reskinned
defs and predates the kind `fallen_assault_walker`.

- `junk_roster_sheet_1.png` to `_3.png`: every kept def of every roster kind (128 defs), every picture variant, rows in
  roster order, one block for each kind. Each picture is drawn at 48 px for each cell of the def's `drawSize`, on a
  sand ground. Under each def: the defName, the label that the player reads after the patches, and the art source.
- `index.csv`: one row for each placed picture (page, kind, defName, label, texPath, source, file).
- The art sources:
  - `reskin`: the StarWarsPatches reskin (`AncientJunk_StarWarsReskin.xml` texPath overrides), repo PNGs;
  - `ours`: our own mods' defs and patch-added defs, repo PNGs;
  - `vanilla`: Core and DLC art. RimWorld 1.7 ships this art as BC7 `.dds.split` entries in `Assets.zip`, which no
    tool here decodes. So the vanilla pictures come from the 1.6 extraction cache of 2026-09-10
    (`observed/inventory/bundle_textures` on the D: mirror), and from the 1.6 DLC AssetBundles left in ArchSmall's
    install (`extract_exostrider_from_16_bundle.py`, `extract_dlc_strays_from_16_bundles.py`). The variant names of
    each texture folder come from the 1.7 `Assets.zip` name lists. A 1.7 change to a vanilla picture is not on this
    sheet; the live look at a fresh map is.
- Rebuild: `python3 build_junk_roster_sheet.py <repo root> <out dir>` (WSL; Pillow), after the two extraction scripts
  put their PNGs in a `biotech/` folder beside it.
- The judge's verdict: `infrastructure/state/delegated/2026-12-05/junk_roster_contact_sheet.json`.
