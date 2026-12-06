# BOUNDARY: a RimWorld 1.7 vanilla picture, by its texPath

Code: `src/RimMandrake/Utils/art/vanilla_art.py` (`packs`, `which`, `ls`, `join`, `decode`, `image`, `png`, `extract`,
`bundle_root`, `cached`). The tests are in `src/RimMandrake/Utils/art/selftest_vanilla_art.py`.
Item: RIMMANDRAKE_DECODE_ONE_SEVEN_BASE_GAME_ART_ARCHIVE.

RimWorld 1.7 (the Waylith engine) keeps the Core and DLC art in zstd-compressed `Assets.zip` packs, as DX10 DDS entries.
Most entries are `.dds.split`: the game's AssetBake stores the BC7/BC1/BC4/BC5 blocks with the endpoint and index
bytes apart, and rebuilds the blocks at load. The rebuild here is a port of the game's own code (`Waylith.dll`:
`Waylith.Graphics.Textures.DdsFile.TryJoin`, `...BlockCompression.Bc7StreamSplit.TryJoin`), read with ilspycmd.

Offline simulation: yes. The selftest transcribes the game's forward split from the same decompiled source and
checks that `join` inverts it for every BC7 command class and for BC1/BC4/BC5, and drives a fake install (zips in the
1.7 layout) through `which`, `image`, `extract`, `cached` and `bundle_root`. Real code, fake install.

## ACCEPTS

- An install folder (`$RM_STEAMAPPS/common/RimWorld`, else Steam's default on C:) holding `Assets.zip` (entries
  `Resources/Textures/...`) and `Data/<DLC>/Assets.zip` (entries `Textures/...`). Absent packs are left out.
- A texPath with or without a source extension (`.png`, `.psd`, `.jpg`), any letter case.
- DDS formats the game writes: BC7, BC1, DXT5, BC4, BC5, RGBA32, RGBA64, R8; any swizzle of Identity/Zero/One/R/G/B/A;
  alpha mode straight, opaque or premultiplied.
- Python 3.14 or later (zip method 93). An older `zipfile` raises a `VanillaArtError` that names the version.

## DOES NOT SURVIVE

- A game build that changes the split layout or the header offsets. `census` and `extract` then name every entry that
  fails, and the rebuild is wrong for all of them at once (a new port from the new `Waylith.dll`).
- BC1 with 1-bit alpha, DXT5 and BC5 decode through Pillow and are not checked against the game: no shipped 1.7.5028
  texture uses them (measured: BC7 3306, BC4 98, RGBA32 14 in Core).
- A cache built by a process with another RM_DATA_ROOT is a different folder. `bundle_root()` then falls back to the
  1.6 extract and says so on stderr.

## PROMISES

- **join_inverts_split_bc7.** For BC7 blocks of all 11 command classes over a full mip chain, `join` of the game's
  split returns the original blocks bit for bit; `top_only` returns the top level's blocks.
- **join_inverts_split_fields.** The same for BC1, BC4 and BC5.
- **join_refuses_a_wrong_length.** A split payload one byte short or long raises `VanillaArtError`, never a picture.
- **bc4_decodes_known_block.** A BC4 block decodes to its palette values in raster order, in both palette modes.
- **swizzle_grey_and_premul.** The game's grey swizzle (R,R,R,1) reads grey and opaque; premultiplied alpha is undone;
  straight alpha is left alone.
- **which_prefers_split_and_last_pack.** `.dds.split` wins over `.dds` (as `ContentPack.TryGetCurrentTextureEntry`); a
  DLC copy of a texPath is the last hit and is the picture `image` returns; a missing texPath raises an error that names
  every pack searched.
- **extract_writes_bundle_layout.** `extract` writes `index.csv` and one PNG per texture in the `bundle_textures`
  layout (container `assets/data/<sourceKey>/textures/<texpath>.png`), drops the 1.6 Ludeon rows, carries the 1.6 mod
  rows and folders, stamps the game build, and a rebuild replaces the cache whole. `cached` finds a picture by bare
  name or texPath, the last pack winning.
- **extract_survives_a_transient_rename_lock.** A final folder rename that raises PermissionError and then passes
  (a Windows drive that still holds a new file, Archmagi 2026-12-05) still publishes the cache.
- **bundle_root_prefers_built_cache.** `bundle_root()` names the built cache; with no cache it names the 1.6 extract.

## LIMITS

- `RENAME_DEADLINE` 120 s: the retries of the final folder rename stop there and the PermissionError is raised. Danger:
  a Windows lock that never clears would hang `extract`. Evidence: Archmagi 2026-12-05, one PermissionError on that
  rename; the same rename passed on the next try, under 10 s later.
- Nothing bounds the decode. `extract` takes about 6.5 min on SteveDesktop and 5.5 min on Archmagi for 8722 pictures.
