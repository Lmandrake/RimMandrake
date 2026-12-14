# Art sheet bindings from one measured runtime

The redraw sheet has patched building routes: Refurbished source definitions still inherit donor texture paths, while loaded patches select the new Refurbished art. The normal source-XML freshness refresh overwrote an enriched census with those unpatched paths. A verified captured load must keep its post-patch routes through construction and verification.

Code: `src/RimMandrake/Utils/art/art_sheet.py`, `src/RimMandrake/Utils/art/sheet_freshness.py`, `src/RimMandrake/Utils/art/selftest_sheet_runtime_bindings.py`.

A census biome may explicitly select `runtime_bindings` with `database`, `mods_config`, and `captured_utc`. The imported DefDump database and actual Config must have exactly the same ordered package IDs; its provenance timestamp must equal the declared capture. Set `RM_GAME_USERDATA` to that snapshot's userdata directory so the normal size resolver and gate read the same database. A mismatch refuses the build. This mode supports direct ThingDef graphicData routes, and refuses absent defs or creature bodies rather than guessing.

The builder resolves routes from that captured post-patch database, uses the actual Config for loaded-copy labels, and embeds both input hashes and the binding identity in the freshness manifest. Verification rechecks identity, routes, input hashes and all existing installed-byte and thumbnail checks. Changing a texture or replacing the Config/database cannot silently certify the old page. Sizes and descriptions remain normal resolver measurements. No scale or freshness gate is exempted.

Without the explicit field, the existing source-XML refresh and full-list fallback remain unchanged. Read-only reference captions describe their role without claiming that retained installed context is installed nowhere.

Validation: `selftest_sheet_runtime_bindings.py` exercises the wrong donor path, explicit small Config, unchanged default source behavior, exact capture/load identity, and rejection after installed pixels change. `selftest_sheet_freshness.py` retains the ordinary freshness cases. `selftest_reference_textures.py` covers reference panels and their exclusion from selectable columns.
