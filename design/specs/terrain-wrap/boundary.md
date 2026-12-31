# BOUNDARY: a repeating ground wraps without a line

Code: `src/RimMandrake/Utils/art/terrain_wrap.py` (`check`, `heal`, `manifest`, `census`, `is_decal`, `install_refusal`)
and `src/RimMandrake/Utils/art/artledger.py` (`install`, its call of `terrain_wrap.install_refusal`).
The tests are in `src/RimMandrake/Utils/art/selftest_terrain_wrap.py`.

The game repeats a terrain texture edge to edge. Our regenerated terrain renders of 2026-11 carried a 1-px dark frame,
which draws a thin grid line at every repeat. Items: RIMMANDRAKE_JUDGE_THIRTY_TWO_ALPHA_RENDERS_THEIR_MAKER_PASSED_BY_EYE
(the tool), RIMMANDRAKE_HEAL_FRAMED_TERRAINS_GRID_AT_EVERY_REPEAT (the census and the install guard).

## ACCEPTS

- A PNG at any size and in any mode Pillow opens. `check`, `heal` and `census` read the mean of R, G and B.
- A manifest `{"rows": [{path, sha256, verdict, terrain, held?, repair_store_sha?}]}`, paths relative to the repo root.
- An owed file `{"rows": [{path, sha256, why, item, repair_store_sha?}]}` for `census --owed`: one row for each framed
  ground that a stop outside this tool keeps in place (his keep on the picture, a `./pipe off` on its mod), with the
  ledger item that holds the work.
- A slim clone: a picture that is not on disk is read from the blob at HEAD.

## DOES NOT SURVIVE

- A line that a repair draws INSIDE the picture. The measures read only the outer rows and the wrap join. A look at a
  2x2 tile of each repair is the guard (the judge's look).
- A ground with a soft alpha edge on more than 1 % of its pixels reads as a decal and is not measured. No ground in the
  repo had any alpha below 255 on 2026-12-02.
- A picture the install gate cannot open is not the gate's call: the install goes on (the placeholder gate reads the
  same way).

## PROMISES

- **check-finds-frame-and-wrap.** `check` passes tileable noise, fails the same noise with a 1-px dark frame, and fails
  content that does not wrap.
- **a-joint-on-the-repeat-is-no-line.** A laid floor (planks, slabs, bricks) has a joint on the repeat, and the game's own floors do too. An edge step
  passes when 8 or more steps inside the picture on that axis are about as strong (`LAID_LINES`, `LAID_SLACK`). An edge darker than the picture's own
  joints fails, and one or two lines inside excuse nothing. `heal` on such a floor would smear its joints.
- **heal-repairs-and-keeps-size-and-mode.** `heal` makes a framed and a non-wrapping file pass `check`, keeps the size
  and the mode (RGBA included), and keeps a clean file's centre close to the original.
- **manifest-reads-live-bytes-verdict-and-tiling.** `manifest` passes a KEEP terrain row whose live bytes are the
  recorded bytes and which wraps clean. It fails on changed bytes, a verdict other than KEEP, a framed terrain, and a
  held row with no stored repair. It passes a held row that names its stored repair. A missing manifest exits 1; an
  unreadable picture exits 2.
- **census-skips-decals-and-owed-rows.** `census` fails every opaque framed ground. It skips a decal (real alpha). An
  owed row covers its file only while the live bytes are the recorded bytes and the row names its reason and the
  ledger item that holds the work; a stale row, or a row with no reason or no item, excuses nothing. A missing owed
  file exits 2, never a verdict.
- **install-refuses-framed-repeating-terrain.** `artledger.install` refuses an opaque picture under
  `Textures/Terrain/` that `check` fails, under every authority his words included, and the refusal names the repair
  (`terrain_wrap.py heal`, a 2x2 look, install the healed file). The healed file installs. A framed decal under
  `Terrain/` and a framed picture outside `Terrain/` install.
